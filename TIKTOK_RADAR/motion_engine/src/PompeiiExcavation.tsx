import React from "react";
import {interpolate, useCurrentFrame, useVideoConfig} from "remotion";

export type PompeiiScene = "overview" | "section" | "white" | "eruption" | "courtyard" |
  "accumulation" | "depth" | "grey" | "sequence" | "time" | "ash" | "excavation";
type Word = {text?: string; startSec: number};
type Point = [number, number];

const ramp = (t: number, start: number, span: number) =>
  interpolate(t, [start, start + span], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});
const fraction = (i: number, salt: number) => {
  const n = Math.sin(i * 127.1 + salt * 311.7) * 43758.5453;
  return n - Math.floor(n);
};
const polygon = (points: Point[]) => points.map(p => p.join(",")).join(" ");

// Orthographic cutaway: x runs along the street, z towards the houses; y is elevation.
const project = (x: number, y: number, z: number): Point => [70 + x + 0.54*z, 604 - y - 0.42*z];
const face = (a: Point, b: Point, c: Point, d: Point) => polygon([a,b,c,d]);

const House: React.FC<{x: number; y: number; scale: number; courtyard?: boolean}> = ({x,y,scale,courtyard}) => (
  <g transform={`translate(${x} ${y}) scale(${scale})`}>
    <path d="M0 0V-65L83-73V-7Z" fill="#e6ba89"/>
    <path d="M83-7V-73L110-88V-23Z" fill="#a77855"/>
    <path d="M0-4V-18L83-25V-11Z" fill="#ad5a43"/>
    <path d="M-6-65L20-91L109-100L84-72Z" fill="#c27353"/>
    <path d="M84-72L109-100L116-88L111-84Z" fill="#98583f"/>
    {Array.from({length:12},(_,i)=><path key={i} d={`M${i*7}-${66+i*.65}l24-26`} stroke="#e3a478" strokeWidth="2"/>)}
    <path d="M31-2v-27a9 9 0 0118-2v27Z" fill="#503f37"/>
    <path d="M10-42l10-1v11l-10 1zm52-5 10-1v11l-10 1z" fill="#65503d"/>
    {courtyard && <g>
      <path d="M-38-47L18-52L23-47L-38-40Z" fill="#ab654b"/>
      {[-34,-11,12].map(v=><g key={v}><path d={`M${v} -41v40`} stroke="#efd7a9" strokeWidth="6"/>
        <path d={`M${v-4} -1h8m-8-40h8`} stroke="#967455" strokeWidth="3"/></g>)}
    </g>}
  </g>
);

const Layer: React.FC<{bottom:number; height:number; fill:string; side:string; top:string;
  surface?:string}> = ({bottom,height,fill,side,top,surface}) => {
  if(height<0.4) return null;
  const y=bottom+height, w=332, d=100;
  return <g>
    <polygon points={face(project(0,bottom,0),project(w,bottom,0),project(w,y,0),project(0,y,0))} fill={fill}/>
    <polygon points={face(project(w,bottom,0),project(w,bottom,d),project(w,y,d),project(w,y,0))} fill={side}/>
    <polygon points={face(project(0,y,0),project(w,y,0),project(w,y,d),project(0,y,d))} fill={top}/>
    {surface && <polygon points={face(project(0,y,0),project(w,y,0),project(w,y,d),project(0,y,d))} fill={surface}/>}
    <path d={`M${project(0,y,0)} L${project(w,y,0)} L${project(w,y,d)}`} fill="none" stroke="#ffeaca" opacity=".42" strokeWidth=".9"/>
  </g>;
};

const town = [0,1,2,3,4,5,6,7,8];
const stones = Array.from({length:95},(_,i)=>({
  x: 5+fraction(i,1)*320, z: fraction(i,2)*94, seed: fraction(i,3), size: 1.7+fraction(i,4)*2.6
})).sort((a,b)=>b.z-a.z);
const ashPuffs = Array.from({length:28},(_,i)=>({u:fraction(i,11), r:fraction(i,12), k:fraction(i,13)}));

export const PompeiiExcavation: React.FC<{scene:PompeiiScene; words?:Word[]; durationInFrames?:number}> =
({scene,words=[],durationInFrames=100}) => {
  const frame=useCurrentFrame(), {fps}=useVideoConfig();
  const t=frame/fps, length=durationInFrames/fps, progress=ramp(t,0,Math.max(.1,length));
  const at=(word:string, fallback:number) => words.find(w=>w.text?.toLocaleLowerCase("es").replace(/[^\p{L}\d]/gu,"")===word)?.startSec ?? length*fallback;
  const is=(...scenes:PompeiiScene[]) => scenes.includes(scene);
  const courtyard=is("courtyard","accumulation"), raining=is("eruption","courtyard","accumulation","depth","time");
  const full=is("overview","section","excavation");
  const white=is("white") ? 71*ramp(t,at("encima",.42),1.15)
    : courtyard ? 22*ramp(t,at(scene==="courtyard"?"piedras":"tanda",.55),1.4)
    : scene==="eruption" ? 10*ramp(t,at("cayeron",.28),2)
    : scene==="depth" ? 32+43*ramp(t,0,2) : 75;
  const grey=full || scene==="ash" ? 41 : scene==="grey" ? 41*ramp(t,at("gris",.83)-.14,.34)
    : scene==="sequence" ? 41*ramp(t,at("grises",.46),.7)
    : scene==="time" ? 12+29*progress : scene==="depth" ? 39*ramp(t,at("depósito",.51),1.2) : 0;
  const current=scene==="ash"?ramp(t,at("corrientes",.42),1.6):0;
  const ash=full?13:scene==="ash"?14*ramp(t,at("dejaron",.82),.65):0;
  const surface=white+grey+ash;
  const night=scene==="time"?Math.sin(Math.PI*progress)*.76:0;
  const zoom=(is("section","grey","sequence")?1.38:scene==="white"?1.52:courtyard?1.16:1.02)+.038*progress;
  const lift=scene==="grey"?15*ramp(t,at("arriba",.43),1.0):0;
  // Expose the interior instead of moving a camera through an opaque wall.
  const cut=is("section")?ramp(t,at("corte",.36),1.3):1;
  const plume=scene==="eruption"?ramp(t,0,.9):0;
  return <svg width="100%" height="100%" viewBox="0 0 540 960" preserveAspectRatio="xMidYMid slice">
    <defs>
      <linearGradient id="p-sky" x2="0" y2="1"><stop stopColor="#487d94"/><stop offset=".55" stopColor="#f0c9a6"/><stop offset="1" stopColor="#f5ddb6"/></linearGradient>
      <linearGradient id="p-ground" x2=".3" y2="1"><stop stopColor="#cda17c"/><stop offset=".52" stopColor="#af8566"/><stop offset="1" stopColor="#624e4b"/></linearGradient>
      <linearGradient id="p-dust" x2="0" y2="1"><stop stopColor="#6e6770"/><stop offset="1" stopColor="#baab9c"/></linearGradient>
      <radialGradient id="p-sun"><stop stopColor="#fff4cd"/><stop offset=".34" stopColor="#ffe5b3" stopOpacity=".86"/><stop offset="1" stopColor="#ffe3b0" stopOpacity="0"/></radialGradient>
      <pattern id="p-white" width="27" height="21" patternUnits="userSpaceOnUse">
        <rect width="27" height="21" fill="#efe0ba"/><path d="M1 3l4-2 4 3-2 4-5 1Zm14 5 5-1 3 4-4 3-5-2Zm-8 8 3-2 4 3-2 3-5-1Z" fill="#cfb997"/>
        <path d="M2 3l3-1 3 2-5 2zm13 6 4-1 2 2-5 1z" fill="#fff5d8"/></pattern>
      <pattern id="p-grey" width="23" height="17" patternUnits="userSpaceOnUse"><rect width="23" height="17" fill="#827e80"/>
        <path d="M1 5l4-3 4 1 1 4-5 2Zm11 7 5-3 4 2-2 4-5 1Z" fill="#a8a2a2"/><path d="M8 11l2 2-2 2-3-2Z" fill="#59596a"/></pattern>
      <pattern id="p-soil" width="39" height="27" patternUnits="userSpaceOnUse"><rect width="39" height="27" fill="#9c6f55"/>
        <path d="M0 8q9-3 19 0t20-1M3 19q8-2 16 0" stroke="#b58a68" fill="none" strokeWidth="2"/></pattern>
      <pattern id="p-paving" width="43" height="22" patternUnits="userSpaceOnUse" patternTransform="skewX(-36)">
        <rect width="43" height="22" fill="#797e79"/><path d="M0 1h43M0 12h43M12 0v11m19 1v10" stroke="#454b4a" strokeWidth="2"/></pattern>
    </defs>
    <rect width="540" height="500" fill="url(#p-sky)"/>
    <circle cx={390-160*night} cy={200+130*night} r="112" fill="url(#p-sun)"/>
    <path d="M0 395L50 371 117 364 183 324 224 306 260 264 284 240 307 243 322 259 353 275 385 280 424 313 492 335 540 332V467H0Z" fill="#7c8385"/>
    <path d="M0 409l153-55 88-52 43-62 15 6-31 68-58 56 82-56 18-59 30 45 66 40 134 25v106H0Z" fill="#9b9290"/>
    <path d="M0 424l86-31 84 8 95-40 89 17 111-38 75 19v100H0Z" fill="#aba199"/>
    {plume>0 && <g opacity={plume}>{ashPuffs.map(({u,r,k},i)=>{
      const phase=(u+t*.12)%1;
      return <ellipse key={i} cx={296+phase*48+(r-.5)*phase*95} cy={245-phase*167}
        rx={4+phase*(22+k*13)} ry={4+phase*19} fill={i%2?"#8a8281":"#746f75"} opacity={.25+.52*Math.sin(phase*Math.PI)}/>;
    })}</g>}
    <path d="M0 444Q230 395 540 424V960H0Z" fill="url(#p-ground)"/>
    <g opacity=".70">{town.map(i=><House key={i} x={i*68-28} y={438+9*Math.sin(i*1.9)} scale={.55+.11*fraction(i,3)}/>)}</g>
    <path d="M0 498q139-42 294-13t246-21M0 785q177-59 348-28t192-17M0 849q137-20 255-12" fill="none" stroke="#d8ba94" strokeWidth="2" opacity=".4"/>
    <rect width="540" height="960" fill="#172a49" opacity={night}/>
    <g transform={`translate(270 ${525+lift}) scale(${zoom}) translate(-270 -525)`}>
      <ellipse cx="273" cy="630" rx="213" ry="39" fill="#4c3d3d" opacity=".20"/>
      {courtyard ? <g><House x={120} y={543} scale={1.28} courtyard/><House x={311} y={523} scale={1.06}/></g>
        : <g><House x={98} y={534} scale={.84}/><House x={326} y={512} scale={.76}/></g>}
      <Layer bottom={-47} height={43} fill="url(#p-soil)" side="#805d4e" top="#b59574"/>
      <Layer bottom={-4} height={8} fill="#4e5353" side="#393e40" top="url(#p-paving)"/>
      {white>.4 && <Layer bottom={4} height={white} fill="url(#p-white)" side="#c8b38c" top="#e9d7af"/>}
      <Layer bottom={4+white} height={grey} fill="url(#p-grey)" side="#686670" top="#aba5a2"/>
      <Layer bottom={4+white+grey} height={ash} fill="#b9aa9c" side="#90857f" top="#cfc2ab"/>
      {cut<1 && <polygon points={face(project(0,-4,0),project(332,-4,0),project(332,4+surface,0),project(0,4+surface,0))}
        fill="url(#p-soil)" opacity={1-cut}/>}
      {stones.map(({x,z,seed,size},i)=>{
        const scatter=(courtyard || is("white","eruption")) && white<3;
        if(scatter && seed>.10+.65*progress) return null;
        const [sx,sy]=project(x,4+surface,z);
        return <g key={i} transform={`translate(${sx} ${sy}) scale(${size/3})`}>
          <ellipse cx="1.5" cy="1" rx="4" ry="1.45" fill="#443e3a" opacity=".24"/>
          <path d="M-3 0l1-2.4 3-.7 2.1 2-1 2-3.8.4Z" fill={ash>3?"#ad9e8d":grey>2?"#85818a":"#fff0c8"}/>
          <path d="M-2 1l2-1 3-1-1 2-3.8.4Z" fill={grey>2?"#66636a":"#c3af8d"}/></g>;
      })}
      {raining && <g>{stones.slice(0,53).map(({x,z,seed,size},i)=>{
        const phase=(seed+t*(.62+seed*.23))%1;
        const [sx,sy]=project(x,4+surface+(1-phase)*190,z);
        return <ellipse key={i} cx={sx+8*(1-phase)} cy={sy} rx={size*.62} ry={size*.8}
          fill={grey>3?"#898389":"#f7e4bc"} stroke="#9a897a" strokeWidth=".65" opacity={Math.min(1,phase*7,(1-phase)*8)}/>;
      })}</g>}
      {scene==="ash" && <g opacity={current*(1-.55*ramp(t,at("dejaron",.82),.65))}>
        {ashPuffs.map(({u,r,k},i)=><ellipse key={i} cx={-40+current*(480+70*u)-u*220} cy={469-r*32+k*12}
          rx={22+u*30} ry={12+r*15} fill="url(#p-dust)" opacity={.35+.25*k}/>)}</g>}
      {scene==="depth" && <g opacity={ramp(t,at("depósito",.5),.45)} transform="translate(57 600)">
        <path d="M0 0V-123" stroke="#514c42" strokeWidth="5"/>
        {[0,1,2,3].map(i=><path key={i} d={`M-7 ${-i*41}h14`} stroke="#f2d18a" strokeWidth="4"/>)}</g>}
      {is("overview","section","excavation") && <g transform="translate(49 606)">
        <path d="M0 0l4-21 4 21m-4-20 1-16 12 7 9-5" stroke="#5c4739" strokeWidth="4.8" fill="none" strokeLinecap="round"/>
        <path d="M0-39h11l1 18H0Z" fill="#aa664a"/><circle cx="5" cy="-44" r="5.7" fill="#bd8866"/>
        <path d="M-3-48h18l-3-2-2-3H3l-2 4Z" fill="#675444"/></g>}
    </g>
    <path d="M0 891q103-45 196-26m145-42q116-23 199-11" stroke="#e7caad" strokeWidth="1.6" fill="none" opacity=".35"/>
  </svg>;
};
