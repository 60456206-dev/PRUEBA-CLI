"""Dirección de las miniaturas de una central Pelton. Unidades Y arriba y Z hacia cámara."""
import math
from pathlib import Path

from miga import contextual_outfit, place_host
from visual_originality import validate_scene, save_json

INK, IRON, SLATE = "#142e38", "#405866", "#627c89"
MOSS, PINE, MINT = "#4c7360", "#204e4a", "#93ac96"
MILK, SNOW, STONE = "#e8ddbd", "#f5f4e8", "#928c79"
AMBER, HONEY, COPPER = "#dc8a2d", "#f7bd4d", "#b95e39"
LAKE, STREAM, FOAM = "#0a819c", "#29c5d6", "#c5fbf4"
RED, NAVY = "#c55444", "#315789"
SETTING = "Central Pelton de altura en un desfiladero andino con embalse escalonado, tubería ocre y nave de piedra sobre el canal de restitución."
TREATMENT = "Seguimos el agua por un desnivel de la cordillera hasta una rueda de cucharas dobles. Una sección bifurca el chorro; un corte longitudinal separa el canal del eje seco; otro transversal revela la inducción y un circuito de lámpara cierra el recorrido."
SCENES = []


def part(shape, pos, size, color, mat="paint", **pose):
    return dict(shape=shape, pos=list(pos), size=list(size), color=color, material=mat, **pose)


def box(p, s, color, mat="paint", **pose):
    return part("box", p, s, color, mat, **pose)


def ball(p, s, color, mat="paint", **pose):
    return part("sphere", p, s, color, mat, **pose)


def cylinder(p, s, color, mat="paint", **pose):
    return part("cylinder", p, s, color, mat, **pose)


def ring(p, s, color, rot, mat="paint", **pose):
    return part("torus", p, s, color, mat, rot=list(rot), **pose)


def group(p, *nodes, **pose):
    return dict(pos=list(p), children=list(nodes), **pose)


def keys(field, *stops):
    return [dict(t=t, **{field:list(value)}) for t, value in stops]


def rod(a, b, radius, col, mat="paint"):
    dx, dy, dz = [b[i]-a[i] for i in range(3)]
    length = math.sqrt(dx*dx+dy*dy+dz*dz)
    yaw = math.degrees(math.atan2(dz, dx))
    tilt = -math.degrees(math.acos(max(-1,min(1,dy/length))))
    return group([(a[i]+b[i])/2 for i in range(3)], cylinder([0,0,0],[2*radius,length,2*radius],col,mat,
                 rot=[0,0,tilt]), rot=[0,-yaw,0])


def tube(points,r,col,mat="paint"):
    return [rod(a,b,r,col,mat) for a,b in zip(points,points[1:])]


def xdisk(p, diameter, thick, col, mat="metal", **pose):
    return cylinder(p,[diameter,thick,diameter],col,mat,rot=[0,0,-90],**pose)


def zdisk(p, diameter, thick, col, mat="metal", **pose):
    return cylinder(p,[diameter,thick,diameter],col,mat,rot=[90,0,0],**pose)


def dot(p, scale=.09, color=FOAM, **pose):
    return ball(p,[scale]*3,color,"signal",**pose)


def droplets(path, color=FOAM, radius=.055, count=3):
    # El recorrido real se reinicia dentro de la tubería o fuera del campo de interés.
    output = []
    for i in range(count):
        phase = (i+.18)/count
        stops = []
        for lap in (0,1):
            for j,p in enumerate(path):
                t=lap+j/(len(path)-1)-phase
                if .0001<t<=1:
                    stops.append((t,p))
        u=phase*(len(path)-1); idx=min(int(u),len(path)-2)
        start=[v+(w-v)*(u-idx) for v,w in zip(path[idx],path[idx+1])]
        # Se retira el punto al final del trazo antes del reinicio.
        wrap=1-phase
        stops=[(t,p) for t,p in stops if abs(t-wrap)>1e-6]
        stops.extend([(wrap,path[-1]),(min(1,wrap+.001),path[0])])
        output.append(dot(start,radius,color,keys=keys("pos",*sorted(stops))))
    return output


def presenter(p,scale,turn,gesture="point",cue=None):
    shot=dict(nodes=[], host=dict(pos=list(p),size=[scale]*3,rot=[0,turn,0],
              outfit=contextual_outfit("chaleco de alta visibilidad"),gesture=gesture))
    if cue is not None:
        shot["reactionAt"]=cue
    place_host(shot,"chaleco")
    return shot["nodes"][0]


def peak(x,y,z,width,height,c):
    return [part("cone",[x,y,z],[width,height,width*.62],c),
            part("cone",[x,y+height*.34,z],[width*.34,height*.33,width*.215],SNOW)]


def high_valley():
    parts=[]
    for spec in ((-2.65,1.32,-5.1,4.9,5.1,SLATE),(.52,1.45,-6.0,5.4,6.0,"#839a9f"),
                 (3.0,1.22,-5.0,4.0,4.25,SLATE),(-2.10,.19,-3.55,4.0,3.25,MOSS)):
        parts.extend(peak(*spec))
    for x,y,s in ((-1.60,.45,.40),(-1.34,.49,.34),(1.16,.35,.51),(1.54,.22,.42),(1.37,.28,.35)):
        parts.extend([cylinder([x,y-.07,-1.60],[.05,s*.64,.05],STONE),
                      part("cone",[x,y+s*.39,-1.60],[s*.52,s,s*.52],PINE)])
    return parts


def shed(x,y,z,s):
    body=[box([0,.33,0],[1.1,.65,.67],STONE),box([0,.71,0],[1.24,.10,.78],SLATE),
          box([0,.47,.351],[.94,.22,.035],INK)]
    for xx in (-.32,-.10,.12,.34):
        body.append(box([xx,.47,.377],[.15,.15,.03],"#a5d3cc","glass"))
    return group([x,y,z],*body,size=[s]*3)


def guardrail(a,b,y,z):
    parts=[rod([a,y+.22,z],[b,y+.22,z],.028,AMBER)]
    for xx in (a,(a+b)/2,b):
        parts.append(box([xx,y+.08,z],[.04,.29,.04],INK))
    return parts


def workshop(tint=STONE):
    bits=[box([0,-.17,-.34],[6,.26,4.2],SLATE),box([0,1.1,-2.1],[5.5,2.7,.16],tint),
          box([0,1.46,-1.99],[3.85,.74,.045],"#729994")]
    for x in (-1.70,-.85,0,.85,1.70):
        bits.append(box([x,1.46,-1.94],[.045,.75,.04],INK))
    return bits


def frame(place,action,eye,at,sky,objects,move="locked",cue=None):
    s=dict(location=place,strategy=action,sky=sky,camera=dict(pos=eye,at=at,fov=36,move=move),nodes=objects)
    if cue is not None:
        s["reactionAt"]=cue
    validate_scene(s)
    SCENES.append(s)


def runner(x,y,z,r,turn=310,buckets=12,finish="metal"):
    parts=[zdisk([0,0,0],r*1.51,r*.23,IRON,finish),
           zdisk([0,0,r*.135],r*1.26,r*.042,AMBER,finish),
           zdisk([0,0,r*.171],r*.65,r*.105,SLATE,finish),
           zdisk([0,0,r*.233],r*.29,r*.05,HONEY,finish)]
    for i in range(buckets):
        a=i*360/buckets
        # Cada pareja tiene la boca orientada tangencialmente, con dos cavidades axiales.
        cups=[box([0,-r*.88,0],[r*.21,r*.23,r*.19],IRON)]
        for side in (-1,1):
            zz=side*r*.133
            cups.extend([ball([0,-r*.92,zz],[r*.28,r*.34,r*.29],MILK,finish),
                         ball([-r*.095,-r*.935,zz],[r*.116,r*.24,r*.205],SLATE,finish)])
        parts.append(group([0,0,0],*cups,rot=[0,0,a]))
    parts.append(dot([0,r*.53,r*.19],r*.14,RED))
    return group([x,y,z],*parts,keys=keys("rot",(.52,[0,0,turn*.48]),(1,[0,0,turn])))


def jet(a,b,width):
    bits=[rod(a,b,width,STREAM,"glass")]
    p=[a,[(a[i]+b[i])*.5 for i in range(3)],b]
    bits.extend(droplets(p,FOAM,width*.64))
    return bits


def marked_stream(path, radius, tracer):
    guide = tube(path, radius, STREAM, "paint")
    surface = [[x, y, z + radius] for x, y, z in path]
    return guide + droplets(surface, FOAM, tracer)


def apparatus():
    # 1. Vista exterior de la instalación funcionando, situada en el desfiladero.
    piping=[[-1.60,2.02,-1.22],[-1.18,1.75,-1.08],[-.37,.89,-.92],[.20,.58,-.65]]
    creek=[[-.36,.04,.33],[-.12,-.02,.63],[.30,-.09,.91],[.74,-.11,1.14]]
    b=high_valley()+[box([-.95,.32,-1.32],[2.8,.32,1.0],MOSS,rot=[0,0,-26]),
       shed(.61,.21,-.88,1.17),box([-.24,.21,.22],[1.83,.12,.39],STONE),
       box([-.89,.08,.19],[.14,.37,.35],IRON),box([.53,.02,.20],[.16,.37,.33],IRON),
       group([0,0,0],*tube(piping,.088,AMBER,"metal"),focus=True),*guardrail(-1.02,.56,.28,.02),
       *tube(creek,.15,LAKE),*droplets(creek,FOAM,.11),presenter([-.58,.28,.33],.62,15)]
    frame("Pasarela sobre el canal al pie de la cordillera","Karlo sigue con el brazo una tubería ocre que baja desde la cornisa nevada. El agua de restitución ya corre bajo sus botas frente a la nave de generación.",
          [-.72,1.63,5.05],[0,1.06,-.36],["#5894ae","#e5d6b1"],b,"truck")

    # 2. Perfil del salto con dos niveles claramente separados.
    slope=[[-.84,1.79,.04],[-.60,1.65,.04],[.32,.63,.04],[.79,.39,.04]]
    b=[box([-.96,1.29,-.17],[.97,.81,.57],STONE),box([-.97,1.73,-.16],[.96,.09,.52],LAKE,"glass"),
       box([-.51,1.55,-.18],[.13,.46,.60],MILK),box([-.07,.89,-.30],[1.51,.41,.63],MOSS,rot=[0,0,-42]),
       box([.82,.21,-.11],[1.0,.27,.75],STONE),shed(.94,.34,-.31,.55),
       group([0,0,0],*tube(slope,.115,AMBER),focus=True),
       *tube([[x,y,z+.096] for x,y,z in slope],.042,LAKE),
       *droplets([[x,y,z+.148] for x,y,z in slope],FOAM,.075,4)]
    for x,y,k in ((-.40,1.52,0),(-.10,1.19,0),(.18,.88,0)):
        b.append(box([x,y-.20,-.05],[.085,.32,.32],SLATE))
    frame("Perfil geológico del embalse y el pie de carga","Un marcador de agua desciende por la conducción seccionada entre dos cotas, desde la superficie del embalse al piso de la sala de máquinas.",
          [.4,1.46,4.42],[.01,1.03,-.03],["#9dbab9","#e8d9b1"],b,"dolly")

    # 3. Corte longitudinal del inyector: aguja ajustable y chorro a presión atmosférica.
    b=[box([-.49,.99,-.16],[1.45,.72,.15],INK),
       *tube([[-1.25,1.32,.03],[-.30,1.32,.03],[.23,1.09,.03],[.42,1.09,.03]],.065,IRON,"metal"),
       *tube([[-1.25,.66,.03],[-.30,.66,.03],[.23,.89,.03],[.42,.89,.03]],.065,IRON,"metal"),
       rod([-1.26,.99,-.048],[.35,.99,-.048],.12,LAKE,"glass"),
       group([0,0,0],rod([-1.27,.99,.08],[-.45,.99,.08],.048,COPPER),
             part("cone",[-.27,.99,.08],[.22,.45,.22],HONEY,"metal",rot=[0,0,-90]),
             focus=True,keys=keys("pos",(.55,[-.17,0,0]),(.90,[-.17,0,0]))),
       *jet([.39,.99,.015],[1.20,.99,.015],.056),
       box([-.50,.43,0],[.66,.10,.48],SLATE)]
    for x in (-1.13,-.88,-.60):
        b.append(zdisk([x,1.34,.09],.078,.05,MILK))
    frame("Galería del inyector, corte a la altura de la aguja","Una aguja cónica de latón retrocede dentro de la boca seccionada. La salida concentra el agua en un chorro libre horizontal que se proyecta al aire.",
          [.14,1.35,3.96],[0,.98,0],["#516d76","#b3bcb1"],b,"locked")

    # 4. Tangente en el borde inferior de la rueda libre, lado de inspección abierto.
    r=.79; cx=.24; cy=1.03; hit=cy-.93*r
    wheel=runner(cx,cy,0,r,240)
    wheel["focus"]=True
    b=workshop("#7b8983")+[wheel,box([.23,.6,-.33],[.25,1.0,.29],IRON),zdisk([cx,cy,.20],.15,.10,HONEY),
       xdisk([-.99,hit,.005],.27,.45,IRON),xdisk([-.82,hit,.005],.19,.12,AMBER),
       *jet([-.76,hit,.007],[cx-.09,hit,.007],.052)]
    frame("Trampilla lateral de inspección del rodete","La boquilla entra por la izquierda al pie del rodete. El chorro tangente se encuentra con sucesivas parejas de cucharas, mientras una marca roja recorre la rueda.",
          [-1.49,1.48,4.42],[.06,.89,0],["#526d71","#c1cdc1"],b,"arc")

    # 5. La cara de la doble cuchara aparece de frente, orientada con la entrada desde arriba.
    outline=[(0,1.16),(.08,.84),(.27,.64),(.52,.63),(.70,.81),(.76,1.10),(.70,1.30)]
    inlet=[[0,1.91,.14],[0,1.59,.14],[0,1.20,.14]]
    b=[box([0,.62,-.25],[1.42,.10,.43],SLATE),
       part("cone",[0,1.11,.12],[.18,.40,.17],HONEY,focus=True),
       *marked_stream(inlet,.072,.089)]
    for side in (-1,1):
        wall=[[x*side,y,.025] for x,y in outline]
        trace=[[0,1.23,.17],[side*.12,.98,.17],[side*.28,.81,.17],[side*.47,.76,.17],
               [side*.59,.89,.17],[side*.65,1.13,.17],[side*.72,1.43,.17]]
        b.extend([ball([side*.38,.97,-.095],[.75,.73,.22],MILK),
                  ball([side*.38,.98,.014],[.57,.55,.10],SLATE),
                  *tube(wall,.062,MILK),
                  group([0,0,0],*marked_stream(trace,.037,.080),
                        focus=True,proof="Rama izquierda" if side < 0 else "Rama derecha")])
    frame("Vitrina de sección de una cuchara doble","Una sección frontal ampliada muestra la arista en medio de dos cavidades. El chorro entra desde arriba, se separa y dos trazadores retornan por los flancos curvos.",
          [.10,1.35,3.36],[0,1.17,0],["#274751","#88a4a2"],b,"dolly")

    # 6. Mecanismo de par en un sector de prueba, con brazo y pivote solidarios.
    lever=[zdisk([0,0,0],.42,.17,IRON,"paint"),zdisk([0,0,.105],.21,.07,HONEY,"paint"),
           box([0,-.37,.015],[.14,.63,.12],AMBER),box([0,-.70,0],[.24,.13,.29],IRON)]
    for zz in (-.12,.12):
        lever.extend([ball([0,-.73,zz],[.26,.27,.23],MILK),
                      ball([-.096,-.73,zz],[.09,.18,.16],SLATE)])
    swing = [(0,-28),(.24,-28),(.53,0),(.78,22),(1,28)]
    lever=group([-.03,1.43,.04],*lever,rot=[0,0,swing[0][1]],
                keys=keys("rot",*((t,[0,0,angle]) for t,angle in swing[1:])),focus=True)
    # La altura del chorro es fija. Su extremo y la descarga siguen la boca de la cuchara.
    nozzle_x, jet_y = -.88, .75
    contact = [(t,-.03 + .73*math.sin(math.radians(angle)) - .065) for t,angle in swing]
    inlet = group([nozzle_x,jet_y,.04], *marked_stream([[0,0,0],[1,0,0]],.052,.061),
                  size=[contact[0][1]-nozzle_x,1,1],
                  keys=keys("size",*((t,[x-nozzle_x,1,1]) for t,x in contact[1:])))
    runoff = group([contact[0][1],jet_y,.04],
                   *marked_stream([[0,0,0],[.04,-.036,.14],[-.045,-.12,.24],[-.21,-.29,.29]],.028,.049),
                   keys=keys("pos",*((t,[x,jet_y,.04]) for t,x in contact[1:])))
    arc=[[-.03+.87*math.sin(math.radians(v)),1.43-.87*math.cos(math.radians(v)),-.16] for v in (-30,-10,10,30,50,70)]
    b=[box([0,1.07,-.35],[2.31,1.70,.13],SLATE),*tube(arc,.018,MILK),
       *[zdisk(p,.07,.03,HONEY,"paint",focus=(i==len(arc)-1)) for i,p in enumerate(arc)],
       lever,xdisk([-1.01,jet_y,.04],.22,.26,IRON,"paint",focus=True),inlet,runoff]
    frame("Banco dinamométrico con un sector de rueda y escala de arco","El chorro desvía un brazo de prueba montado sobre el mismo pivote. La cuchara arrastra una marca por una escala curva, haciendo visible el par alrededor del eje.",
          [-1,1.46,3.70],[-.01,1.03,0],["#53656a","#c6bca6"],b,"locked")

    # 7. Dos destinos distintos: salida del agua y transmisión del giro por el eje seco.
    b=workshop("#849c94")
    longshaft=group([0,1.04,0],xdisk([0,0,0],.16,1.49,"#b4c6cf","paint"),
                    box([0,.081,.02],[.62,.038,.04],AMBER),keys=keys("rot",(1,[320,0,0])),focus=True)
    rotor=runner(0,0,0,.46,330,8,"paint")
    tail=[[-.70,.71,.08],[-.78,.42,.12],[-.81,.23,.20],[-.78,.13,.54],[-.69,.10,.83]]
    b.extend([group([-.70,1.04,0],rotor,rot=[0,65,0],focus=True),longshaft,
              box([.42,.55,-.02],[.22,.82,.48],IRON),xdisk([.48,1.04,0],.29,.14,SLATE,"paint"),
              group([0,0,0],xdisk([.96,1.04,0],.66,.45,PINE,"paint"),
                    xdisk([.78,1.04,0],.55,.10,AMBER,"paint"),
                    box([.98,.54,-.03],[.52,.32,.59],SLATE),focus=True),
              group([0,0,0],*marked_stream(tail,.096,.105),focus=True,proof="Canal de salida")])
    for x in (.87,.97,1.07):
        b.append(xdisk([x,1.04,0],.676,.035,MOSS,"paint"))
    frame("Trinchera del canal y bancada del eje en la nave","El agua cae por el canal a los pies del rodete mientras la chaveta ocre describe vueltas sobre la barra seca que entra en la carcasa del generador.",
          [1.19,1.65,4.63],[0,.82,0],["#597e79","#d5d1b2"],b,"truck")

    # 8. Vista axial del alternador abierto con rotor bipolar y bobinas fijas.
    mag=[box([-.23,0,0],[.46,.33,.21],RED),box([.23,0,0],[.46,.33,.21],NAVY),
         zdisk([0,0,.14],.17,.07,MILK),dot([-.32,.05,.12],.07,MILK)]
    b=[box([0,.23,-.02],[1.59,.13,.50],IRON),zdisk([0,.99,-.17],1.53,.18,SLATE,"paint"),
       zdisk([0,.99,-.075],1.17,.073,INK,"paint"),
       group([0,1.0,.06],*mag,keys=keys("rot",(.5,[0,0,145]),(1,[0,0,312])),focus=True)]
    for side in (-1,1):
        x=side*.63
        coils=[ring([x,.78+k*.076,.055],[.35,.17,.40],COPPER,[0,0,0],"paint") for k in range(7)]
        b.append(group([0,0,0],box([x,1.01,.03],[.21,.70,.23],IRON),*coils,focus=True))
    b.extend([rod([.23,1.65,.05],[.65,1.65,.05],.032,COPPER),zdisk([0,1.77,0],.54,.09,STONE,"paint"),
              zdisk([0,1.77,.06],.43,.038,MILK,"ceramic",focus=True),
              group([0,1.75,.10],box([0,.079,0],[.023,.18,.035],RED),rot=[0,0,-54],
                    keys=keys("rot",(.27,[0,0,48]),(.58,[0,0,-45]),(.88,[0,0,49]),(1,[0,0,5]))),
              zdisk([0,1.75,.13],.047,.02,INK)])
    frame("Ventana frontal del alternador con el estator descubierto","El rotor imantado de dos colores gira entre dos bobinas fijas de cobre. Una aguja oscila en el instrumento conectado a las bobinas.",
          [.11,1.45,3.63],[0,1.07,0],["#38545d","#acb9ab"],b,"dolly")

    # 9. Demostración eléctrica. El contacto cierra antes de iluminar y de la reacción.
    off=[.32,1.27,.14]; filament=[.32,1.28,.22]; cue=.55
    slide=group([-.34,.90,.12],rod([0,0,0],[.35,0,0],.038,COPPER,"metal"),dot([.34,0,0],.087,RED),
                rot=[0,0,37],keys=keys("rot",(.025,[0,0,37]),(.20,[0,0,0]),(1,[0,0,0])),focus=True)
    b=workshop("#a4b0a2")+[box([0,.68,0],[2.30,.18,1.08],STONE),box([1,.34,-.02],[.15,.60,.48],SLATE),
       box([-.97,.34,-.02],[.15,.60,.48],SLATE),box([-.16,.815,.14],[.60,.095,.35],INK),
       *[cylinder([x,.86,.13],[.13,.12,.13],HONEY,"metal") for x in (-.34,.00)],slide,
       cylinder([.32,.90,.12],[.26,.20,.26],SLATE,"metal"),cylinder([.32,1.02,.12],[.16,.13,.16],COPPER,"metal"),
       ball(off,[.33,.43,.30],"#a8bbb6","glass",focus=True,proof="Bombilla del circuito"),
       ball(filament,[.042,.053,.038],HONEY,"signal",keys=keys("size",(.20,[.042,.053,.038]),(.245,[.30,.36,.24]),(1,[.30,.36,.24]))),
       rod([.36,1.33,.24],[.40,1.40,.24],.016,MILK),
       box([.75,.94,-.02],[.35,.28,.24],PINE,focus=True),
       *[zdisk([x,.94,.12],.078,.065,HONEY,"paint") for x in (.65,.85)],
       *tube([[-.34,.86,.16],[-.52,.80,.29],[-.52,.80,.44],[.65,.80,.44],[.65,.94,.15]],.024,RED),
       *tube([[0,.88,.13],[.14,.82,.16],[.24,.90,.14]],.023,COPPER),
       *tube([[.40,.90,.14],[.47,.82,.24],[.85,.82,.24],[.85,.94,.15]],.025,NAVY),
       rod([.75,.94,-.14],[.75,.94,-1.98],.064,IRON),
       presenter([-.73,.79,-.08],.59,16,"react",cue)]
    for dx,dy in ((-.22,.16),(.01,.27),(.24,.12),(.26,-.06)):
        b.append(group([.32+dx,1.28+dy,.12],box([0,.032,0],[.019,.093,.022],HONEY,"signal"),
                       rot=[0,0,-math.degrees(math.atan2(dx,dy))],size=[.005]*3,
                       keys=keys("size",(.20,[.005]*3),(.25,[1]*3),(1,[1]*3))))
    frame("Mesa de señalización junto al cuadro eléctrico de la central","Se abate un contacto de cobre; al cerrarse, prende la bombilla del circuito que viene del generador. Karlo alza los brazos después de verla iluminarse.",
          [.42,1.59,3.93],[-.02,1.17,0],["#62807b","#e3d2b5"],b,"locked",cue)


if __name__ == "__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("salida",type=Path)
    opt=parser.parse_args()
    apparatus()
    save_json(opt.salida,SCENES)
