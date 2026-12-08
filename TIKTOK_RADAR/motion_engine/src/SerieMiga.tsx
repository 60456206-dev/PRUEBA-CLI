import React, {useLayoutEffect} from "react";
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from "remotion";
import {ThreeCanvas} from "@remotion/three";
import {useThree} from "@react-three/fiber";
import {PerspectiveCamera} from "three";

type Vec = [number, number, number];
type Pose = {pos?:Vec; rot?:Vec; size?:Vec; at?:Vec};
type Animated = Pose & {keys?:Array<Pose & {t:number}>};
type Node = Animated & {shape?:string; color?:string; children?:Node[]};
type Scene = {sky:string[]; camera:Animated & {fov?:number}; nodes:Node[]};
export type MigaProps = {scenes:Scene[]; starts:number[]; durationInFrames:number};

function vector(node:Animated, field:keyof Pose, t:number, fallback:Vec):Vec {
  let prior = node[field] || fallback;
  let start = 0;
  for (const key of node.keys || []) {
    const next = key[field];
    if (!next) continue;
    if (t <= key.t) {
      const u = Math.max(0, (t-start)/(key.t-start));
      const ease = u*u*(3-2*u);
      return prior.map((v,i)=>v+(next[i]-v)*ease) as Vec;
    }
    start = key.t;
    prior = next;
  }
  return prior;
}

const Solid:React.FC<{node:Node;t:number}> = ({node,t}) => {
  const rotation = vector(node,"rot",t,[0,0,0]).map(x=>x*Math.PI/180) as Vec;
  return <group position={vector(node,"pos",t,[0,0,0])} rotation={rotation} scale={vector(node,"size",t,[1,1,1])}>
    {node.shape && <mesh rotation={node.shape==="torus"?[Math.PI/2,0,0]:[0,0,0]}>
      {node.shape==="box" && <boxGeometry/>}
      {node.shape==="sphere" && <sphereGeometry args={[0.5,24,16]}/>}
      {node.shape==="cone" && <coneGeometry args={[0.5,1,32]}/>}
      {node.shape==="cylinder" && <cylinderGeometry args={[0.5,0.5,1,32]}/>}
      {node.shape==="torus" && <torusGeometry args={[0.38,0.12,12,32]}/>}
      <meshStandardMaterial color={node.color} roughness={0.65}/>
    </mesh>}
    {node.children?.map((child,i)=><Solid key={i} node={child} t={t}/>)}
  </group>;
};

const Camera:React.FC<{scene:Scene;t:number}> = ({scene,t}) => {
  const camera = useThree(s=>s.camera) as PerspectiveCamera;
  useLayoutEffect(()=>{
    camera.position.set(...vector(scene.camera,"pos",t,[0,0,7]));
    camera.lookAt(...vector(scene.camera,"at",t,[0,0,0]));
    camera.fov=scene.camera.fov || 36;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
  },[scene,camera,t]);
  return null;
};

export const SerieMiga:React.FC<MigaProps> = ({scenes,starts,durationInFrames})=>{
  const frame=useCurrentFrame();
  const {width,height}=useVideoConfig();
  const index=starts.reduce((current,start,i)=>start<=frame?i:current,0);
  const scene=scenes[index];
  if (!scene) return null;
  const end=starts[index+1] ?? durationInFrames;
  const t=(frame-starts[index])/Math.max(1,end-starts[index]-1);
  return <AbsoluteFill style={{background:`linear-gradient(${scene.sky[0]}, ${scene.sky[1]})`}}>
    <ThreeCanvas width={width} height={height} gl={{alpha:true,antialias:true}}>
      <Camera scene={scene} t={t}/>
      <hemisphereLight args={["#fff5e5","#9ba5bb",1.65]}/>
      <directionalLight position={[-4,8,5]} intensity={2.4}/>
      <directionalLight position={[2,4,-3]} intensity={1.1}/>
      {scene.nodes.map((node,i)=><Solid key={i} node={node} t={t}/>)}
    </ThreeCanvas>
  </AbsoluteFill>;
};
