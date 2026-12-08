"""Escenas originales de la carta de Smith para la composición SerieMiga."""
import math
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "tools"))
from miga import place_host, contextual_outfit
from visual_originality import validate_scene, save_json
from emisora import LOCATIONS, SKIES, location

ink, navy, sea, cream = "#173345", "#305969", "#20b8aa", "#f6e2b8"
amber, red, copper, ivory = "#ecaa44", "#da5c46", "#bb7851", "#f5eee0"
scenes = []

def part(shape, pos, size, color, material="paint", **pose):
    return dict(shape=shape, pos=pos, size=size, color=color, material=material, **pose)

def box(pos, size, color, **pose):
    return part("box", pos, size, color, **pose)

def cylinder(pos, size, color, **pose):
    return part("cylinder", pos, size, color, **pose)

def dot(pos, size, color, **pose):
    return part("sphere", pos, [size]*3, color, **pose)

def group(pos, *objects, **pose):
    return dict(pos=pos, children=list(objects), **pose)

def travel(*stops):
    return [dict(t=t, pos=p) for t,p in stops]

def spin(*stops):
    return [dict(t=t, rot=[0,0,deg]) for t,deg in stops]

def bar(p, q, width, color, z=.12, **pose):
    x,y = p
    dx,dy = q[0]-x,q[1]-y
    return box([x+dx/2,y+dy/2,z],[width,math.hypot(dx,dy)+width*.2,width],color,
               rot=[0,0,-math.degrees(math.atan2(dx,dy))],**pose)

def disk(x,y,z,r,color,depth=.08,**pose):
    return cylinder([x,y,z],[2*r,depth,2*r],color,rot=[90,0,0],**pose)

def curve(points, color, width, z=.14):
    return [bar(a,b,width,color,z) for a,b in zip(points,points[1:]) if abs(complex(*a)-complex(*b))>.00001]

def arc(r,a,b,n=20):
    return [(r*math.cos(a+(b-a)*i/n),r*math.sin(a+(b-a)*i/n)) for i in range(n+1)]

def chart(r):
    # La retícula se obtiene en coordenadas de reflexión para una referencia real positiva.
    def project(z):
        g=(z-1)/(z+1)
        return (r*g.real,r*g.imag)
    grid=[disk(0,0,-.04,r*1.06,navy),disk(0,0,.015,r,ivory,.04),bar((-r,0),(r,0),.018,navy,.067)]
    for resistance in (.5,1,2):
        # El ángulo del círculo proporciona un muestreo uniforme hasta el circuito abierto.
        center = r*resistance/(resistance+1)
        radius = r/(resistance+1)
        grid += curve([(center+x,y) for x,y in arc(radius,0,2*math.pi,22)], "#8babb0",.014,.06)
    for x in (-1,1):
        rr=(0,.12,.26,.45,.7,1,1.5,2.2,3.3,5,8,15,45)
        grid += curve([project(complex(v,x)) for v in rr]+[(r,0)],"#649396",.016,.064)
    return grid

def miga(x,y,z,scale,turn,gesture):
    shirt=contextual_outfit("camisa de cuadros")
    shirt[0]["color"] = "#408f94"
    for xx in (-.19,0,.19):
        shirt.append(box([xx,.86,.224],[.038,.51,.012],navy))
    for yy in (.71,.87,1.03):
        shirt.append(box([0,yy,.229],[.52,.029,.011],cream))
    actor=dict(nodes=[],host=dict(pos=[x,y,z],size=[scale]*3,rot=[0,turn,0],outfit=shirt,gesture=gesture))
    place_host(actor)
    return actor["nodes"][0]

def resistor(x,y,z,scale=1,**pose):
    bits=[cylinder([0,0,0],[.2,.62,.2],cream,rot=[0,0,90]),
          cylinder([0,0,0],[.039,1.04,.039],copper,rot=[0,0,90])]
    for off,color in zip((-.20,-.11,.01,.19),("#834322",ink,"#89451f",amber)):
        bits.append(cylinder([off,0,0],[.208,.038,.208],color,rot=[0,0,90]))
    return group([x,y,z],*bits,size=[scale]*3,**pose)

def digit(value,x,y,scale,color,z=.13):
    segments=[((-.20,.38),(.20,.38)),((.22,.35),(.22,.02)),((.22,-.02),(.22,-.35)),
              ((-.20,-.38),(.20,-.38)),((-.22,-.02),(-.22,-.35)),((-.22,.35),(-.22,.02)),((-.20,0),(.20,0))]
    data={"0":"abcdef","1":"bc","2":"abdeg","5":"acdfg","8":"abcdefg","9":"abcdfg"}
    return group([x,y,z],*[bar(*segments[ord(k)-97],.055,color,0) for k in data[value]],size=[scale]*3)

def number(value,x,y,scale,color,z=.13):
    return group([x,y,z],*[digit(v,(i-(len(value)-1)/2)*.57,0,1,color,0) for i,v in enumerate(value)],size=[scale]*3)

def shot(action,eye,at,move,*objects):
    index = len(scenes)
    place, blocking = LOCATIONS[index]
    scene = dict(strategy=blocking + " " + action, location=place, sky=SKIES[index],
                 camera=dict(pos=eye, at=at, fov=38, move=move), nodes=[*location(index), *objects])
    if index == 0:
        scene["camera"].update(pos=[-1.26,2.13,8.7], at=[.18,1.27,-.5], move="locked",
            keys=[dict(t=.64,pos=eye,at=at)])
    elif index == 3:
        scene["camera"].update(pos=[2.08,1.39,9.8],at=[.21,.59,-.12],move="locked",
            keys=[dict(t=.24,pos=[1.95,1.4,9.25],at=[.19,.62,-.1]),dict(t=.89,pos=[.20,1.22,5.30],at=at)])
    elif index == 9:
        scene["camera"].update(pos=[-.75,1.39,7.8], at=[0,.87,-.12],
            keys=[dict(t=.75,pos=[.30,1.48,5.50],at=at)])
    elif index == 10:
        scene["camera"].update(keys=[dict(t=.95,pos=[1.5,2.02,8.18],at=[-.02,1.08,-.44])])
    validate_scene(scene)
    scenes.append(scene)

# 1. Enchufe coaxial frente a la presentadora.
plug=group([.42,.68,.37],cylinder([0,0,0],[.23,.32,.23],cream,rot=[0,0,90]),
           cylinder([.20,0,0],[.13,.14,.13],amber,rot=[0,0,90]),
           box([-.20,0,0],[.22,.11,.11],ink),focus=True,
           keys=travel((.43,[.68,.68,.37]),(1,[.70,.68,.37])))
shot("Miga introduce una clavija coaxial con collar marfil en el puerto de una caja de prueba; se enciende el piloto de retorno.",
     [-.8,1.57,5.25],[.02,1.00,-.15],"truck",miga(-.68,.02,0,.93,20,"point"),plug,
     box([1.08,.51,.12],[.55,.92,.57],navy),disk(1.02,.89,.43,.075,red,keys=[dict(t=.58,size=[.28,.08,.28])]),
     box([.88,.68,.28],[.16,.25,.25],copper))

# 2. Sección de cable desplegable, con su impedancia de referencia en la placa.
layers=[]
for i,(radius,length,zcolor) in enumerate([(.32,1.15,ink),(.265,.92,copper),(.195,.77,ivory),(.063,.56,amber)]):
    x=-.43+i*.18
    layers.append(cylinder([x,.68,0],[2*radius,length,2*radius],zcolor,rot=[0,0,90],
                         keys=travel((.73,[x+i*.18,.68,0])),focus=True))
shot("Una sección coaxial se abre telescópicamente sobre dos cunas para descubrir conductor, aislante y blindaje junto a la referencia 50.",
     [2.3,1.47,4.05],[0,.57,0],"arc",*layers,
     box([-.50,.22,0],[.4,.36,.50],navy),box([.70,.22,0],[.3,.36,.50],navy),
     box([-.15,.10,.55],[.76,.38,.08],navy),number("50",-.15,.11,.38,ivory,.61))

# 3. Dos pulsos de sentido contrario y una terminación visible.
shot("Una cresta turquesa alcanza la terminación resistiva y una cresta ámbar pequeña vuelve por la pista inferior.",
     [.4,1.65,4.05],[0,.44,0],"locked",
     bar((-1.20,.75),(1.02,.75),.055,cream,.03),bar((-1.2,.37),(1.02,.37),.048,copper,.03),
     resistor(1.08,.56,.04,.83,rot=[0,0,90]),
     dot([-1.16,.76,.12],.20,sea,focus=True,visibleDuring=[0,.49],
         keys=[dict(t=.49,pos=[1.07,.76,.12],size=[.20]*3),
               dict(t=.56,size=[.001]*3)]),
     part("sphere",[1.07,.36,.12],[.001]*3,amber,focus=True,visibleDuring=[.55,1],
          keys=[dict(t=.49,size=[.001]*3),
                dict(t=.55,pos=[1.07,.36,.12],size=[.14]*3),
                dict(t=.96,pos=[-1.12,.36,.12])]),
     number("100",.99,.99,.31,ivory,.09))

# 4. El mapa real aparece en la pantalla de un analizador.
radius=.79
instrument=group([0,.75,0],box([0,0,-.14],[2.12,1.88,.40],navy),
                 box([0,0,.075],[1.87,1.75,.09],ink),
                 group([0,0,.11],*chart(radius),dot([0,0,.12],.072,sea),
                       dot([radius/3,0,.12],.105,red,keys=[dict(t=.7,size=[.15]*3)])),
                 *[disk(x,-.80,.17,.045,amber) for x in (-.72,-.58,-.44)],focus=True,
                 rot=[0,-14,0],keys=[dict(t=.78,rot=[0,0,0])])
shot("El frontal de un analizador gira en su soporte y revela el punto de la carga a la derecha del centro marcado en turquesa.",
     [0,1.04,4.6],[0,.79,0],"dolly",instrument)
# 5. Regla de cocientes vertical con numerador, divisor y una ficha deslizante.
shot("Una calculadora mecánica apila cien sobre cincuenta y descubre un dos en su ventanilla de salida.",
     [.24,1.0,4.8],[0,.79,0],"pedestal",
     box([-.56,.84,0],[1.05,1.38,.18],cream),number("100",-.56,1.14,.55,ink,.13),
     bar((-.99,.83),(-.15,.83),.041,ink),number("50",-.56,.52,.58,ink),
     *[bar((.035,y),(.28,y),.044,amber) for y in (.76,.91)],
     box([.78,.84,0],[.78,1.01,.15],navy),number("2",.78,.84,.92,ivory,.14),
     box([.78,.84,.20],[.67,.88,.06],sea,focus=True,keys=travel((.33,[.78,.84,.20]),(.70,[.78,1.76,.20]))))

# 6. Tres intervalos iguales para leer la fracción de amplitud.
shot("Un calibrador de tres intervalos extiende una mordaza desde el origen hasta la primera división del radio ampliado.",
     [.08,1.38,4.4],[0,.69,0],"locked",
     box([0,.82,0],[2.6,.38,.19],cream),*[box([x,.84,.117],[.035,.30,.03],ink) for x in (-1.17,-.39,.39,1.17)],
     box([-1.17,.59,.18],[.085,.43,.09],navy),
     group([-1.16,.59,.18],box([0,0,0],[.085,.43,.09],red),box([-.25,-.17,0],[.54,.07,.09],red),
           focus=True,keys=travel((.70,[-.39,.59,.18]))),
     dot([-.39,1.11,.14],.14,red),dot([-1.17,1.11,.14],.13,sea))
# 7. Nueve unidades, una toma el camino de vuelta.
tiles=[]
for i in range(9):
    x,y=(i%3-1)*.31, 1.17-(i//3)*.30
    final=([-.86,.74,.24] if i==0 else [.22+((i-1)%4)*.235,.88-((i-1)//4)*.28,.24])
    tiles.append(box([x,y,.24],[.19,.19,.17],amber if i==0 else sea,
                     keys=travel((.26,[x,y,.24]),(.82,final))))
shot("Una bandeja de nueve fichas separa la unidad reflejada en el receptáculo izquierdo y entrega ocho al colector derecho.",
     [0,1.25,4.5],[0,.81,0],"dolly",
     box([0,.82,-.08],[2.55,1.40,.16],navy,focus=True),
     box([-.85,.52,.10],[.47,.07,.19],amber),box([.55,.50,.10],[1.05,.07,.19],cream),*tiles)
# 8. Tambor de fase con brazo de longitud fija. Giro horario sobre el círculo de reflexión constante.
r=.93
arm=group([0,1.38,.12],bar((0,0),(r/3,0),.045,navy,.035),
          dot([r/3,0,.095],.145,red),keys=spin((.12,0),(.88,-165)),focus=True)
shot("Un brazo de radio fijo gira en sentido horario sobre el tambor de fase mientras sale cable de la bobina inferior.",
     [.18,1.46,5.7],[0,1.13,0],"locked",
     group([0,1.38,0],disk(0,0,-.07,r,cream,focus=True),*curve(arc(r/3,0,2*math.pi,30),"#729b9d",.021,.031),
           *[bar((.85*r*math.cos(a),.85*r*math.sin(a)),(.96*r*math.cos(a),.96*r*math.sin(a)),.022,navy,.01) for a in [i*math.pi/6 for i in range(12)]]),
     arm,disk(0,1.38,.23,.055,sea),
     group([-.34,.24,.20],cylinder([0,0,0],[.30,.73,.30],copper,rot=[0,0,90]),
           *[cylinder([x,0,0],[.44,.058,.44],navy,rot=[0,0,90]) for x in (-.39,.39)],
           *[cylinder([x,0,0],[.32,.023,.32],amber,rot=[0,0,90]) for x in (-.26,-.13,0,.13,.26)],
           focus=True),
     box([.14,.31,.32],[.18,.053,.055],ink,keys=[dict(t=.12,pos=[.14,.31,.32]),dict(t=.88,pos=[.53,.31,.32],size=[.96,.053,.055])]))
# 9. Dos resistencias entre los mismos dos raíles.
shot("Una segunda resistencia desciende y une los mismos dos carriles de cobre que la primera, formando las ramas paralelas.",
     [1.15,1.45,4.25],[0,.76,0],"arc",
     box([0,.72,-.13],[1.7,1.33,.10],navy),
     *[box([x,.73,.03],[.095,1.13,.08],copper) for x in (-.62,.62)],
     resistor(0,.45,.11,1.19),resistor(0,1.60,.45,1.19,focus=True,keys=travel((.65,[0,1.01,.11]))),
     *[disk(x,y,.09,.069,amber) for x in (-.62,.62) for y in (.45,1.01)])
# 10. Medición final en pantalla circular de banco y dos ramas bajo carga.
shot("El punto de medida se asienta en la diana central del medidor y las dos cargas de la base quedan alimentadas.",
     [.16,1.60,4.7],[0,.91,0],"pedestal",
     group([0,1.11,0],disk(0,0,-.10,.87,ink),*chart(.72),
           dot([.24,0,.15],.13,red,keys=travel((.58,[0,0,.15])),focus=True)),
     box([0,.08,-.07],[1.91,.53,.36],navy),
     *[resistor(x,.09,.16,.69) for x in (-.47,.47)],
     *[disk(x,-.08,.17,.041,sea,keys=[dict(t=.64,size=[.16,.08,.16])]) for x in (-.47,.47)])
# 11. Dos mecanismos vistos simultáneamente. La rotación conserva el radio; el carro radial se acerca.
left=group([-.43,.63,.24],bar((0,0),(.31,0),.045,amber,.02),dot([.31,0,.05],.12,amber),
           keys=spin((.76,150)),focus=True)
right=dot([.99,.63,.29],.135,red,keys=travel((.82,[.69,.63,.29])),focus=True)
shot("Miga compara un indicador que pivota sobre un eje con otro que se desliza hacia su centro por una guía recta.",
     [.88,1.43,5.25],[-.12,.98,-.08],"arc",miga(-1.11,.02,-.23,.78,24,"point"),
     *[disk(x,.63,.04,.43,cream) for x in (-.43,.69)],left,
     bar((.69,.63),(1.05,.63),.043,navy,.20),right,
     *[disk(x,.63,.20,.045,sea) for x in (-.43,.69)])

if __name__ == "__main__":
    save_json(here.parent / "DIRECCION_VISUAL.json",scenes)
