// Los tres motores usan las mismas curvas, medidas y proyección de la cámara.
import fs from "node:fs";
import {PerspectiveCamera, SphereGeometry, ConeGeometry, CylinderGeometry, TorusGeometry} from "three";
import {RoundedBoxGeometry} from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import {mergeVertices} from "three/examples/jsm/utils/BufferGeometryUtils.js";
import {actionBounds, fitSubjects, moveCamera, vector} from "./MigaCamera.mjs";

const {scene,frames} = JSON.parse(fs.readFileSync(0,"utf8"));
const {nodes,camera,lighting,sky}=scene;
if(!Number.isInteger(frames) || frames<1) throw Error("Reloj de plano inválido");
const clock=Array.from({length:frames},(_,i)=>i/Math.max(1,frames-1));
const bounds=actionBounds(nodes);
const lens=new PerspectiveCamera(36,9/16,.1,2000);
const track=clock.map(t=>{
  moveCamera(lens,camera,t);
  fitSubjects(lens,bounds,1080,1920);
  const p=lens.projectionMatrix.elements;
  return {eye:lens.position.toArray(), rotation:lens.quaternion.toArray(),
    focal:p[5]*18, shift:[p[8]*9/32,p[9]/2]};
});
const shapes={
  box:new RoundedBoxGeometry(1,1,1,3,.045), sphere:new SphereGeometry(.5,32,20),
  cylinder:new CylinderGeometry(.5,.5,1,40), cone:new ConeGeometry(.5,1,40),
  torus:new TorusGeometry(.38,.12,14,40).rotateX(Math.PI/2)
};
const meshes={};
function samples(node){
  const {children,keys,speech,...info}=node;
  if(node.shape && !meshes[node.shape]){
    const g=shapes[node.shape];
    g.deleteAttribute("uv");
    const geom=mergeVertices(g);
    meshes[node.shape]=[...["position","normal"].map(key=>Array.from(geom.attributes[key].array)),
      Array.from(geom.index.array)];
  }
  const poses=keys?.length || speech?.length ? clock : [0];
  return {...info, children:(children??[]).map(samples),
    poses:poses.map(t=>[vector(node,"pos",t,[0,0,0]),vector(node,"rot",t,[0,0,0]),vector(node,"size",t,[1,1,1])])};
}
process.stdout.write(JSON.stringify({track,sky,lighting,nodes:nodes.map(samples),meshes}));
