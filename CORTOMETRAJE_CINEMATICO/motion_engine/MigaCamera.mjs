import {Box3,Euler,MathUtils,Matrix4,Quaternion,Vector3} from "three";

// La clave de llegada dirige sólo este tramo del campo que contiene.
// En caída libre sólo se acelera el eje vertical. El giro conserva su velocidad.
function interpolate(prior, next, u, mode, field) {
  if (mode==="hold") return prior;
  if ((mode==="gravity" || mode==="fall") && field==="pos") {
    return prior.map((v,i)=>v+(next[i]-v)*(i===1 ? u*u : u));
  }
  let weight = u*u*(3-2*u);
  if (mode==="linear" || mode==="gravity") weight = u;
  if (mode==="decelerate") weight = u*(2-u);
  return prior.map((v,i)=>v+(next[i]-v)*weight);
}

export function vector(node, field, t, fallback) {
  if (field==="size" && node.speech?.length) {
    return node.speech[Math.round(t*(node.speech.length-1))];
  }
  let prior = node[field] || fallback;
  let start = 0;
  for (const key of node.keys || []) {
    const next = key[field];
    if (!next) continue;
    if (t===key.t) return next;
    if (t<key.t) {
      const u = MathUtils.clamp((t-start)/(key.t-start),0,1);
      return interpolate(prior,next,u,key.ease ?? node.curve,field);
    }
    start = key.t;
    prior = next;
  }
  return prior;
}

export function moveCamera(camera, shot, t) {
  const target = new Vector3(...vector(shot,"at",t,[0,0,0]));
  const offset = new Vector3(...vector(shot,"pos",t,[0,0,7])).sub(target);
  const u = t*t*(3-2*t);
  const right = new Vector3(offset.z,0,-offset.x).normalize();
  if (shot.move==="arc") offset.applyAxisAngle(new Vector3(0,1,0),MathUtils.degToRad(-5+10*u));
  if (shot.move==="dolly") offset.multiplyScalar(1.055-.085*u);
  if (shot.move==="truck") offset.addScaledVector(right,offset.length()*(u-.5)*.065);
  if (shot.move==="pedestal") offset.y += offset.length()*(u-.5)*.075;
  camera.position.copy(target).add(offset);
  camera.lookAt(target);
  camera.fov=shot.fov || 36;
  camera.updateMatrixWorld();
}

// Unión de la geometría protagonista a lo largo del plano. Una cámara fija conserva la
// misma focal y distancia aunque dos sujetos se aproximen o se separen durante la demostración.
export function actionBounds(nodes) {
  const times = new Set(Array.from({length:25},(_,i)=>i/24));
  function addKeys(n) {
    n.keys?.forEach(k=>{
      times.add(k.t);
      // El padre puede moverse mientras una pieza mantiene la posición.
      if (k.ease==="hold") times.add(Math.max(0,k.t-Number.EPSILON));
    });
    n.children?.forEach(addKeys);
  }
  nodes.forEach(addKeys);
  const bounds = new Box3();
  const unit = new Box3(new Vector3(-.5,-.5,-.5), new Vector3(.5,.5,.5));
  const torus = new Box3(new Vector3(-.5,-.12,-.5), new Vector3(.5,.12,.5));
  function visit(n,t,parent,focus) {
    const [x,y,z]=vector(n,"rot",t,[0,0,0]).map(MathUtils.degToRad);
    const local=new Matrix4().compose(new Vector3(...vector(n,"pos",t,[0,0,0])),
      new Quaternion().setFromEuler(new Euler(x,y,z)),new Vector3(...vector(n,"size",t,[1,1,1])));
    const world=local.premultiply(parent);
    const included=focus || n.focus===true;
    if (included && n.shape) bounds.union((n.shape==="torus"?torus:unit).clone().applyMatrix4(world));
    n.children?.forEach(child=>visit(child,t,world,included));
  }
  for (const t of times) for (const node of nodes) visit(node,t,new Matrix4(),false);
  return bounds;
}

export function fitSubjects(camera,bounds,width,height) {
  if (bounds.isEmpty()) {camera.clearViewOffset(); camera.updateProjectionMatrix(); return;}
  camera.setViewOffset(width,height,0,height*.11,width,height);
  const tan = Math.tan(MathUtils.degToRad(camera.fov/2));
  // Corregir el exceso de aire a un lado sin perseguir cada gesto.
  // El centro se calcula sobre la trayectoria completa de la acción.
  const centre = bounds.getCenter(new Vector3()).applyMatrix4(camera.matrixWorldInverse);
  const span = Math.max(0,-centre.z*tan*camera.aspect);
  const shift = MathUtils.clamp(centre.x*.62, -span*.24, span*.24);
  camera.translateX(shift);
  camera.updateMatrixWorld();
  const point = new Vector3();
  let back = 0;
  for (const x of [bounds.min.x,bounds.max.x]) for (const y of [bounds.min.y,bounds.max.y])
    for (const z of [bounds.min.z,bounds.max.z]) {
      point.set(x,y,z).applyMatrix4(camera.matrixWorldInverse);
      const needX = Math.abs(point.x)/(tan*camera.aspect*.84);
      const needY = Math.abs(point.y)/(tan*(point.y>=0?.62:.49));
      back = Math.max(back, point.z + Math.max(needX,needY));
    }
  if (back>0) camera.translateZ(back);
  camera.updateMatrixWorld();
  camera.updateProjectionMatrix();
}

