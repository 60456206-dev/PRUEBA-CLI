import fs from "node:fs";
import {
  ConeGeometry, CylinderGeometry, DoubleSide, Group, MathUtils, Mesh, MeshBasicMaterial,
  Matrix4, PerspectiveCamera, Raycaster, SphereGeometry, TorusGeometry, Vector2, Vector3,
} from "three";
import {RoundedBoxGeometry} from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import {acceleratedRaycast, MeshBVH} from "three-mesh-bvh";
import {actionBounds,fitSubjects,moveCamera,vector} from "./MigaCamera.mjs";

const primitives = {
  box:new RoundedBoxGeometry(1,1,1,2,.045), sphere:new SphereGeometry(.5,32,20),
  cylinder:new CylinderGeometry(.5,.5,1,40), cone:new ConeGeometry(.5,1,40),
  torus:new TorusGeometry(.38,.12,14,40).rotateX(Math.PI/2),
};
for (const geometry of Object.values(primitives)) geometry.boundsTree = new MeshBVH(geometry);
const surface = new MeshBasicMaterial({side:DoubleSide});
const camera = new PerspectiveCamera(36,9/16,.1,2000);
const raycaster = new Raycaster();
raycaster.firstHitOnly = true;
const ray = new Vector2();
const point = new Vector3();

function inspect(shot, frames) {
  const root = new Group(), animated=[], meshes=[], subjects=[];
  function visit(node,parent,path,ancestors) {
    const object=new Group();
    parent.add(object);
    animated.push({node,object});
    let groups=ancestors;
    if (node.focus || node.proof) {
      const subject = {name:node.proof || node.character || path, during:node.visibleDuring || [0,1], object,
        meshes:[], required:Boolean(node.proof), clipped:0, covered:0, visible:0, checked:0, maxOffscreen:0, largest:0};
      subjects.push(subject);
      groups=[...ancestors,subject];
    }
    if (node.shape) {
      const mesh=new Mesh(primitives[node.shape],surface);
      mesh.raycast=acceleratedRaycast;
      mesh.userData.glass=node.material==="glass";
      object.add(mesh); meshes.push(mesh);
      for (const g of groups) g.meshes.push(mesh);
    }
    node.children?.forEach((child,i)=>visit(child,object,path+"."+i,groups));
  }
  shot.nodes.forEach((n,i)=>visit(n,root,String(i),[]));
  const bounds=actionBounds(shot.nodes);
  const samples=new Set([0, .10,.28,.50,.72,.90,1].map(f=>Math.round(f*(frames-1))));
  for (const s of subjects) for (const f of [s.during[0],(s.during[0]+s.during[1])/2,s.during[1]]) samples.add(Math.round(f*(frames-1)));
  // Un contacto puede durar un solo fotograma entre dos muestras regulares.
  for (const {node} of animated) for (const key of node.keys || []) {
    // Las piezas auxiliares del experimento también pueden ocultar la prueba,
    // aunque hereden la curva de su nodo.
    if (!key.ease && !shot.experiment) continue;
    const nearest = Math.round(key.t*(frames-1));
    if (key.ease==="hold") {
      const change = nearest/Math.max(1,frames-1)<key.t ? nearest+1 : nearest;
      samples.add(change-1);
      samples.add(change);
    } else {
      samples.add(nearest);
    }
  }
  for (let frame=0;frame<frames;frame++) {
    const t=frame/Math.max(1,frames-1);
    for (const {node,object} of animated) {
      object.position.fromArray(vector(node,"pos",t,[0,0,0]));
      object.scale.fromArray(vector(node,"size",t,[1,1,1]));
      const [x,y,z]=vector(node,"rot",t,[0,0,0]).map(MathUtils.degToRad);
      object.rotation.set(x,y,z);
    }
    root.updateMatrixWorld(true);
    moveCamera(camera,shot.camera,t);fitSubjects(camera,bounds,1080,1920);
    for (const s of subjects) {
      if (t<s.during[0] || t>s.during[1]) continue;
      let minX=1e9,minY=1e9,maxX=-1e9,maxY=-1e9;
      for (const mesh of s.meshes) {
        if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
        const {min,max}=mesh.geometry.boundingBox;
        for (const x of [min.x,max.x]) for (const y of [min.y,max.y]) for (const z of [min.z,max.z]) {
          point.set(x,y,z).applyMatrix4(mesh.matrixWorld).project(camera);
          minX=Math.min(minX,point.x);maxX=Math.max(maxX,point.x);
          minY=Math.min(minY,point.y);maxY=Math.max(maxY,point.y);
        }
      }
      let outside=Math.max(0,-1-minX,maxX-1,-1-minY,maxY-1);
      if (outside>.015) {
        // La caja de una punta oblicua puede asomar aunque toda la malla siga dentro.
        outside=0;
        for (const mesh of s.meshes) {
          const positions=mesh.geometry.getAttribute("position");
          for(let i=0;i<positions.count;i++) {
            point.fromBufferAttribute(positions,i).applyMatrix4(mesh.matrixWorld).project(camera);
            outside=Math.max(outside,Math.abs(point.x)-1,Math.abs(point.y)-1,Math.abs(point.z)-1);
          }
        }
      }
      s.maxOffscreen=Math.max(s.maxOffscreen,outside);
      if (outside>.015) s.clipped++;
      if (!samples.has(frame)) continue;
      s.checked++;
      // Una rejilla relativa al sujeto conserva muestras incluso para las puntas pequeñas.
      // El primer impacto opaco decide si hay una pieza tapando lo que debía verse.
      let target=0, visible=0;
      const own=new Set(s.meshes);
      for(let a=0;a<9;a++) for(let b=0;b<9;b++){
        ray.set(minX+(maxX-minX)*(a+.5)/9,minY+(maxY-minY)*(b+.5)/9);
        if (Math.abs(ray.x)>1 || Math.abs(ray.y)>1) continue;
        raycaster.setFromCamera(ray,camera);
        if(!raycaster.intersectObjects(s.meshes,false).length) continue;
        target++;
        const front=raycaster.intersectObjects(meshes,false).find(h=>own.has(h.object)||!h.object.userData.glass);
        if(front && own.has(front.object)) visible++;
      }
      const fraction=target ? visible/target : 0;
      if(fraction>=.12) s.visible++;
      else s.covered++;
      s.largest=Math.max(s.largest, Math.max(maxX-minX,(maxY-minY)*16/9)*540);
    }
  }
  const issues=[];
  const rows=subjects.map(s=>{
    if (!s.checked) issues.push(s.name+" no tiene fotogramas en su intervalo de visibilidad");
    if(s.clipped>0) issues.push(s.name+" sale del encuadre");
    if(s.checked && (s.required ? s.covered>0 : s.visible<Math.min(2,s.checked))) issues.push(s.name+" queda oculto");
    if(s.checked && s.largest<18) issues.push(s.name+" es demasiado pequeño en 1080p");
    return {sujeto:s.name,ventana:s.during,fotogramas_recortados:s.clipped,
      muestras_visibles:s.visible,muestras_comprobadas:s.checked,
      mayor_dimension_px:Math.round(s.largest)};
  });
  return {fotogramas:frames,alcance_geometrico:rows.length?"sujetos declarados":"sin sujeto declarado",sujetos:rows,incidencias:issues};
}
const input=JSON.parse(fs.readFileSync(0,"utf8"));
function cameraFrames(scene, frames) {
  const bounds=actionBounds(scene.nodes);
  return Array.from({length:frames},(_,i)=>{
    moveCamera(camera,scene.camera,i/Math.max(1,frames-1));
    fitSubjects(camera,bounds,1080,1920);
    return {eye:camera.position.toArray(), matrix:new Matrix4()
      .multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse).toArray()};
  });
}
const result=process.argv.includes("--cameras")
  ? input.map(({scene,frames})=>cameraFrames(scene,frames))
  : input.map(({scene,frames,id})=>({id,...inspect(scene,frames)}));
process.stdout.write(JSON.stringify(result));
