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

  add(job) {
    fs.mkdirSync(this.dir, {recursive: true, mode: 0o700});
    const last = this.pending().at(-1);
    const sequence = Math.max(Date.now(), last ? Number(last.split('-')[0]) + 1 : 0);
    const id = sequence + '-' + randomUUID();
    writeReceipt(path.join(this.dir, id + '.json'), job);
    return id;
  }

  clear() {
    const entries = this.pending();
    for (const name of entries) fs.rmSync(path.join(this.dir, name), {force: true});
    return entries.length;
  }
}

module.exports = {ProductionQueue, controlTurn, stateDirectory};
