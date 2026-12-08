"""Carta de Smith de impedancias. Render vectorial nativo, 1080×1920 a 24 fps.
Dependencias: cairocffi, libcairo, FFmpeg y fuentes Montserrat / DejaVu Sans.
Ejecutar en la carpeta de la entrega después de generar la locución.
"""
import bisect
import json
import math
import subprocess as sp
import sys
import unicodedata
from pathlib import Path

import cairocffi as ca

W, H, FPS, SECONDS = 1080, 1920, 24, 64
TAU = 2 * math.pi
CYAN, GOLD, PINK = (0.19, .91, .97), (1, .73, .32), (.94, .46, .74)
WHITE, MUTED = (.94, .98, .99), (.67, .75, .79)
GRID, FINE = (.39, .68, .74), (.22, .43, .48)
BASE = Path(__file__).resolve().parent.parent
TITLE = ["¿Dónde cabe el infinito?", "La carta de Smith", "Un punto, una carga",
         "El centro", "Los dos extremos", "Resistencia constante", "Reactancia",
         "Primero, normaliza", "Encuentra el cruce", "¿Cuánto se refleja?", "Vuelta al centro"]
ACTIONS = [
    "Comprimir una sucesión de resistencias sobre el diámetro real y mostrar cómo se estrechan los intervalos.",
    "Desplegar las dos familias de curvas hacia su límite común y fijar el infinito en el extremo derecho.",
    "Explorar el interior pasivo con un cursor que proyecta sus dos coordenadas y calcula la impedancia.",
    "Reducir el vector de reflexión hasta que su extremo se funde con la referencia de cincuenta ohmios.",
    "Confrontar cortocircuito y abierto en extremos opuestos mientras una regla recorre el diámetro.",
    "Seguir una circunferencia tangente completa y dejar una estela que conserva la resistencia.",
    "Construir los dos arcos conjugados a cada lado del eje y leer el signo de la reactancia.",
    "Dividir los ohmios de la carga por la referencia y anclar el valor normalizado a su marca del eje.",
    "Encontrar el cruce de resistencia y reactancia con dos frentes de trazado independientes.",
    "Graduar un radio oblicuo en la dirección del cruce y medir la longitud de la reflexión.",
    "Cancelar la reactancia en una trayectoria de resistencia fija que termina en adaptación.",
]
def smooth(v):
    v = min(1, max(0, v))
    return v*v*(3-2*v)

def gamma(r,x=0):
    z=complex(r,x)
    return (z-1)/(z+1)

def resistance(r):
    return [r/(r+1)+complex(math.cos(TAU*i/180),math.sin(TAU*i/180))/(r+1)
            for i in range(181)]

def reactance(x):
    # Parametrizar por el ángulo de la circunferencia evita singularidades en el abierto.
    center=complex(1,1/x)
    first=gamma(0,x)-center
    start=math.atan2(first.imag,first.real)
    end=-math.copysign(math.pi/2,x)
    delta=(end-start+math.pi)%TAU-math.pi
    return [center+abs(1/x)*complex(math.cos(start+delta*i/150),math.sin(start+delta*i/150))
            for i in range(151)]

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD',s.lower()) if c.isalpha())

def number(v):
    return f"{v:.2f}".rstrip("0").rstrip(".").replace(".",",")

class Plate:
    def __init__(self):
        self.surface=ca.ImageSurface(ca.FORMAT_RGB24,W,H)
        self.c=ca.Context(self.surface)
        self.c.set_line_cap(ca.LINE_CAP_ROUND)
        self.c.set_line_join(ca.LINE_JOIN_ROUND)
        self.cx, self.cy, self.rad = 520, 865, 410

    def pt(self,z):
        return self.cx+self.rad*z.real,self.cy-self.rad*z.imag

    def ink(self,color,alpha=1):
        self.c.set_source_rgba(*color,max(0,min(1,alpha)))

    def stroke(self,points,col,width=3,alpha=1,dash=()):
        if len(points)<2 or alpha<=0: return
        c=self.c;c.new_path()
        c.move_to(*points[0])
        for p in points[1:]: c.line_to(*p)
        self.ink(col,alpha);c.set_dash(dash);c.set_line_width(width);c.stroke();c.set_dash(())

    def curve(self,points,col,width=4,alpha=1,fraction=1,glow=False):
        n=min(len(points)-1,max(0,(len(points)-1)*fraction))
        whole=int(n); sample=list(points[:whole+1])
        if whole<len(points)-1: sample.append(points[whole]+(points[whole+1]-points[whole])*(n-whole))
        xy=[self.pt(z) for z in sample]
        if glow:
            self.stroke(xy,col,width+14,.07*alpha)
            self.stroke(xy,col,width+6,.14*alpha)
        self.stroke(xy,col,width,alpha)
        return sample[-1]

    def circle(self,x,y,r,col,width=2,alpha=1,fill=False):
        if r<=0 or alpha<=0:return
        c=self.c;c.new_path();c.arc(x,y,r,0,TAU);self.ink(col,alpha)
        if fill:c.fill()
        else:c.set_line_width(width);c.stroke()

    def dot(self,z,col,t,scale=1):
        x,y=self.pt(z)
        grad=ca.RadialGradient(x,y,0,x,y,29*scale)
        grad.add_color_stop_rgba(0,*col,.56);grad.add_color_stop_rgba(1,*col,0)
        self.c.set_source(grad);self.c.arc(x,y,29*scale,0,TAU);self.c.fill()
        self.circle(x,y,(12+5*(.5+.5*math.sin(3*t)))*scale,col,1.8,.82)
        self.circle(x,y,7*scale,col,fill=True)
        self.circle(x,y,2.4*scale,WHITE,fill=True)

    def label(self,text,x,y,size,col=WHITE,align="left",bold=False,family="Montserrat",limit=955):
        c=self.c
        # DejaVu Sans incluye letras griegas e infinito en el mismo juego tipográfico.
        if any(v in text for v in ("Γ","Ω","∞","≈","→","−","÷","·","∠","×")):family="DejaVu Sans"
        c.select_font_face(family,ca.FONT_SLANT_NORMAL,ca.FONT_WEIGHT_BOLD if bold else ca.FONT_WEIGHT_NORMAL)
        c.set_font_size(size)
        ext=c.text_extents(text);width=ext[4]
        if width>limit:c.set_font_size(size*limit/width);width=c.text_extents(text)[4]
        if align=="center":x-=width/2
        if align=="right":x-=width
        c.move_to(x,y);self.ink(col);c.show_text(text)

    def note(self,headline,explain,col=WHITE):
        self.label(headline,84,1432,74,col,bold=True,limit=895)
        self.label(explain,87,1514,36,MUTED,limit=884)

    def ring(self,zradius,col,width=2,alpha=1):
        self.circle(self.cx,self.cy,zradius*self.rad,col,width,alpha)

    def grid(self,strength=1,opening=1,shift=0):
        # Changing the real reference impedance produces a Möbius motion inside the unit disk.
        # Both endpoints stay fixed. The labeled final position uses the 50 Ω reference.
        def projected(seq):
            return [(z+shift)/(1+shift*z) for z in seq] if abs(shift)>.0001 else seq
        c=self.c
        # The graticule is drawn over pure black, with no colored interior matte.
        for i,r in enumerate((.1,.2,.33,.5,.75,1,1.5,2,3,5,10)):
            major=r in (.2,.5,1,2,5)
            self.curve(projected(R_GRID[r]),GRID if major else FINE,2.8 if major else 1.8,
                       strength*(.95 if major else .85),smooth(opening*1.6-i*.05))
        for i,x in enumerate((.1,.2,.33,.5,.75,1,1.5,2,3,5,10)):
            for sign in (-1,1):
                major=x in (.2,.5,1,2,5)
                self.curve(projected(X_GRID[sign*x]),GRID if major else FINE,2.6 if major else 1.65,
                           strength*(.94 if major else .78),smooth(opening*1.65-i*.045))
        self.stroke([self.pt(-1),self.pt(1)],GRID,2.4,max(.55,strength))
        self.ring(1,GRID,3.8,.95)
        for deg in range(0,360,5):
            a=math.radians(deg); u=complex(math.cos(a),math.sin(a))
            self.stroke([self.pt(u*1.005),self.pt(u*(1.028 if deg%30==0 else 1.015))],
                        MUTED,1.7 if deg%30==0 else 1.1,.8 if deg%30==0 else .55)

    def frame(self,idx,t,begin,end,words,cover=False):
        c=self.c;c.set_source_rgb(0,0,0);c.paint()
        p=min(1,max(0,(t-begin)/(end-begin)))
        def word(s,n=0):
            vals=[w for w in words if norm(w["text"])==norm(s)]
            return vals[n]["start"] if len(vals)>n else begin
        def go(a,b):
            return smooth((t-a)/max(.06,b-a))
        def line(a,b,col,width=4,alpha=1,dash=()):
            self.stroke([self.pt(a),self.pt(b)],col,width,alpha,dash)
        def trail(seq,col,progress):
            z=self.curve(seq,col,4.8,1,max(.001,progress),True)
            # A narrow comet tail follows the exact curve. Its oldest segment is faintest.
            n=min(len(seq)-1,int(progress*(len(seq)-1)))
            for span,alpha,width in ((18,.14,12),(10,.30,8),(4,.94,4)):
                tail=seq[max(0,n-span):n+1]
                if len(tail)>1:self.curve(tail,col,width,alpha)
            self.dot(z,col,t)
        # Continuous camera positions keep the grid in frame while directing the eye
        # from the limiting endpoint to the cursor, the upper arcs and the final origin.
        track=((510,880,350),(478,846,426),(513,896,357),(547,825,417),
               (517,891,360),(482,866,411),(552,813,392),(493,896,393),
               (535,840,445),(466,895,373),(541,868,419),(518,820,350))
        ease=.65*p+.35*smooth(p)
        self.cx,self.cy,self.rad=(left+(right-left)*ease for left,right in zip(track[idx],track[idx+1]))
        self.label(TITLE[idx],80,330,76,WHITE,bold=True,limit=910)
        self.grid((.42,.82,.78,.59,.53,.54,.52,.65,.64,.50,.67)[idx],
                  .18+.82*go(begin,word("infinito")) if idx==1 else 1,
                  -.78*(1-go(begin,word("infinito"))) if idx==1 else 0)
        if idx==0:
            q=go(begin,end-.15)
            for r in (0,.25,.5,1,2,5,10):
                z=gamma(r); x,y=self.pt(z)
                self.stroke([(x,y-9),(x,y+10)],GOLD,2.6)
            z=-.93+1.90*(1-(1-q)**2)
            line(-.93,z,GOLD,5);self.dot(z,GOLD,t)
            for rv in (0,.5,1,3):
                a,b=self.pt(gamma(rv))
                self.label(str(round(rv*50)),a,b+44,29,MUTED,"center")
            value=50*(1+z)/(1-z)
            self.note(f"{round(value):,} Ω".replace(","," "),"Resistencias crecientes sobre el diámetro",GOLD)
        elif idx==1 or cover:
            q=go(begin,word("infinito")+.15)
            self.curve(R_GRID[1],CYAN,4.5,.92,q,True)
            self.curve(X_GRID[1],GOLD,4.5,.95,q,True)
            # The limit arrives on the word "infinito"; the two curves share the same rim point.
            head=X_GRID[1][round(q*(len(X_GRID[1])-1))]
            self.dot(head,GOLD,t)
            x,y=self.pt(1)
            if q>.90:self.label("∞",x,y-31,52,GOLD,"center",True)
            self.note("El infinito","en un círculo finito",GOLD)
        elif idx==2:
            a=TAU*(.07+.38*p)
            z=(.38+.18*p)*complex(math.cos(a),math.sin(a))
            line(complex(z.real,-math.sqrt(1-z.real**2)),z,CYAN,2.8,.68,(7,8))
            line(complex(-math.sqrt(1-z.imag**2),z.imag),z,CYAN,2.8,.68,(7,8))
            self.dot(z,CYAN,t,1.18)
            v=(1+z)/(1-z)
            self.note(f"z = {number(v.real)} + j{number(v.imag)}","Impedancia normalizada de la carga",CYAN)
        elif idx==3:
            q=go(begin,word("también")+.15); z=(1-q)*(.55+.32j)
            for ratio in (.28,.56,.82):
                self.ring(abs(z)*ratio,CYAN,1.7,.42*(1-q))
            self.ring(abs(z),CYAN,3.6,.9)
            line(0j,z,CYAN,4,.88);self.dot(z,CYAN,t,1.17)
            self.note("50 Ω = 50 Ω" if q>=.99 else "Línea de 50 Ω",
                      "Carga adaptada   ·   Γ = 0" if q>=.99 else "El punto se acerca al centro",CYAN)
        elif idx==4:
            q=go(word("recorre"),word("izquierda")+.12)
            u=go(word("derecha")-.22,word("infinita")+.12)
            z=-q+2*u
            line(-1,1,GOLD,3.4,.84);self.dot(z,GOLD,t)
            x,y=self.pt(-1);self.label("0 Ω",x+5,y-31,38,GOLD,bold=True)
            x,y=self.pt(1);self.label("∞",x-2,y-31,49,GOLD,"right",True)
            self.note("Cortocircuito" if u<.5 else "Circuito abierto",
                      "Extremo izquierdo   ·   Γ = −1" if u<.5 else "Extremo derecho   ·   Γ = +1",GOLD)
        elif idx==5:
            # Draw from the real axis, circle counterclockwise, and return there.
            ring=R_GRID[.5]; ring=ring[90:-1]+ring[:91]
            trail(ring,CYAN,.022+.978*p)
            self.note("r = 0,5","Un mismo valor de resistencia",CYAN)
        elif idx==6:
            q=go(begin,word("inductiva")+.13)
            u=go(word("abajo")-.12,end-.3)
            trail(X_GRID[1],CYAN,max(.015,q))
            if t>=word("abajo")-.12:trail(X_GRID[-1],PINK,max(.02,u))
            x,y=self.pt(gamma(.38,1));self.label("+j",x-12,y-26,42,CYAN,"right",True)
            if u>0:
                x,y=self.pt(gamma(.38,-1));self.label("−j",x-12,y+47,42,PINK,"right",True)
            self.note("Inductiva" if u<.05 else "Capacitiva",
                      "Arriba   ·   x > 0" if u<.05 else "Abajo   ·   x < 0",CYAN if u<.05 else PINK)
        elif idx==7:
            q=go(begin,word("uno")+.08)
            x,y=self.pt(0);self.ring(.07+.26*(1-q),GOLD,2,1-.5*q)
            line(-1,0,GOLD,4,q);self.dot(0,GOLD,t,1.15)
            self.label("1",x,y-35,44,GOLD,"center",True)
            self.note("50 Ω ÷ 50 Ω = 1","Resistencia ÷ impedancia de referencia",GOLD)
        elif idx==8:
            cross=gamma(1,1); phase=math.atan2(cross.imag,cross.real-.5)
            # Starting at z=1 on the horizontal axis, R=1 reaches z=1+j by a clockwise arc.
            path=[.5+.5*complex(math.cos(math.pi+(phase-math.pi)*i/100),
                                  math.sin(math.pi+(phase-math.pi)*i/100)) for i in range(101)]
            self.curve(R_GRID[1],CYAN,3,.72)
            q=go(begin,word("inductiva")+.12)
            trail(path,CYAN,max(.02,q))
            rvalues=[i/130 for i in range(131)]
            u=go(word("arco")-.25,word("cruce")+.15)
            if t>word("arco")-.25:
                self.curve(X_GRID[1],GOLD,2.6,.5,u)
                trail([gamma(r,1) for r in rvalues],GOLD,max(.015,u))
            if u>.98:self.dot(cross,WHITE,t,1.16)
            self.note("z = 1 + j1","Z = 50 + j50 Ω",WHITE)
        elif idx==9:
            cross=gamma(1,1);length=abs(cross); direction=cross/length
            q=go(begin,word("radio")+.15); u=go(word("radio"),word("cinco")+.16)
            line(0j,direction,GOLD,2.6,.70,(9,9))
            for i in range(11):
                v=direction*i/10; dv=direction*1j*(.023 if i%5==0 else .012)
                line(v-dv,v+dv,GOLD,2,.90)
            line(0j,direction*q,GOLD,2.3,.80)
            line(0j,cross*u,CYAN,7);self.dot(cross,CYAN,t)
            if u>.82:
                a,b=self.pt(cross)
                self.label("0,447",a-24,b-12,34,CYAN,"right",True)
            a,b=self.pt(direction)
            self.label("1",a+14,b-8,36,GOLD,"left",True)
            self.note("≈ 45 %" if u>.45 else "Distancia / radio",
                      "Amplitud de tensión reflejada" if u>.45 else "La longitud total del radio vale uno",CYAN)
        else:
            q=go(begin,word("centro")+.20)
            path=[gamma(1,1-i/120) for i in range(121)]
            self.curve(path,PINK,3,.55);trail(path,CYAN,max(.008,q))
            if q>.98:
                self.circle(self.cx,self.cy,16+20*(.5+.5*math.sin(t*3)),CYAN,1.6,.6)
            self.note("Γ = 0" if q>.98 else "50 + jX Ω",
                      "Carga adaptada a 50 Ω" if q>.98 else "La reactancia se compensa en serie",CYAN)
        self.surface.flush()
        return self.surface

R_GRID={r:resistance(r) for r in (.1,.2,.33,.5,.75,1,1.5,2,3,5,10)}
X_GRID={x*s:reactance(x*s) for x in R_GRID for s in (1,-1)}
def timeline():
    lines=(BASE/"fuentes/guion.txt").read_text().strip().splitlines()
    words=json.loads((BASE/"WORD_BOUNDARIES.json").read_text())
    assert [w["text"] for w in words]==" ".join(lines).split()
    beats=[];start=0
    for idx,line in enumerate(lines):
        stop=start+len(line.split());group=words[start:stop]
        beats.append(dict(shot_id=f"SH{idx+1:02}",text=line,word_start_idx=start,word_end_idx=stop-1,
                          start_sec=group[0]["start"] if idx else 0,
                          end_sec=words[stop]["start"] if stop<len(words) else SECONDS,
                          words=group))
        start=stop
    return beats

def paint(plate,beats,t):
    i=max(0,bisect.bisect_right([b["start_sec"] for b in beats],t)-1)
    b=beats[i]
    return plate.frame(i,t,b["start_sec"],b["end_sec"],b["words"])

def main():
    beats=timeline(); plate=Plate()
    if len(sys.argv)>1 and sys.argv[1]=="muestras":
        folder=Path(sys.argv[2]);folder.mkdir(exist_ok=True)
        for i,b in enumerate(beats):
            t=b["start_sec"]+.73*(b["end_sec"]-b["start_sec"])
            paint(plate,beats,t).write_to_png(str(folder/f"SH{i+1:02}.png"))
        return
    destination=Path(sys.argv[1])
    cmd=["ffmpeg","-nostdin","-y","-v","error","-f","rawvideo","-pix_fmt","bgr0","-s",f"{W}x{H}",
         "-r",str(FPS),"-i","-","-an","-c:v","libx264","-preset","veryfast","-crf","15","-threads","2",
         "-pix_fmt","yuv420p","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
         "-vf","scale=out_color_matrix=bt709","-movflags","+faststart",str(destination)]
    with sp.Popen(cmd,stdin=sp.PIPE) as proc:
        for n in range(FPS*SECONDS):
            frame=paint(plate,beats,n/FPS)
            proc.stdin.write(frame.get_data())
            if n%(FPS*8)==0:print(f"Render {n//FPS}/{SECONDS} s",flush=True)
        proc.stdin.close()
        if proc.wait():raise RuntimeError("Falló la codificación")
if __name__=="__main__": main()
