"""Emite en la salida estándar el desglose 3D del episodio del cohete V3."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tools"))
import copy,json,math
from miga import place_host,contextual_outfit
from visual_originality import validate_scene
cream,navy,slate,red,mint,gold,silver,blue,walnut='#efe5cd','#183648','#345968','#dd654c','#6cc8b8','#e3a246','#9eb0b6','#5486a0','#aa7958'
interior=['#557c83','#e4cba7']; space=['#101e34','#41536e']; workshop=['#628e97','#dcb98f']
def obj(shape,p,s,c,material='paint',rot=None,**kw):
    n=dict(shape=shape,pos=list(p),size=list(s),color=c,material=material,**kw)
    if rot:n['rot']=list(rot)
    return n
def box(p,s,c,material='paint',**kw):return obj('box',p,s,c,material,**kw)
def orb(p,d,c,material='paint',**kw):return obj('sphere',p,(d,d,d),c,material,**kw)
def tube(p,s,c,material='paint',**kw):return obj('cylinder',p,s,c,material,**kw)
def cone(p,s,c,material='paint',**kw):return obj('cone',p,s,c,material,**kw)
def ring(p,d,thick,c,material='paint',rot=(90,0,0),**kw):return obj('torus',p,(d,thick,d),c,material,rot=rot,**kw)
def group(p,parts,**kw):return dict(pos=list(p),children=parts,**kw)
def moves(*rows):return [dict(t=t,pos=list(p)) for t,p in rows]
def turns(*rows):return [dict(t=t,rot=list(p)) for t,p in rows]
def cam(pos,at,fov,move='locked'): return dict(pos=list(pos),at=list(at),fov=fov,move=move)
def miga(p,size,angle=0,gesture='rest',**kw):
    d=dict(nodes=[],host=dict(pos=p,size=[size]*3,rot=[0,angle,0],gesture=gesture,outfit=contextual_outfit('overol espacial')))
    place_host(d)
    n=d['nodes'][0];n.update(kw)
    return n
def screws(xs,y,z):
    return [tube([x,y,z],[.055,.025,.055],silver,rot=[90,0,0]) for x in xs]
def stage(p=(0,-.12,0),wide=2.8,deep=1.05):
    return group(p,[box([0,0,0],[wide,.18,deep],slate),
        box([0,.102,0],[wide-.045,.034,deep-.04],walnut,'wood'),
        box([0,-.014,deep/2],[wide-.1,.027,.014],gold),
        *[box([x,-.27,0],[.14,.41,deep*.74],navy) for x in (-wide*.39,wide*.39)]])
def stars(n=18):
    return [orb([math.sin(i*12.47)*2.65,math.cos(i*17.91)*2.6+.35,-1.9-(i%4)*.21],
                .013+(i%5)*.009,'#c6d5dc','signal') for i in range(n)]
def ship(p=(0,0,0),size=.8,angle=-90,**kw):
    # Maqueta de museo: carcasa cerámica, anillo de unión, escotilla con lente y dos apoyos laterales.
    pieces=[tube([0,.08,0],[.63,.80,.63],cream,'ceramic'),
            cone([0,.635,0],[.63,.31,.63],'#ae684b'),tube([0,.471,0],[.642,.046,.642],gold),
            tube([0,-.34,0],[.56,.115,.56],slate),cone([0,-.48,0],[.38,.24,.38],navy,rot=[180,0,0]),
            tube([0,.14,.289],[.24,.056,.24],navy,rot=[90,0,0]),
            tube([0,.14,.322],[.176,.018,.176],'#54829b','ceramic',rot=[90,0,0]),
            box([0,-.125,.309],[.15,.036,.022],red)]
    for side in (-1,1):pieces += [box([side*.31,-.18,0],[.095,.29,.19],blue),
                     box([side*.345,-.29,0],[.115,.075,.20],gold)]
    return group(p,pieces,size=[size]*3,rot=[0,0,angle],**kw)
def cart(p=(0,0,0),size=1,actor=False,rotate_wheels=False,**kw):
    pieces=[box([0,.18,0],[.90,.13,.47],walnut,'wood'),
            box([-.37,.277,0],[.085,.17,.47],cream),box([0,.12,0],[.72,.06,.43],navy)]
    for x in (-.29,.29):
        for z in (-.237,.237):
            wheel=[tube([0,0,0],[.255,.087,.255],navy,'rubber',rot=[90,0,0]),
                   tube([0,0,.048 if z>0 else -.048],[.166,.018,.166],gold,rot=[90,0,0])]
            for a in [0,60,120]:wheel.append(box([0,0,.062],[.018,.143,.014],slate,rot=[0,0,a]))
            pieces.append(group([x,.045,z],wheel,keys=turns((.15,[0,0,0]),(1,[0,0,188])) if rotate_wheels else []))
    if actor:pieces.append(miga([-.11,.249,0],.57,35,'hold',focus=False))
    return group(p,pieces,size=[size]*3,**kw)
def arrow(p,side,c):
    return group(p,[tube([0,side*.22,0],[.071,.44,.071],c,'signal'),
                   cone([0,side*.55,0],[.245,.24,.245],c,'signal',rot=[0,0,0] if side>0 else [180,0,0])])
def gas(p,**kw):
    return group(p,[orb([x,y,z],d,mint if j%2 else '#99cbdc','ceramic') for j,(x,y,z,d) in enumerate([
        (-.115,.05,0,.17),(.081,.01,.017,.182),(0,.116,0,.166),(-.02,-.08,0,.164),(.17,-.085,-.04,.118)])],**kw)
def halo(p,r,color):
    return ring(p,r,.16,color)
scenes=[]
def shot(strategy,camera,sky,nodes):
    s=dict(strategy=strategy,camera=camera,sky=sky,nodes=nodes)
    validate_scene(s);scenes.append(s)
# 1. Gancho sin texto superpuesto a la cara. Miga abre la caja de exposición.
shot('Miga retira la tapa articulada de una caja de museo y revela una pequeña nave al lado de su rostro.',
 cam([.46,1.22,3.3],[-.05,.85,0],39,'dolly'),interior,[
 stage(wide=2.2),miga([-.37,.004,0],.79,11,'point'),
 group([.46,.31,.03],[box([0,0,0],[.88,.19,.52],slate),ship([0,.39,0],.47,0)],focus=True),
 group([.47,.39,-.22],[box([0,.24,0],[.88,.47,.085],walnut,'wood'),
       box([0,.24,.05],[.69,.32,.02],gold)],rot=[-30,0,0],keys=turns((1,[-101,0,0])))])
# 2. Mano al cierre sobre una mesa de piezas desarmadas, con arandelas y vástago.
actor=miga([-.28,0,0],.89,8,'hold')
arm=next(n for n in actor['children'] if n.get('pos')==[.324,1.045,0])
arm.update(rot=[-62,-21,-28],keys=turns((.44,[-83,-28,-53]),(1,[-25,-3,0])))
pull=box([.02,.70,.24],[.075,.125,.022],gold,'metal',keys=moves((.42,[.02,1.0,.24]),(1,[.02,1.0,.24])))
actor['children'].append(pull)
shot('En el banco de montaje, Miga lleva una mano al tirador de latón y lo sube; en el soporte de fieltro esperan la carcasa y el anillo aún separados.',
 cam([.82,1.28,3.1],[0,.8,0],38,'truck'),workshop,[stage(wide=2.35),actor,
 group([.51,.06,.18],[box([0,.03,0],[.66,.07,.59],navy,'rubber'),tube([.04,.225,0],[.36,.30,.36],cream,'ceramic'),ring([-.19,.1,.12],.26,.11,gold,rot=[0,0,0])],focus=True)])
# 3. Construir el vacío como espacio visible entre la maqueta y las dos mitades de una vitrina.
shot('Las dos valvas transparentes de una vitrina se apartan. La nave queda suspendida, con luz y espacio visibles entre la proa y las paredes.',
 cam([.42,1.0,3.8],[0,.70,0],43,'arc'),space,stars()+[
 ship([0,.71,0],.84,-68,focus=True),
 *[group([side*.61,.74,0],[box([0,0,0],[.045,1.6,.78],'#c8e4ee','glass'),
    box([0,.82,0],[.09,.055,.84],silver),box([0,-.82,0],[.09,.055,.84],slate)],
    keys=moves((.75,[side*1.08,.74,-.15]),(1,[side*1.08,.74,-.15]))) for side in (-1,1)]])
# 4. Corte de cámara de carga con rebote y tope; el contenido nunca cruza la pared.
cargo=[box([0,-.22,0],[1.39,.12,.51],slate),box([-.67,.04,0],[.10,.52,.55],cream),box([.67,.04,0],[.10,.52,.55],cream),
       box([0,.3,-.19],[1.38,.08,.10],gold)]
for i,x in enumerate([-.38,0,.36]):
    cargo.append(orb([x,.26+.085*i,.055],.24,red if i==0 else gold,'ceramic',
        keys=moves((.38,[x,-.037,.055]),(.63,[x,.035+.016*i,.055]),(1,[x,-.037,.055]))))
shot('En el compartimento seccionado, tres bolas caen en su cuna y rebotan entre dos topes cerrados. Se ve qué masa permanece dentro.',
 cam([.82,1.17,3.31],[0,.60,0],40,'pedestal'),interior,[group([0,.65,0],cargo,focus=True),stage(wide=2.1)])
# 5. Comparador de posición; el retículo y la punta permanecen alineados aunque el obturador se abra.
shot('Un obturador descubre el morro de la nave justo en la cruz de un comparador óptico. La cruz y el morro permanecen alineados después de la apertura.',
 cam([0,.75,3.75],[0,.70,0],38),['#283d50','#868977'],[
 ship([-.29,.69,0],.74,-90,focus=True),group([.289,.69,.30],[
 box([0,.25,0],[.025,.26,.02],gold),box([0,-.25,0],[.025,.26,.02],gold),
 box([-.21,0,0],[.15,.026,.02],gold),box([.21,0,0],[.15,.026,.02],gold)],focus=True),
 *[group([side*.34,.69,.41],[box([0,0,0],[.55,1.12,.075],slate),box([-side*.24,0,.045],[.04,.98,.02],mint)],
    keys=moves((.38,[side*1.16,.69,.41]),(1,[side*1.16,.69,.41]))) for side in (-1,1)]])
# 6. Una esfera abandona la cápsula y esta reacciona. El tiempo de expulsión sigue a «expulse».
pod=ship([.10,.65,0],.76,-90,focus=True,keys=moves((.45,[.10,.65,0]),(1,[.52,.65,0])))
pellet=orb([-.30,.65,.03],.22,gold,'ceramic',focus=True,keys=moves((.45,[-.30,.65,.03]),(1,[-.99,.65,.03])))
shot('Una ventanilla de servicio permite seguir una única esfera amarilla. La pestaña libera esa masa y la cápsula se aleja en sentido contrario frente a dos postes inmóviles.',
 cam([.18,1.09,4.1],[-.08,.67,0],43,'locked'),space,stars(12)+[pod,pellet,
 box([-.28,.70,.15],[.06,.28,.04],red,keys=moves((.33,[-.28,.70,.15]),(.45,[-.28,.93,.15]),(1,[.14,.93,.15]))),
 *[box([x,.21,-.22],[.055,.34,.07],mint) for x in [-.74,.73]]])
# 7. La pelota baja de un soporte a las manos; sujeto y eje del carro siguen legibles.
shot('La pelota pesada baja de su soporte a los brazos de Miga, que ya está sobre la plataforma con ruedas. Los dos apoyos de la cuna quedan a la vista.',
 cam([1.62,1.36,3.55],[0,.62,0],42,'arc'),workshop,[stage(wide=2.55),cart([-.11,.10,.04],1.07,True,focus=True),
 orb([.27,1.54,.18],.37,red,'rubber',focus=True,keys=moves((.57,[.22,1.00,.24]),(1,[.22,1.00,.24]))),
 group([.69,.55,-.34],[box([0,0,0],[.085,1.12,.1],slate),box([-.18,.55,0],[.44,.065,.09],silver)])])
# 8. La pista y el punto cero no se mueven; la banda en los radios hace visible el giro.
platform=[stage(wide=2.99,deep=.80),box([0,.008,0],[.059,.017,.80],cream),box([0,-.10,.41],[.060,.18,.018],cream)]
for i in (-5,-4,-3,-2,-1,1,2,3,4,5): platform.append(box([.24*i,.009,.29],[.018,.016,.14],gold))
shot('En la pista graduada Miga y los radios de las ruedas retroceden desde la franja blanca mientras el balón avanza. La vista conserva los dos extremos del lanzamiento.',
 cam([.03,1.29,4.45],[0,.52,0],51),workshop,platform+[
 cart([0,.08,0],1,True,True,focus=True,keys=moves((.16,[0,.08,0]),(.38,[-.14,.08,0]),(1,[-.65,.08,0]))),
 orb([.22,.94,.20],.35,red,'rubber',focus=True,keys=moves((.16,[.22,.94,.20]),(.38,[.46,1.12,.2]),(.70,[.81,1.19,.20]),(1,[1.03,.99,.20])))])
# 9. Deformación de goma bajo la fuerza de contacto. El manguito va unido al asiento.
contact=group([-.50,.63,0],[box([-.19,0,0],[.44,.26,.33],slate,'cloth'),box([.09,0,.02],[.19,.26,.35],cream),
   box([.22,0,.024],[.16,.21,.32],'#bd8462'),box([.215,.101,.09],[.13,.09,.14],'#bf8662')],focus=True,
   keys=moves((.40,[-.31,.63,0]),(.73,[-.22,.63,0]),(1,[-.27,.61,0])))
shot('A través de la lupa del banco se ve cómo el guante aplana la goma durante el contacto y cómo el balón recupera su forma cuando la mano deja de tocarlo.',
 cam([.14,.81,3.20],[0,.62,0],34,'dolly'),['#355469','#b2a38f'],[
 contact,group([.12,.63,0],[orb([0,0,0],.52,red,'rubber')],focus=True,keys=[
 dict(t=.40,pos=[.12,.63,0],size=[.85,1.10,1.03]),dict(t=.66,pos=[.21,.64,0],size=[.90,1.07,1.02]),dict(t=1,pos=[.68,.75,0],size=[1,1,1])]),
 group([0,.64,-.29],[halo([0,0,0],1.92,gold),box([.63,-.60,0],[.16,.54,.11],slate,rot=[0,0,38])])])
# 10. La reacción sobre el lanzador. El respaldo cede y abre una pestaña de color.
seat=group([0,.30,0],[box([-.12,.09,0],[.78,.14,.47],walnut,'wood'),box([-.39,.41,0],[.12,.69,.51],slate),
    miga([-.12,.17,0],.57,59,'hold',focus=False)],focus=True,keys=moves((.22,[0,.30,0]),(1,[-.43,.30,0])))
shot('Vista tres cuartos del lanzador. Al salir la pelota se comprime el fuelle detrás del asiento y aparece su testigo coral, haciendo visible la reacción sobre Miga.',
 cam([.65,1.21,4.35],[-.02,.81,0],38,'truck'),interior,[seat,
 orb([.26,1.03,.20],.30,red,'rubber',keys=moves((.22,[.26,1.03,.20]),(1,[1.03,1.35,.20]))),
 group([-.97,.72,-.09],[box([0,0,0],[.105,.81,.56],navy),box([.05,.37,.24],[.08,.13,.036],red,'signal')]),
 *[tube([-.89+.084*i,.70,-.04],[.34,.05,.34],cream if i%2 else gold,rot=[0,0,90],
    keys=moves((.22,[-.89+.084*i,.70,-.04]),(1,[-.89+.035*i,.70,-.04]))) for i in range(6)]])
# 11. Un espejo lateral en el observatorio descubre el hueco tras la cola sin añadir soporte.
shot('Dos balizas de observación enmarcan el paso lateral de la nave. Tras la cola queda espacio abierto, señalado por partículas que se alejan de la baliza de salida.',
 cam([.04,.8,4.45],[0,.68,0],43,'pedestal'),space,stars(24)+[
 ship([-.56,.57,0],.60,-70,focus=True,keys=moves((1,[.39,.86,0]))),
 *[group([x,.30,-.6],[tube([0,0,0],[.09,.59,.09],slate),orb([0,.32,0],.13,mint,'signal')]) for x in [-.78,.78]],
 *[orb([-.72-i*.034,.49-i*.03,0],.10-i*.016,gold,keys=moves((1,[-1.09-i*.16,.29-i*.08,-.09]))) for i in range(3)]])
# 12. El frente luminoso avanza por una cámara seccionada y pone en movimiento el trazador.
nodes=[box([0,-.10,0],[1.74,.12,.46],navy),box([-.81,.25,0],[.09,.65,.42],cream),box([0,.60,-.16],[1.64,.09,.09],gold)]
for i in range(8):
    x=-.49+(i%4)*.22;y=.16+(i//4)*.19
    nodes.append(orb([x,y,.04],.137,gold if i%2 else red,'ceramic',
        keys=moves((.13+i*.035,[x,y,.04]),(.63,[x+.2,y+.045*(i%3-1),.04]),(1,[x+.64,y+.09*(i%3-1),.04]))))
nodes.append(box([-.64,.27,-.15],[.09,.42,.04],gold,'signal',keys=moves((.70,[.62,.27,-.15]),(1,[.67,.27,-.15]))))
shot('En el visor de energía un frente luminoso recorre una cámara abierta en sección. Al pasar, el trazador de partículas adquiere un movimiento colectivo hacia su salida.',
 cam([.71,1.19,3.6],[0,.40,0],39,'truck'),['#523c43','#ae8568'],[group([0,.16,0],nodes,focus=True)])
# 13. Estela de exposición: el observador mira transversalmente al flujo y ve las trayectorias, no un chorro estático.
nodes=[group([0,1.28,0],[tube([0,0,0],[.65,.27,.65],slate),tube([0,-.17,0],[.46,.12,.46],silver,'metal'),
 box([.22,.15,.16],[.11,.14,.11],gold)])]
for i in range(7):
    side=(i-3)/3
    nodes.append(group([side*.045,1.04,-.03*(i%2)],[orb([0,0,0],.103,mint if i%2 else cream,'signal'),
          box([0,.075,0],[.026,.14,.021],blue,'signal')],keys=moves((.18,[side*.065,.93-i%3*.045,0]),
          (1,[side*.47,.22-i%3*.14,.06*(i%2)]))))
shot('Como en una fotografía de exposición larga, siete trazadores dejan rayas detrás de las partículas. El abanico se ensancha al salir de la boca de escape.',
 cam([.48,.80,3.32],[0,.66,0],40,'dolly'),space,[group([0,0,0],nodes,focus=True)])
# 14. Flechas con fuerzas opuestas y de igual longitud, ancladas a los cuerpos respectivos.
craft=ship([0,1.03,0],.74,0)
craft['children'].append(group([.225,.20,.29],[arrow([0,0,0],1,'#ffb43c')],size=[1.35]*3))
craft.update(focus=True,keys=moves((.22,[0,1.03,0]),(1,[0,1.16,0])))
cloud=gas([.04,.52,0],focus=True,keys=moves((.22,[.04,.52,0]),(1,[.04,.65,0])))
for j,side in enumerate((-.11,.08,-.04)):
    cloud['children'].append(orb([side,-.08,-.06],.105,'#87bfcb',keys=moves(
        (.10+j*.13,[side,-.08,-.06]),(1,[side*1.45,-.33-j*.09,-.07]))))
cloud['children'].append(arrow([.125,0,.22],-1,'#37d9cb'))
shot('Dos vectores apareados permanecen anclados a dos cuerpos distintos. La punta ámbar rebasa la cápsula hacia arriba y la turquesa apunta hacia abajo desde el gas que aún toca la salida. Más abajo se alejan partículas ya expulsadas.',
 cam([0,.79,4.64],[0,.78,0],38),space,stars(12)+[craft,cloud])
# 15. Igual momento, distintas velocidades sobre dos guías sin contacto.
def sled(x,end,n,c):
    return group([x,.23,0],[box([0,0,0],[.38,.09,.38],slate),*[orb([(.18*i-(n-1)*.09),.15,0],.22,c,'ceramic') for i in range(n)]],
       focus=True,keys=moves((.20,[x,.23,0]),(1,[end,.23,0])))
shot('Una pareja de masas iguales viaja en un patín y una masa sola en el otro. Desde arriba se ve a la carga doble recorrer la mitad de distancia, con el centro entre ambas señalado por una plomada.',
 cam([.14,2.71,2.41],[0,.25,0],43),interior,[stage(wide=2.8,deep=.81),sled(-.16,-.55,2,gold),sled(.32,1.10,1,mint),
 *[box([x,.008,0],[.018,.022,.77],cream) for x in [-1,-.8,-.6,-.4,-.2,0,.2,.4,.6,.8,1]],
 group([0,.40,-.28],[tube([0,.31,0],[.017,.62,.017],cream),cone([0,0,0],[.12,.19,.12],red,rot=[180,0,0])])])
# 16. Seguimiento con paralaje de una miniatura sobre el limbo, dos hitos a distinta profundidad.
shot('El visor del observatorio acompaña a la nave al cruzar el limbo de un planeta. Un satélite del primer término cruza más deprisa que las estrellas del fondo.',
 cam([.43,1.13,3.75],[0,.67,0],43,'truck'),space,stars(22)+[
 orb([.08,-2.10,-1.22],3.87,blue,'rubber'),ship([-.48,.40,0],.67,-36,focus=True,keys=moves((1,[.32,1.06,0]))),
 group([.94,.69,.81],[box([0,0,0],[.14,.18,.12],gold),*[box([s*.15,0,0],[.18,.083,.017],slate) for s in (-1,1)]],
 keys=moves((1,[.19,.35,.81])))])
# 17. Cierre con tres piezas sencillas; el eje cruza el bloque y recibe su último disco.
body=group([.37,.22,.13],[box([0,0,0],[.70,.16,.42],walnut,'wood'),tube([.22,-.03,0],[.071,.64,.071],silver,rot=[90,0,0]),
 tube([.22,-.03,-.29],[.28,.07,.28],navy,'rubber',rot=[90,0,0]),
 tube([.22,-.03,.62],[.28,.07,.28],navy,'rubber',rot=[90,0,0],keys=moves((.65,[.22,-.03,.29]),(1,[.22,-.03,.29]))),
 tube([-.21,-.03,.25],[.28,.07,.28],navy,'rubber',rot=[90,0,0]),orb([0,.22,0],.26,red,'rubber')],focus=True)
shot('Sobre la mesa de Miga, una rueda suelta se desliza en el eje de madera. La maqueta de sobremesa queda montada con la pelota encima, lista para repetir el experimento.',
 cam([1.60,1.56,3.49],[0,.57,0],38,'arc'),workshop,[stage(wide=2.33,deep=1.18),miga([-.45,.01,-.12],.68,18,'point'),body])
# Superficies y accesorios de cada set: apoyos físicos, iluminación rasante y referencias de profundidad.
for i in (0,1,3,6,7,14,16):
    scenes[i]['nodes'].append(box([0,-.61,-.22],[19,.07,12],
               ['#9aa7a0','#838e87','#658085','#819c95','#71948c','#778e8d','#8c9993'][[0,1,3,6,7,14,16].index(i)],'rubber'))
# Bisagras de la vitrina y tres mordazas en el lugar de trabajo.
scenes[0]['nodes'] += [tube([x,.405,-.22],[.075,.14,.075],gold,rot=[0,0,90]) for x in (.19,.73)]
for side in (-1,1):
    scenes[1]['nodes'].append(group([side*1.27,.38,-.95],[box([0,0,0],[.25,.73,.23],slate),
           box([0,.38,0],[.34,.08,.34],silver)]))
scenes[3]['nodes'].append(group([0,.10,-.22],[box([-.52,.10,0],[.095,.24,.14],gold),box([.52,.10,0],[.095,.24,.14],gold)]))
# El fondo sirve de referencia al tránsito del carro; no acompaña la cámara.
scenes[7]['nodes'] += [group([x,-.28,-.64],[tube([0,.14,0],[.043,.54,.043],cream),
                         orb([0,.45,0],.082,gold,'signal')]) for x in (-1.08,1.08)]
for i in (0,1,3,6,7,14,16): validate_scene(scenes[i])
# La caja apoya su base en el tablero. El gancho dura quince fotogramas.
for n in scenes[0]['nodes']:
    if n.get('pos') in ([.46,.31,.03],[.47,.39,-.22]) or n.get('shape')=='cylinder':
        n['pos'][1]-=.20
def still_eyes(n):
    if n.get('keys') and any('size' in k for k in n['keys']):
        n.pop('keys')
    for child in n.get('children',[]): still_eyes(child)
still_eyes(scenes[0]['nodes'][1])
# Partes visibles que comprueba el inspector geométrico en el carrito y las dos flechas.
scenes[7]["nodes"][13]["proof"] = "carrito con Miga"
scenes[7]["nodes"][14]["proof"] = "pelota coral"
scenes[13]["nodes"][12]["children"][12]["children"][0]["children"][1]["proof"] = "punta de la fuerza sobre la cápsula"
scenes[13]["nodes"][13]["children"][8]["children"][1]["proof"] = "punta de la fuerza sobre el gas"

for scene in scenes:
    validate_scene(scene)
sys.stdout.write(json.dumps(scenes, ensure_ascii=False, indent=2))
