import React, {useLayoutEffect, useMemo, useRef} from "react";
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from "remotion";
import {ThreeCanvas} from "@remotion/three";
import {useFrame, useThree} from "@react-three/fiber";
import {
  ACESFilmicToneMapping, Box3, Color, Fog, Group, MathUtils, Object3D, PCFShadowMap, PerspectiveCamera,
  PMREMGenerator, SRGBColorSpace, Vector3,
} from "three";
import {RoundedBoxGeometry} from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import {RoomEnvironment} from "three/examples/jsm/environments/RoomEnvironment.js";
import {surfacePattern} from "./MigaSurfaces";
import {actionBounds, fitSubjects, moveCamera, vector} from "../MigaCamera.mjs";
import {bindOptics} from "./MigaOptics";

type Vec = [number, number, number];
type Pose = {pos?:Vec; rot?:Vec; size?:Vec; at?:Vec};
type Ease = "smooth"|"linear"|"gravity"|"decelerate"|"hold";
type Animated = Pose & {keys?:Array<Pose & {t:number; ease?:Ease}>};
type Finish = "paint"|"rubber"|"cloth"|"metal"|"glass"|"ceramic"|"wood"|"signal"|"skin"|"stone"|"water";
type Node = Animated & {curve?:"linear"|"smooth"|"fall"; speech?:Vec[]; shape?:string; color?:string; children?:Node[]; material?:Finish; focus?:boolean; character?:string};
type Move = "locked"|"dolly"|"arc"|"truck"|"pedestal";
type Lighting = {key:string; fill:string; rim:string; exposure:number};
type Scene = {sky:string[]; lighting?:Lighting; camera:Animated & {fov?:number; move?:Move}; nodes:Node[]};
export type MigaProps = {scenes:Scene[]; starts:number[]; durationInFrames:number};

const finishes = {
  paint: {roughness:.40, metalness:.12, clearcoat:.32, clearcoatRoughness:.29},
  rubber: {roughness:.84, metalness:0},
  cloth: {roughness:.89, metalness:0, sheen:.42, sheenRoughness:.85, sheenColor:"#a4aeba"},
  metal: {roughness:.25, metalness:.76, clearcoat:.22},
  glass: {roughness:.10, metalness:0, clearcoat:.72, ior:1.48},
  ceramic: {roughness:.23, metalness:.04, clearcoat:.48},
  wood: {roughness:.64, metalness:0, clearcoat:.08},
  stone: {roughness:.81, metalness:.01},
  skin: {roughness:.63, metalness:0, sheen:.12, sheenColor:"#cf896b", sheenRoughness:.8},
  water: {roughness:.16, metalness:0, clearcoat:.84, clearcoatRoughness:.14, ior:1.333},
  signal: {roughness:.54, metalness:0, emissiveIntensity:.28},
};

function studioPigment(hex:string, strength:number) {
  const color = new Color(hex);
  const {h,s,l} = color.getHSL({h:0,s:0,l:0}, SRGBColorSpace);
  // En sRGB un blanco cálido puede tener saturación HSL alta pese a su escaso croma.
  const chroma = (1 - Math.abs(2*l - 1)) * s;
  const gain = strength * MathUtils.smoothstep(chroma, .035, .24);
  return color.setHSL(h, s + gain*s*(1-s), l, SRGBColorSpace);
}

const Solid:React.FC<{node:Node;t:number;box:RoundedBoxGeometry;clock:{value:number};host?:boolean}> = ({node,t,box,clock,host=false}) => {
  const rotation = vector(node,"rot",t,[0,0,0]).map(MathUtils.degToRad) as Vec;
  const finish = node.material ?? "paint";
  const surface = useMemo(()=>surfacePattern(finish,clock),[finish,clock]);
  const onHost = host || node.character === "Karlo" || node.character === "Miga";
  const strength = onHost ? .18 : ["wood","metal","glass","stone","water","skin"].includes(finish) ? .38 : .96;
  const pigment = useMemo(()=>studioPigment(node.color ?? "#ffffff", strength),[node.color,strength]);
  return <group position={vector(node,"pos",t,[0,0,0])} rotation={rotation} scale={vector(node,"size",t,[1,1,1])}
    userData={{focus:node.focus}}>
    {node.shape && <mesh castShadow={finish!=="glass"} receiveShadow
      userData={{optic:finish==="glass" || finish==="metal" ? finish : undefined}}
      rotation={node.shape==="torus"?[Math.PI/2,0,0]:[0,0,0]}>
      {node.shape==="box" && <primitive object={box} attach="geometry" />}
      {node.shape==="sphere" && <sphereGeometry args={[.5,32,20]}/>}
      {node.shape==="cone" && <coneGeometry args={[.5,1,40]}/>}
      {node.shape==="cylinder" && <cylinderGeometry args={[.5,.5,1,40]}/>}
      {node.shape==="torus" && <torusGeometry args={[.38,.12,14,40]}/>}
      <meshPhysicalMaterial color={pigment} {...finishes[finish]}
        {...(surface ? {onBeforeCompile:surface,customProgramCacheKey:()=>finish} : {})} emissive={finish==="signal"?pigment:"#000000"}/>
    </mesh>}
    {node.children?.map((child,i)=><Solid key={i} node={child} t={t} clock={clock} box={box} host={onHost}/>)}
  </group>;
};

function StudioLight({lighting,bounds}:{lighting?:Lighting;bounds:Box3}) {
  // Mantener la cobertura de la sombra fija durante todo el plano.
  const rig = useMemo(()=>{
    const target = new Object3D();
    bounds.getCenter(target.position);
    const radius = bounds.isEmpty() ? 4 : Math.max(.8,bounds.getSize(new Vector3()).length()*.76);
    const key = new Vector3(-4.5,5.6,3.6).normalize().multiplyScalar(2.4*radius).add(target.position);
    return {target,radius,key};
  },[bounds]);
  const {target,radius,key} = rig;
  const {gl, scene} = useThree();
  useLayoutEffect(()=>{
    gl.toneMappingExposure = lighting?.exposure ?? 1.04;
  },[gl,lighting]);
  useLayoutEffect(()=>{
    const studio = new RoomEnvironment();
    const pmrem = new PMREMGenerator(gl);
    const target = pmrem.fromScene(studio,.04);
    const previous = scene.environment;
    scene.environment = target.texture;
    const previousIntensity = scene.environmentIntensity;
    scene.environmentIntensity = .30;
    studio.dispose();
    pmrem.dispose();
    return ()=>{scene.environment=previous; scene.environmentIntensity=previousIntensity; target.dispose();};
  },[gl,scene]);
  return <>
    <hemisphereLight args={[lighting?.fill ?? "#f4f5ff","#796752",.50]}/>
    <primitive object={target}/>
    <directionalLight target={target} position={key} intensity={2.70} color={lighting?.key ?? "#fff3dd"} castShadow
      shadow-mapSize-width={2048} shadow-mapSize-height={2048} shadow-radius={1} shadow-camera-left={-radius}
      shadow-camera-right={radius} shadow-camera-top={radius} shadow-camera-bottom={-radius}
      shadow-camera-near={.1} shadow-camera-far={radius*5} shadow-bias={-.00015} shadow-normalBias={radius*.00125}/>
    <directionalLight position={[2.7,3.8,-3.3]} intensity={1.55} color={lighting?.rim ?? "#b1ddff"}/>
  </>;
}

function Shot({scene,t,box,clock}:{scene:Scene;t:number;box:RoundedBoxGeometry;clock:{value:number}}) {
  const root = useRef<Group>(null);
  const optics = useRef<ReturnType<typeof bindOptics>>(null);
  const bounds = useMemo(()=>actionBounds(scene.nodes),[scene]);
  const {camera,size,scene:world} = useThree();
  const depth = useMemo(()=>({
    fog:new Fog(scene.sky[1]), centre:bounds.getCenter(new Vector3()),
    radius:Math.max(.1,bounds.getSize(new Vector3()).length()*.5),
  }),[bounds,scene]);
  useLayoutEffect(()=>{
    const previous=world.fog;
    if (!bounds.isEmpty()) world.fog=depth.fog;
    return ()=>{world.fog=previous;};
  },[bounds,world,depth]);
  useLayoutEffect(()=>{
    const group=root.current!;
    optics.current=bindOptics(group,scene.sky);
    return ()=>{optics.current?.dispose(); optics.current=null;};
  },[scene]);
  useFrame(()=>{
    root.current!.updateWorldMatrix(true,true);
    const lens=camera as PerspectiveCamera;
    moveCamera(lens,scene.camera,t);
    fitSubjects(lens,bounds,size.width,size.height);
    // La bruma comienza detrás de la acción, sin aclarar la cara ni la evidencia.
    depth.fog.near=lens.position.distanceTo(depth.centre)+depth.radius;
    depth.fog.far=depth.fog.near+Math.max(depth.fog.near,depth.radius*9);
    optics.current?.update();
  },-1);
  return <>
    <StudioLight lighting={scene.lighting} bounds={bounds}/>
    <group ref={root}>{scene.nodes.map((node,i)=><Solid key={i} node={node} t={t} clock={clock} box={box}/>)}</group>
  </>;
}

export const SerieMiga:React.FC<MigaProps> = ({scenes,starts,durationInFrames})=>{
  const frame=useCurrentFrame();
  const {width,height,fps}=useVideoConfig();
  const clock=useMemo(()=>({value:frame/fps}),[fps]);
  useLayoutEffect(()=>{clock.value=frame/fps;},[frame,fps,clock]);
  const index=starts.reduce((current,start,i)=>start<=frame?i:current,0);
  const scene=scenes[index];
  const box=useMemo(()=>{
    const geo=new RoundedBoxGeometry(1,1,1,2,.045);
    geo.setIndex(Array.from({length:geo.getAttribute("position").count},(_,i)=>i));
    return geo;
  },[]);
  useLayoutEffect(()=>()=>box.dispose(),[box]);
  if (!scene) return null;
  const end=starts[index+1] ?? durationInFrames;
  const t=(frame-starts[index])/Math.max(1,end-starts[index]-1);
  return <AbsoluteFill style={{background:`linear-gradient(${scene.sky[0]}, ${scene.sky[1]})`}}>
    <ThreeCanvas width={width} height={height} shadows={{type:PCFShadowMap}}
      gl={{alpha:true, antialias:true, toneMapping:ACESFilmicToneMapping, toneMappingExposure:1.04}}>
      <Shot key={index} scene={scene} t={t} clock={clock} box={box}/>
    </ThreeCanvas>
  </AbsoluteFill>;
};
