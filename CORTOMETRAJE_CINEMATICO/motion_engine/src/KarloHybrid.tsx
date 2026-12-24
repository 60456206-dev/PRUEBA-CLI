import React, {useMemo} from "react";
import {AbsoluteFill, Img, OffthreadVideo, Sequence, useCurrentFrame} from "remotion";
import {PerspectiveCamera, Vector3} from "three";
import {actionBounds, fitSubjects, moveCamera, vector} from "../MigaCamera.mjs";
import {EDITORIAL_FONT_FACE_CSS} from "./components/TactilePaperStage";
import type {MigaProps} from "./SerieMiga";

type Graphic = {title:string; labels:string[]; at:number; kind:"thermal"|"choice"|"reading"|"track"};
type Stage = MigaProps["scenes"][number] & {highlight?:string;experiment?:{primary:number;referenceIndex:number}};
type Cut = {src:string; start:number; frames:number; graphic?:Graphic; scene?:Stage};
export type HybridProps = {cuts:Cut[]; durationInFrames:number};

const ink="#10293e", gold="#ffcb53", cream="#fff8e8", mint="#58e1cd";
const font="'Montserrat Black', 'Montserrat', sans-serif";
const clamp = (v:number)=>Math.max(0,Math.min(1,v));
const ease = (v:number)=>1-(1-clamp(v))**3;

function Trace({scene,frames,at}:{scene:Stage; frames:number; at:number}) {
  const frame=useCurrentFrame();
  const path=useMemo(()=>{
    const bounds=actionBounds(scene.nodes);
    const lens=new PerspectiveCamera(36,9/16,.1,2000);
    const node=scene.nodes[scene.experiment?.primary??-1]??scene.nodes.find(n=>n.focus&&!n.character);
    if (!node) return [];
    return Array.from({length:frames},(_,i)=>{
      const t=i/Math.max(1,frames-1);
      moveCamera(lens,scene.camera,t);
      fitSubjects(lens,bounds,1080,1920);
      const p=new Vector3(...vector(node,"pos",t,[0,0,0])).project(lens);
      return {x:(p.x+1)*540,y:(1-p.y)*960};
    });
  },[scene,frames]);
  if (!path.length) return null;
  const end=Math.min(frame,at);
  const points=path.slice(Math.max(0,end-30),end+1);
  const p=path[frame];
  const pulse=clamp((frame-at+2)/16);
  const result=clamp((frame-at)/Math.max(1,frames-at-1));
  return <svg width={1080} height={1920} style={{position:"absolute",inset:0}}>
    <polyline points={points.map(q=>[q.x,q.y].join(",")).join(" ")} fill="none" stroke={gold}
      strokeWidth="7" strokeLinecap="round" strokeDasharray="3 18" opacity={.87*(1-pulse)}/>
    {frame>=at-2 && <circle cx={p.x} cy={p.y} r={70+95*pulse} fill="none" stroke={cream}
      strokeWidth={9-6*pulse} opacity={1-pulse}/>}
    {frame>=at && <g opacity={Math.sin(result*Math.PI)}>
      {[0,1,2,3,4,5,6,7].map(i=>
        <path key={i} transform={"translate("+p.x+" "+p.y+") rotate("+(i*45+24*result)+")"}
          d={"M 0 -100 V -"+(119+52*result)} stroke={gold} strokeLinecap="round" strokeWidth={13}/>)}
    </g>}
  </svg>;
}

const Explanation:React.FC<{cut:Cut;g:Graphic}>=({cut,g})=>{
  const frame=useCurrentFrame();
  const title=g.title || cut.scene?.highlight || "";
  const enter=ease((frame+1)/9);
  const arrive=ease((frame-g.at+5)/6);
  const reading=g.kind==="reading";
  const transfer=g.kind==="thermal";
  const reveal=reading?arrive:enter;
  const pair=g.labels.length===2;
  const result=clamp((frame-g.at)/Math.max(1,cut.frames-1-g.at));
  // El movimiento visualiza la comparación incluso cuando los dos cuerpos ya están en reposo.
  const choice=g.kind==="choice";
  const emphasis=(i:number)=>choice
    ? Math.sin(Math.PI*clamp(result*2-i))
    : reading ? Math.sin(result*Math.PI) : 0;
  const gap=reading?116+108*(1-ease(result*1.25)):110;
  const link=transfer&&pair;
  const reach=useMemo(()=>{
    if (!transfer || pair || !cut.scene?.experiment) return 1;
    const {nodes,experiment}=cut.scene;
    const node=nodes[experiment.primary];
    const ref=nodes[experiment.referenceIndex];
    const span=ref.children?.[0]?.size ?? ref.size;
    if (!node || !span) return 1;
    const start=new Vector3(...vector(node,"pos",0,[0,0,0]));
    const end=new Vector3(...vector(node,"pos",1,[0,0,0]));
    return clamp(start.distanceTo(end)/Math.max(...span));
  },[cut.scene,pair,transfer]);
  const chip=(s:string,i:number)=><div key={i} style={{
    width:pair?349:476,padding:"10px 8px",fontSize:Math.min(reading?61:43,Math.floor((pair?523:725)/s.length)),
    background:i===0?gold:mint,color:ink,borderRadius:24,textAlign:"center",boxShadow:"0 7px 0 #092139",
    opacity:reveal,transform:"translateY("+(19*(1-reveal)+19*emphasis(i))+"px) scale("+
      (1+.093*emphasis(i))+")"}}>{s}</div>;
  return <AbsoluteFill style={{fontFamily:font,fontWeight:900}}>
    {g.kind==="track" && cut.scene && <Trace scene={cut.scene} frames={cut.frames} at={g.at}/>}
    {title && <div style={{position:"absolute",top:115,left:74,right:74,display:"flex",alignItems:"center",
      flexDirection:"column",opacity:enter,transform:"translateY("+(24*(enter-1))+"px)"}}>
      <div style={{color:cream,background:ink,borderRadius:30,boxShadow:"0 7px 0 #08192d80",
        textAlign:"center",fontSize:Math.min(52,Math.floor(1360/title.length)),padding:"15px 29px"}}>{title}</div>
      {g.labels.length>0 && <div style={{display:"flex",marginTop:18,alignItems:"center",gap:pair?gap:0}}>
        {g.labels.map(chip)}
      </div>}
      {pair && reading && <div style={{position:"absolute",top:106,fontSize:68,lineHeight:1,color:cream,
        opacity:arrive,transform:"scale("+(1+.22*emphasis(0))+")",textShadow:"0 4px 10px #001325"}}>
        {g.labels[0]===g.labels[1]?"=":"↔"}</div>}
      {link && <svg width="104" height="50" style={{position:"absolute",top:119}}>
        <path d="M 9 26 H 86 M 72 10 L 90 26 L 72 42" stroke={cream} strokeWidth="8" fill="none"
          strokeLinecap="round" strokeLinejoin="round" />
        <circle fill="#ff733f" cx={10+73*((frame%26)/26)} cy={26} r={9}/>
      </svg>}
      {transfer && <svg width="772" height="54" style={{marginTop:12}}>
        <rect x="0" width="772" y="4" height="46" rx="23" fill={ink}/>
        {Array.from({length:15},(_,i)=>{
          const distance=frame/Math.max(1,cut.frames-1);
          const travel=reach*distance;
          const amount=clamp(15*travel-i);
          return <circle key={i} cx={36+50*i} cy="27" r={8+8*amount}
            fill={amount>0?"#ff8537":mint} stroke={amount>0?gold:ink} strokeWidth={3}/>;
        })}
      </svg>}
    </div>}
  </AbsoluteFill>;
};

export const KarloHybrid:React.FC<HybridProps> = ({cuts})=>{
  return <AbsoluteFill style={{background:ink}}>
    <style>{EDITORIAL_FONT_FACE_CSS}</style>
    {cuts.map(cut=><Sequence key={cut.start} from={cut.start} durationInFrames={cut.frames}>
      <OffthreadVideo src={cut.src} muted style={{width:"100%",height:"100%"}}/>
      {cut.graphic && <Explanation cut={cut} g={cut.graphic}/>}
    </Sequence>)}
  </AbsoluteFill>;
};

export const KarloCover:React.FC<{src:string;title:string}>=({src,title})=>
  <AbsoluteFill style={{fontFamily:font,fontWeight:900,background:ink}}>
    <style>{EDITORIAL_FONT_FACE_CSS}</style>
    {src && <Img src={src} style={{width:"100%",height:"100%"}}/>}
    <AbsoluteFill style={{background:"linear-gradient(180deg,transparent 41%,#08172921 50%,#071c31ef 75%,#081927 100%)"}}/>
    <div style={{position:"absolute",bottom:346,left:75,right:74}}>
      <div style={{display:"inline-block",color:ink,background:mint,padding:"12px 30px",borderRadius:22,
        fontSize:39,letterSpacing:1,transform:"rotate(-3deg)"}}>KARLO</div>
      <div style={{color:cream,fontSize:Math.min(100,Math.floor(580/Math.sqrt(Math.max(1,title.length)))),
        letterSpacing:-2,lineHeight:1.06,marginTop:30,overflowWrap:"anywhere",textShadow:"0 7px 0 #071628"}}>
        {title.trim().split(" ").map((w,i,a)=><span key={i} style={{color:i>=a.length-2?gold:cream}}>{w} </span>)}
      </div>
    </div>
  </AbsoluteFill>;
