import React, {useLayoutEffect, useMemo, useRef} from "react";
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from "remotion";
import {ThreeCanvas} from "@remotion/three";
import {useFrame, useThree} from "@react-three/fiber";
import {
  ACESFilmicToneMapping, Box3, Color, Euler, Group, MathUtils, Matrix4, PCFShadowMap, PerspectiveCamera, Quaternion,
  PMREMGenerator, SRGBColorSpace, Vector3,
} from "three";
import {RoundedBoxGeometry} from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import {RoomEnvironment} from "three/examples/jsm/environments/RoomEnvironment.js";
import {surfacePattern} from "./MigaSurfaces";
import {bindOptics} from "./MigaOptics";

type Vec = [number, number, number];
type Pose = {pos?:Vec; rot?:Vec; size?:Vec; at?:Vec};
type Animated = Pose & {keys?:Array<Pose & {t:number}>};
type Finish = "paint"|"rubber"|"cloth"|"metal"|"glass"|"ceramic"|"wood"|"signal";
type Node = Animated & {shape?:string; color?:string; children?:Node[]; material?:Finish; focus?:boolean; character?:string};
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
  signal: {roughness:.54, metalness:0, emissiveIntensity:.28},
};

function vector(node:Animated, field:keyof Pose, t:number, fallback:Vec):Vec {
  let prior = node[field] || fallback;
  let start = 0;
  for (const key of node.keys || []) {
    const next = key[field];
    if (!next) continue;
    if (t <= key.t) {
      const u = MathUtils.clamp((t-start)/(key.t-start),0,1);
      const ease = u*u*(3-2*u);
      return prior.map((v,i)=>v+(next[i]-v)*ease) as Vec;
    }
    start = key.t;
    prior = next;
  }
  return prior;
}

function studioPigment(hex:string, strength:number) {
  const color = new Color(hex);
  const {h,s,l} = color.getHSL({h:0,s:0,l:0}, SRGBColorSpace);
  // En sRGB un blanco cálido puede tener saturación HSL alta pese a su escaso croma.
  const chroma = (1 - Math.abs(2*l - 1)) * s;
  const gain = strength * MathUtils.smoothstep(chroma, .035, .24);
  return color.setHSL(h, s + gain*s*(1-s), l, SRGBColorSpace);
}

const Solid:React.FC<{node:Node;t:number;box:RoundedBoxGeometry;host?:boolean}> = ({node,t,box,host=false}) => {
  const rotation = vector(node,"rot",t,[0,0,0]).map(MathUtils.degToRad) as Vec;
  const finish = node.material ?? "paint";
  const surface = useMemo(()=>surfacePattern(finish),[finish]);
  const onHost = host || node.character === "Karlo" || node.character === "Miga";
  const strength = onHost ? .18 : ["wood","metal","glass"].includes(finish) ? .38 : .96;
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
    {node.children?.map((child,i)=><Solid key={i} node={child} t={t} box={box} host={onHost}/>)}
  </group>;
};

function StudioLight({lighting}:{lighting?:Lighting}) {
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
    <directionalLight position={[-4.5,5.6,3.6]} intensity={2.70} color={lighting?.key ?? "#fff3dd"} castShadow
      shadow-mapSize-width={2048} shadow-mapSize-height={2048} shadow-radius={1} shadow-camera-left={-4}
      shadow-camera-right={4} shadow-camera-top={4} shadow-camera-bottom={-4}
      shadow-camera-near={.1} shadow-camera-far={22} shadow-bias={-.00015} shadow-normalBias={.005}/>
    <directionalLight position={[2.7,3.8,-3.3]} intensity={1.55} color={lighting?.rim ?? "#b1ddff"}/>
  </>;
}

function moveCamera(camera:PerspectiveCamera, shot:Scene["camera"], t:number) {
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
function actionBounds(nodes:Node[]) {
  const times = new Set(Array.from({length:25},(_,i)=>i/24));
  function addKeys(n:Node) {
    n.keys?.forEach(k=>times.add(k.t));
    n.children?.forEach(addKeys);
  }
  nodes.forEach(addKeys);
  const bounds = new Box3();
  const unit = new Box3(new Vector3(-.5,-.5,-.5), new Vector3(.5,.5,.5));
  const torus = new Box3(new Vector3(-.5,-.12,-.5), new Vector3(.5,.12,.5));
  function visit(n:Node,t:number,parent:Matrix4,focus:boolean) {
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

function fitSubjects(camera:PerspectiveCamera, bounds:Box3, width:number, height:number) {
  if (bounds.isEmpty()) {camera.clearViewOffset(); camera.updateProjectionMatrix(); return;}
  camera.setViewOffset(width,height,0,height*.11,width,height);
  const tan = Math.tan(MathUtils.degToRad(camera.fov/2));
  const point = new Vector3();
  let back = 0;
  for (const x of [bounds.min.x,bounds.max.x]) for (const y of [bounds.min.y,bounds.max.y])
    for (const z of [bounds.min.z,bounds.max.z]) {
      point.set(x,y,z).applyMatrix4(camera.matrixWorldInverse);
      const needX = Math.abs(point.x)/(tan*camera.aspect*.84);
      const needY = Math.abs(point.y)/(tan*(point.y>=0?.64:.57));
      back = Math.max(back, point.z + Math.max(needX,needY));
    }
  if (back>0) camera.translateZ(back);
  camera.updateMatrixWorld();
  camera.updateProjectionMatrix();
}

function Shot({scene,t,box}:{scene:Scene;t:number;box:RoundedBoxGeometry}) {
  const root = useRef<Group>(null);
  const optics = useRef<ReturnType<typeof bindOptics>>(null);
  const bounds = useMemo(()=>actionBounds(scene.nodes),[scene]);
  const {camera,size} = useThree();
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
    optics.current?.update();
  },-1);
  return <group ref={root}>{scene.nodes.map((node,i)=><Solid key={i} node={node} t={t} box={box}/>)}</group>;
}

export const SerieMiga:React.FC<MigaProps> = ({scenes,starts,durationInFrames})=>{
  const frame=useCurrentFrame();
  const {width,height}=useVideoConfig();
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
      <StudioLight lighting={scene.lighting}/>
      <Shot key={index} scene={scene} t={t} box={box}/>
    </ThreeCanvas>
  </AbsoluteFill>;
};
