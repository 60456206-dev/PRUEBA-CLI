"""Maquetas para el salón de fiestas. El calendario, los comparadores y el archivo son piezas físicas."""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"tools"))
from miga import place_host
from visual_originality import save_json, validate_scene

PLUM, RED, CORAL = "#592545","#8f304a","#e86653"
TEAL, SEA, AQUA = "#135e68","#258b86","#6ce3c5"
INK, WOOD, GOLD, PAPER = "#242439","#864d3a","#f3aa53","#ffdda0"
SETTING = "Salón de fiestas de un centro comunitario, con arco de bombillas, pista circular de parquet y guardarropa con su archivo de visitas."
TREATMENT = "Seguimos las invitaciones desde la puerta hasta el reparto de mesas. Las fechas coinciden en un atril, las parejas crecen en un telar y el cajón de visitas da paso a la historia."
SCENES=[]


def shape(kind,p,s,c,mat="paint",**kw):
    return dict(shape=kind,pos=list(p),size=list(s),color=c,material=mat,**kw)


def box(p,s,c,mat="paint",**kw):
    return shape("box",p,s,c,mat,**kw)


def group(p,*children,**kw):
    return dict(pos=list(p),children=list(children),**kw)


def keys(field,*stops):
    return [dict(t=t,**{field:list(v)}) for t,v in stops]


def beam(a,b,width,color,mat="paint"):
    dx,dy,dz=[y-x for x,y in zip(a,b)]
    span=math.sqrt(dx*dx+dy*dy+dz*dz)
    tilt=-math.degrees(math.acos(dy/span))
    yaw=-math.degrees(math.atan2(dz,dx))
    return group([(x+y)/2 for x,y in zip(a,b)],shape("cylinder",[0,0,0],[width,span,width],color,mat,rot=[0,0,tilt]),rot=[0,yaw,0])


def disk(p,d,h,color,**kw):
    return shape("cylinder",p,[d,h,d],color,**kw)


def badge(p,d,color,**kw):
    return disk(p,d,.045,color,rot=[90,0,0],**kw)


def host(pos,scale=.65,yaw=10,gesture="point",reaction=None):
    clothes=[box([0,.85,.03],[.55,.54,.39],TEAL,"cloth"),
             box([0,.68,.235],[.55,.35,.03],SEA,"cloth"),box([0,.99,.234],[.31,.26,.03],SEA,"cloth"),
             box([.15,.80,.259],[.14,.10,.04],CORAL,"cloth"),box([0,.72,.255],[.55,.046,.028],GOLD)]
    for x in (-.13,.13):
        clothes.append(box([x,1.10,.19],[.045,.21,.04],GOLD,"cloth"))
    s=dict(nodes=[],host=dict(pos=pos,size=[scale]*3,rot=[0,yaw,0],outfit=clothes,gesture=gesture))
    if reaction is not None: s['reactionAt']=reaction
    place_host(s,"delantal")
    return s['nodes'][0]


def setting(name,parts):
    return dict(scenery=name,children=parts)


def shell(wall,floor,back=-1.7):
    return [box([0,1.5,back],[8,4.5,.18],wall),
            box([0,-.10,1.4],[8,.20,9],floor,"wood"),
            box([0,.22,back+.11],[8,.40,.09],WOOD,"wood"),
            box([0,.45,back+.18],[8,.05,.14],GOLD)]


def festoon(y,z):
    pts=[[-1.7,y,z],[-.88,y-.23,z],[0,y-.32,z],[.9,y-.22,z],[1.7,y,z]]
    out=[beam(a,b,.024,GOLD) for a,b in zip(pts,pts[1:])]
    for j,x in enumerate((-1.36,-.91,-.46,0,.46,.91,1.36)):
        yy=y-.34*(1-(abs(x)/1.72)**1.7)
        out.append(shape("cone",[x,yy-.088,z],[.18,.19,.045],(CORAL,AQUA,GOLD)[j%3],"cloth",rot=[0,0,180]))
    return out


def arch(x,y,z,r):
    pts=[[x+r*math.cos(math.pi*i/10),y+r*math.sin(math.pi*i/10),z] for i in range(11)]
    return [beam(a,b,.09,GOLD) for a,b in zip(pts,pts[1:])]+[
        box([x+s*r,y/2,z],[.09,y,.08],GOLD) for s in (-1,1)]+[
        shape("sphere",p,[.09,.09,.10],PAPER,"signal") for p in pts[::2]]


SEGMENTS={"0":"abcdef","1":"bc","2":"abdeg","3":"abcdg","4":"bcfg",
          "5":"acdfg","6":"acdefg","7":"abc","8":"abcdefg","9":"abcdfg"}
def number(text,p,scale=1,ink=INK):
    strokes={"a":(0,.16,.18,.03),"b":(.10,.08,.03,.14),"c":(.10,-.08,.03,.14),
             "d":(0,-.16,.18,.03),"e":(-.10,-.08,.03,.14),"f":(-.10,.08,.03,.14),"g":(0,0,.18,.03)}
    parts=[]
    for i,n in enumerate(str(text)):
        for k in SEGMENTS[n]:
            x,y,w,h=strokes[k];parts.append(box([(i-(len(str(text))-1)/2)*.27+x,y,0],[w,h,.026],ink))
    return group(p,*parts,size=[scale]*3)


def ticket(num,color,size=.75):
    return group([0,0,0],box([0,0,0],[.43,.53,.052],PAPER),
                 box([0,.20,.035],[.43,.12,.032],color),number(num,[0,-.037,.045],.78),size=[size]*3)


def scene(place,action,eye,at,nodes,move="locked",light=None,cue=None):
    s=dict(location=place,strategy=action,camera=dict(pos=eye,at=at,move=move,fov=36),
           sky=["#262346","#bc6654"],nodes=nodes,lighting=dict(zip(("key","fill","rim","exposure"),
                  light or ("#ffe2bc","#c2b5e0","#80dfd1",1.10))))
    if cue is not None:s["reactionAt"]=cue
    validate_scene(s)
    SCENES.append(s)


def design():
    SCENES.clear()
    # Dos invitaciones suben a la vez entre los asistentes de la pista.
    room=shell(PLUM,"#9b5a41",-2.1)+arch(0,.94,-1.82,1.35)+festoon(2.48,-1.35)
    ring=[disk([0,.058,0],2.35,.10,GOLD),disk([0,.12,0],2.22,.035,"#ac634b")]
    for i in range(23):
        a=2*math.pi*i/23
        x,z=.96*math.cos(a),.74*math.sin(a)
        coat=(SEA,CORAL,RED,"#677a9f",GOLD)[i%5]
        parts=[box([0,.15,0],[.125,.20,.12],coat,"cloth"),
               box([0,.31,0],[.12,.12,.11],("#b27a58","#e3ad80","#86583d")[i%3]),
               box([0,.373,-.012],[.124,.039,.12],("#37303a","#704b33","#554249")[i%3])]
        if i in (2,9):
            t=ticket("7",RED,.50);t.update(pos=[0,.24,.105],focus=True,visibleDuring=[.45,1],
                proof="Invitación con siete a la "+("derecha" if i==2 else "izquierda"),
                keys=keys("pos",(.12,[0,.24,.105]),(.55,[0,.49,.105]),(1,[0,.50,.105])))
            parts.append(t)
        ring.append(group([x,.15,z],*parts))
    cast=host([-.59,.16,.33],.55,21)
    scene("Entrada bajo el arco de bombillas de la pista","Dos invitados de la corona de veintitrés levantan invitaciones con el mismo siete junto a Karlo.",
          [.47,1.61,4.05],[0,.88,-.02],[setting("Arco, banderines y parquet",room),*ring,cast],"dolly")
    # El nudo y la acreditación de la persona que organiza el salón.
    person=host([0,.02,.15],.91,15,"hold")
    knot=group([0,.67,.41],box([-.052,0,0],[.13,.052,.04],GOLD,"cloth",rot=[0,0,-23]),
               box([.052,0,0],[.13,.052,.04],GOLD,"cloth",rot=[0,0,23]),
               keys=keys("size",(.25,[1.75,1,1]),(.65,[.82,1,1]),(1,[.88,1,1])),focus=True)
    rack=shell("#913f51","#9b6649")+[
        beam([-.93,.22,-.50],[-.93,1.62,-.5],.10,WOOD),beam([-.93,1.54,-.5],[.94,1.54,-.5],.065,GOLD),
        *[box([x,1.23,-.52],[.23,.48,.13],c,"cloth") for x,c in ((-.69,RED),(.41,TEAL),(.71,CORAL))]]
    scene("Perchero de los delantales al lado de la pista","Karlo recoge y anuda las dos cintas mostaza del delantal delante del perchero.",
          [1.01,1.35,3.15],[0,.85,.12],[setting("Perchero con prendas y barra de latón",rack),person,knot],"truck")
    # Extracción al azar. Dos invitaciones giran para revelar el mismo día de un mes.
    desk=setting("Atril del calendario junto a la taquilla",shell("#20545f","#92543d")+[
        box([0,.59,-.02],[2.04,.16,.76],WOOD,"wood"),box([0,.29,-.09],[.32,.52,.38],TEAL),
        box([0,.85,-.24],[1.67,.33,.12],PLUM),*festoon(1.87,-1.25)])
    cards=[]
    for side in (-1,1):
        obj=ticket("17",CORAL if side<0 else SEA,1.52)
        obj.update(pos=[side*.43,1.04,.13],rot=[0,(-1 if side<0 else 1)*105,0],focus=True,
                   keys=keys("rot",(.18 if side<0 else .40,[0,(-1 if side<0 else 1)*105,0]),
                             (.62 if side<0 else .82,[0,0,0]),(1,[0,0,0])))
        cards.append(obj)
    scene("Atril de recepción con calendario de un mismo mes","Al girar sobre el atril, dos invitaciones de colores distintos revelan el mismo día diecisiete.",
          [.23,1.32,3.46],[0,1.0,0],[desk,*cards],"arc")
    # Marca central = 50 %. La llegada de la persona 23 lleva la aguja al otro lado.
    dial=group([.06,1.15,0],badge([0,0,-.06],1.51,GOLD),badge([0,0,0],1.39,TEAL),focus=True)
    for a in (-72,-48,-24,0,24,48,72):
        r=math.radians(a)
        dial["children"].append(box([.56*math.sin(r),.56*math.cos(r),.05],[.034,.12,.04],CORAL if a==0 else PAPER,rot=[0,0,-a]))
    dial["children"].append(number("50",[0,.32,.075],.63,PAPER))
    needle=group([.06,1.15,.10],box([0,.25,.02],[.045,.52,.035],GOLD),badge([0,0,.06],.12,CORAL),
                 rot=[0,0,22],keys=keys("rot",(.35,[0,0,17]),(.80,[0,0,-4]),(1,[0,0,-4])))
    arriving=group([-.73,.63,.05],box([0,0,0],[.23,.30,.16],CORAL),box([0,.23,0],[.16,.17,.16],PAPER),
                   keys=keys("pos",(.52,[-.52,.63,.05]),(.78,[-.43,.49,.05]),(1,[-.43,.49,.05])))
    balcony=shell("#3d3956","#755144")+[box([0,.28,-.14],[2.06,.15,.64],WOOD,"wood"),
            *[box([x,.76,-.57],[.07,1.4,.07],GOLD) for x in (-1.07,1.05)],*festoon(2.15,-1.45)]
    scene("Balcón con esfera de probabilidad","La última ficha ocupa su puesto y la aguja de latón cruza la raya central del cincuenta.",
          [.03,1.37,3.82],[0,1.10,0],[setting("Baranda del entrepiso y marco del indicador",balcony),dial,needle,arriving],"dolly")
    # Reacción en el pastel: dos velas reaparecen detrás del abanico del organizador.
    cake=[disk([.35,.61,.03],.81,.11,GOLD),disk([.35,.78,.03],.67,.24,CORAL),disk([.35,.935,.03],.56,.08,PAPER)]
    for x in (.23,.47):
        cake.extend([box([x,1.08,.03],[.05,.24,.06],SEA),shape("sphere",[x,1.25,.03],[.067,.12,.065],GOLD,"signal",
                     keys=keys("size",(.48,[.068,.15,.065]),(1,[.062,.10,.062])))])
    lid=group([.35,1.02,.10],box([0,0,0],[.75,.59,.095],PLUM),box([0,0,.054],[.58,.038,.018],GOLD),
              keys=keys("pos",(.13,[.35,1.02,.10]),(.54,[.35,.41,.10]),(1,[.35,.41,.10])))
    sweet=shell("#653451","#8a533b")+[box([.10,.50,0],[1.82,.12,.67],WOOD,"wood"),
          *[box([x,.23,.05],[.095,.46,.25],WOOD,"wood") for x in (-.70,.90)],*festoon(1.97,-1.36)]
    scene("Mesa de las velas de cumpleaños","Baja la tapa de la peana, aparecen las dos velas y Karlo ladea la cabeza después de verlas.",
          [.25,1.48,3.62],[0,1.03,0],[setting("Banderines del rincón del pastel",sweet),*cake,lid,host([-.49,.56,-.05],.55,21,"react",.55)],"truck",cue=.55)
    # Un solo extremo de la cinta recorre sucesivamente las invitaciones de los demás.
    loom=shell("#254957","#744839")+[
        box([0,1.03,-.19],[1.82,1.35,.14],WOOD,"wood"),box([0,1.03,-.10],[1.67,1.18,.05],TEAL)]
    pts=[[-.62,.72,.07],[-.42,1.38,.07],[0,1.48,.07],[.46,1.34,.07],[.66,.89,.07],[.37,.61,.07]]
    ribbons=[badge(pts[0],.125,CORAL,focus=True,proof="Clavija de partida")]
    for j,dest in enumerate(pts[1:]):
        end=(j+1)/6
        vector=[dest[i]-pts[0][i] for i in range(3)]
        ribbon=group(pts[0],beam([0,0,0],vector,.035,(GOLD,CORAL,AQUA)[j%3]),size=[.003]*3,
                     keys=keys("size",(max(.005,end-.14),[.003]*3),(end,[1]*3)))
        ribbons.extend([ribbon,badge(dest,.105,PAPER,focus=True)])
    shuttle=badge(pts[0],.18,CORAL,keys=keys("pos",*((.14+j*.162,[p[0],p[1],.125]) for j,p in enumerate(pts[1:]))))
    scene("Telar de cintas en el puesto de asignación de parejas","Desde una clavija parten cinco cintas que unen una tarjeta, una por una, con las otras cinco. La lanzadera sigue el orden.",
          [-.60,1.41,3.58],[0,1.04,0],[setting("Marco de madera con clavijas de modistería",loom),*ribbons,shuttle],"arc")
    # Filas de 1 a 22 conexiones, que suman 253. El contador queda frente a la grada.
    risers=[]
    for j in range(1,23):
        width=.062*j
        risers.append(box([-.71+width/2,.49+j*.038,-.06],[width,.027,.16],
                          (SEA,AQUA) [(j//5)%2]))
    total=group([.33,1.60,-.045],box([0,0,-.055],[.96,.41,.095],INK),
                number("253",[0,0,.025],.90,GOLD),focus=True)
    tally=group([-.79,.53,.095],badge([0,0,0],.135,CORAL),
                keys=keys("pos",(.65,[-.79,1.33,.095]),(.82,[-.79,1.36,.095]),(1,[-.79,1.36,.095])))
    stand=shell("#51455d","#885440")+[box([0,1.10,-.22],[1.82,1.52,.12],PLUM),
            *[box([x,.26,-.13],[.12,.52,.13],GOLD) for x in (-.69,.69)]]
    scene("Grada de recuento y totalizador del atril","Se recorren las veintidós filas de longitud creciente y el totalizador muestra 253 parejas.",
          [.18,1.47,3.77],[0,1.14,0],[setting("Mueble numerador con respaldos de terciopelo",stand),*risers,total,tally],"dolly")
    # Se reutiliza el mecanismo del cajón corregido; el suelo ahora queda bajo los pies.
    drawer=json.loads(Path(__file__).with_name("cajon.json").read_text())
    library=shell("#643848","#744635",-1.18)
    for x in (-.82,.71):
        library.extend([box([x,.94,-.87],[.67,1.80,.14],"#442c30","wood"),
                        *[box([x,y,-.77],[.72,.054,.23],WOOD,"wood") for y in (.32,.85,1.36,1.81)]])
        for level,y in enumerate((.59,1.12,1.60)):
            for j,c in enumerate((TEAL,CORAL,"#8e7139","#45435c",RED)):
                library.append(box([x-.24+j*.114,y,-.69],[.076,.32+.045*(j%2),.085],c,"cloth"))
    plaque=group([.035,.30,.31],box([0,0,-.023],[.46,.12,.025],GOLD),number("1927",[0,0,0],.27,INK))
    archive=host([-.65,.015,.13],.56,26,"hold")
    scene("Alcoba del guardarropa con estantes de registros","Un cajón abre, el registro se levanta y una hoja con trazos de tinta asoma del sobre. La cartela del mueble sitúa la recreación en 1927.",
          [.43,1.59,2.85],[-.035,.76,.21],[setting("Dos estanterías con lomos de tela",library),*drawer,plaque,archive],"dolly",
          ("#ffddb3","#cbabad","#ebad75",1.15))
    # Analogía visual de colisión: formas distintas comparten la misma casilla de clasificación.
    booth=shell("#28565a","#82553d")+[box([0,.99,-.24],[1.96,1.44,.13],TEAL),
        *[box([x,.53,.02],[.068,.36,.39],GOLD) for x in (-.83,-.30,.31,.83)],
        box([0,.35,.02],[1.74,.07,.39],WOOD,"wood"),
        *[box([x,1.54,-.10],[.45,.15,.10],INK) for x in (-.54,.54)]]
    dates=[]
    for j,(x,c) in enumerate(((-.54,CORAL),(.54,AQUA))):
        inside=-.075 if j==0 else .085
        seal=badge([0,0,.038],.083,PAPER) if j==0 else box([0,0,.038],[.094,.094,.024],INK,rot=[0,0,45])
        token=group([x,1.64,.075],box([0,0,0],[.20,.19,.045],c),seal,
                    keys=keys("pos",(.07+j*.23,[x,1.64,.075]),(.25+j*.23,[x,1.11,.075]),
                             (.51+j*.23,[inside,.82,.09]),(.69+j*.23,[inside,.52,.12])),
                    focus=True)
        dates.append(token)
        booth.append(beam([x,1.15,-.04],[inside,.82,-.04],.08,COPPER if j==0 else AQUA))
    latch=group([0,.72,.0],box([0,0,.15],[.47,.038,.04],GOLD),keys=keys("rot",(.86,[0,0,0]),(1,[0,0,-37])))
    scene("Cabina de admisión con clasificador de fichas","Dos credenciales de distinto color y sello recorren canales distintos hasta el mismo cajetín de admisión.",
          [.14,1.47,3.53],[0,1.04,0],[setting("Ventanilla con bandeja de tres cajetines",booth),*dates,latch],"truck")
    # Aplicación a una clase: se abre un plano de mesas y el puntero recorre dos puestos.
    exitwall=shell("#773b52","#8c5940")+arch(.9,1.1,-1.45,.65)
    panel=group([0,1.04,0],box([0,0,-.045],[1.39,.95,.095],WOOD,"wood"),box([0,0,.022],[1.28,.83,.036],TEAL),
        keys=keys("rot",(.23,[0,-34,0]),(.61,[0,0,0]),(1,[0,0,0])),rot=[0,-54,0],focus=True)
    for j in range(6):
        x=(j%3-1)*.37;y=(j//3-.5)*.33
        panel['children'].extend([box([x,y,.08],[.23,.12,.06],PAPER),badge([x,y+.078,.106],.071,CORAL if j in (1,3) else GOLD)])
    wand=group([.55,.69,.18],beam([0,0,0],[.67,-.37,.09],.034,GOLD),
               keys=keys("pos",(.42,[.39,.74,.18]),(.62,[0,.953,.16]),(.73,[0,.953,.16]),
                         (.93,[-.37,1.283,.16]),(1,[-.37,1.283,.16])))
    scene("Tablón de mesas junto a la puerta de salida","Al abrir el plano de clase, un puntero une dos tarjetas de mesas distintas con la misma marca coral.",
          [.52,1.31,3.22],[0,1.05,0],[setting("Umbral bajo un arco y mueble de distribución",exitwall),panel,wand],"arc")
    return SCENES


COPPER="#cf8d55"
if __name__=="__main__":
    save_json(Path(__file__).resolve().parents[1]/"DIRECCION_VISUAL.json",design())
