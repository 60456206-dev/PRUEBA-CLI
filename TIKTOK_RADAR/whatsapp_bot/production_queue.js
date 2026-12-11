const fs = require('node:fs');
const net = require('node:net');
const path = require('node:path');
const {createHash, randomUUID} = require('node:crypto');
const {writeReceipt} = require('./bot_helpers');

function stateDirectory(workspace, home, env) {
  const key = createHash('sha256').update(fs.realpathSync(workspace)).digest('hex').slice(0, 12);
  return env.TIKTOK_RADAR_STATE_DIR || path.join(home, '.local', 'state', 'tiktok-radar', key);
}

function controlTurn(directory, command) {
  return new Promise((resolve, reject) => {
    let dirfd;
    try {
      dirfd = fs.openSync(directory, fs.constants.O_RDONLY | fs.constants.O_DIRECTORY);
    } catch (err) {
      if (err.code === 'ENOENT') return resolve('');
      return reject(err);
    }
    const socket = new net.Socket();
    const releaseDirectory = () => {
      if (dirfd !== undefined) { fs.closeSync(dirfd); dirfd = undefined; }
    };
    socket.once('connect', releaseDirectory);
    socket.once('close', releaseDirectory);
    let answer = '';
    socket.setEncoding('utf8');
    socket.setTimeout(2000, () => socket.destroy(new Error('Tiempo agotado al consultar el turno.')));
    socket.on('connect', () => socket.write(command + '\n'));
    socket.on('data', data => { answer += data; });
    socket.on('end', () => resolve(answer.trim()));
    socket.on('error', err => {
      if (err.code === 'ENOENT' || err.code === 'ECONNREFUSED') resolve('');
      else reject(err);
    });
    try {
      socket.connect({path: '/proc/self/fd/' + dirfd + '/turno.sock'});
    } catch (err) {
      releaseDirectory();
      reject(err);
    }
  });
}

class ProductionQueue {
  constructor(stateDir) {
    this.dir = path.join(stateDir, 'pedidos');
  }

  pending() {
    try {
      return fs.readdirSync(this.dir).filter(name => /^\d+-[\da-f-]+\.json$/.test(name)).sort();
    } catch (err) {
      if (err.code === 'ENOENT') return [];
      throw err;
    }
  }

  get length() { return this.pending().length; }

  add(job, messageId = null) {
    fs.mkdirSync(this.dir, {recursive: true, mode: 0o700});
    const names = fs.readdirSync(this.dir);
    let token = randomUUID();
    if (messageId) {
      const hash = createHash('sha256').update(messageId).digest('hex').slice(0, 32);
      token = [hash.slice(0, 8), hash.slice(8, 12), hash.slice(12, 16), hash.slice(16, 20), hash.slice(20)].join('-');
      // El trabajador conserva el nombre al pasar el pedido a en-curso, completado o cancelado.
      const existing = names.find(name => name.split('.')[0].endsWith('-' + token) && !name.endsWith('.tmp'));
      if (existing) return existing.split('.')[0];
    }
    const last = names.filter(name => /^\d+-[a-f0-9-]{36}\./.test(name)).sort().at(-1);
    const sequence = Math.max(Date.now(), last ? Number(last.split('-')[0]) + 1 : 0);
    const id = sequence + '-' + token;
    writeReceipt(path.join(this.dir, id + '.json'), {...job, messageId});
    return id;
  }

  requestStop() {
    const count = this.clear();
    if (fs.existsSync(this.dir)) {
      for (const name of fs.readdirSync(this.dir).filter(entry => entry.endsWith('.en-curso'))) {
        writeReceipt(path.join(this.dir, name.replace(/\.en-curso$/, '.cancelacion')), {requestedAt: new Date().toISOString()});
      }
    }
    return count;
  }

  clear() {
    const entries = this.pending();
    for (const name of entries) {
      try { fs.renameSync(path.join(this.dir, name), path.join(this.dir, name.replace(/\.json$/, '.cancelado'))); }
      catch (error) { if (error.code !== 'ENOENT') throw error; }
    }
    return entries.length;
  }
}

module.exports = {ProductionQueue, controlTurn, stateDirectory};
