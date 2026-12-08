"""Galería, banco hidráulico y cuadro de la misma central, con sus luces y sus apoyos."""
import math
import sys
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"tools"))
import maqueta_base as base
from maqueta_base import box, ball, cylinder, group, keys, rod, xdisk, zdisk, tube
from visual_originality import save_json, validate_scene

ROCK, STEEL, NIGHT, COPPER = "#415168", "#315465", "#172f40", "#ae5433"
WATER, FOAM, BRASS = "#079bb9", "#c9faf2", "#edac3a"


def wall(color, back=-1.42):
    return box([0,1.55,back],[9,4.9,.16],color)


def girder(x,z):
    return group([x,0,z],box([0,1.25,0],[.11,2.5,.12],STEEL),
                 box([0,.03,0],[.31,.07,.26],COPPER))


def gallery():
    parts=[wall("#183e49"),box([0,-.09,2.2],[8,.20,9],ROCK)]
    for x in (-2.1,-.68,.72,2.07):
        parts.append(girder(x,-1.12))
        parts.append(box([x,.19,-1.05],[.55,.05,.24],"#4a717b"))
    parts.extend([rod([-3,1.78,-1.08],[3,1.78,-1.08],.085,COPPER),
                  rod([-3,1.58,-1.14],[3,1.58,-1.14],.05,BRASS)])
    for x in (-1.3,.08,1.58):
        parts.append(xdisk([x,1.78,-1.06],.235,.075,"#664635","paint"))
    return parts


def scenery(name, parts):
    return dict(children=parts,scenery=name)


def streaks(start,end):
    # Cada reflejo cruza la sección libre ocho veces; se reinicia dentro de la boca.
    out=[]
    for j,phase in enumerate((.12,.45,.78)):
        stops=[]
        for k in range(9):
            a=(k-phase)/8
            b=(k+1-phase)/8
            if 0<a<1:
                stops.extend([(a-.0004,[end,.99,.068]),(a,[start,.99,.068])])
            if a<=1<=b:
                finish=start+(end-start)*(1-a)/(b-a)
                stops.append((1,[finish,.99,.068]))
        out.append(ball([start+(end-start)*phase,.99,.068],[.13,.030,.032],
                        FOAM,"signal",keys=keys("pos",*stops)))
    return out


def design():
    base.SCENES.clear()
    base.apparatus()
    scenes=base.SCENES
    for scene,sky,light in zip(scenes,[
        ("#21577a","#c88848"),("#356078","#987453"),("#102c37","#29616b"),
        ("#183641","#315361"),("#173a4b","#376571"),("#273a49","#635345"),
        ("#234957","#786447"),("#242e45","#5e4944"),("#244651","#657767")],[
        ("#ffe1a5","#a2cce2","#96d5ec",1.06),("#ffe5b1","#a2cad8","#a5c6d2",1.02),
        ("#ffe2ad","#7abbd0","#74d8e6",1.04),("#ffe1a9","#8ac3d2","#a6cce0",1.00),
        ("#e6f5ff","#78b9ca","#ffce81",1.00),("#f8deac","#98bcce","#ffc377",1.02),
        ("#f2dfba","#81b9ce","#99d7d6",1.03),("#ffdaac","#abb2dc","#78c6d6",1.00),
        ("#ffdfad","#abcfce","#ffc577",1.03)]):
        scene["sky"]=list(sky)
        scene["lighting"]=dict(zip(("key","fill","rim","exposure"),light))

    scenes[0]["nodes"].append(scenery("Canal de restitución entre dos taludes",[
        box([0,-.31,2],[12,.25,12],"#067386"),box([-2.11,-.15,1.8],[2.40,.34,8.0],"#41594c"),
        box([2.12,-.19,1.9],[2.25,.29,8.0],"#53634b"),
        box([.89,.25,-1.59],[2.1,.26,.46],"#56574a")]))
    scenes[1]["nodes"].append(scenery("Estratos de roca bajo la tubería y espejo del embalse",[
        box([-.18,-.55,-.80],[3.8,1.3,1.10],"#534b40",rot=[0,0,-23]),
        box([-.22,.30,-.44],[2.2,.28,.42],"#5b6956",rot=[0,0,-27]),
        box([-.26,.12,-.47],[2.33,.24,.43],"#825b42",rot=[0,0,-27]),
        box([-.26,-.07,-.48],[2.35,.18,.44],"#48566a",rot=[0,0,-27]),
        box([-1.38,1.72,-.7],[1.13,.05,.85],"#128fa0")]))
    inj=scenes[2]
    needle=inj["nodes"][8]
    needle.update(pos=[.43,0,0],keys=keys("pos",(.18,[.43,0,0]),(.57,[.06,0,0]),(1,[.06,0,0])))
    water=group([.39,.99,.021],rod([0,0,0],[.84,0,0],.060,WATER),
                size=[1,.27,.27],keys=keys("size",(.18,[1,.27,.27]),(.58,[1,1,1]),(1,[1,1,1])))
    inj["nodes"][9:13]=[water,*streaks(.41,1.20)]
    inj["nodes"].append(scenery("Galería entubada del inyector y pedestal",gallery()+[
        box([-.50,.21,0],[.25,.41,.29],STEEL),xdisk([-1.26,.99,-.015],.38,.17,COPPER,"paint")]))
    inj["camera"].update(move="truck",keys=[{"t":.55,"at":[-.08,.98,0]},{"t":1,"at":[.17,.98,0]}])
    inj["strategy"]="En el inyector se retira la aguja de latón, aumenta el grosor del chorro libre y los reflejos salen de la boca hacia la derecha."

    scenes[3]["nodes"].append(scenery("Trampilla de la carcasa abierta",[
        zdisk([.24,1.02,-.46],1.96,.13,"#374f56","paint"),
        *[zdisk([.24+.87*math.cos(a),1.02+.87*math.sin(a),-.35],.09,.06,BRASS,"paint") for a in (0,.65,1.38,2.12,2.88,3.6,4.35,5.30)]]))
    scenes[4]["nodes"].append(scenery("Marco de inspección de la cuchara",[
        wall("#254955",-1.15),box([0,.37,-.36],[2.22,.15,.42],STEEL),
        *[box([x,1.12,-.49],[.13,1.45,.15],COPPER) for x in (-1.01,1.01)],
        *[zdisk([x,y,-.38],.08,.04,BRASS,"paint") for x in (-1.01,1.01) for y in (.54,1.73)]]))
    scenes[5]["nodes"].append(scenery("Anclajes del banco dinamométrico",[
        wall("#354952",-1.18),box([0,.1,-.21],[2.65,.14,.72],STEEL),
        *[box([x,.29,-.39],[.11,.42,.12],COPPER) for x in (-.99,.98)],
        *[zdisk([x,y,-.26],.10,.05,BRASS,"paint") for x in (-1.07,1.05) for y in (.30,1.82)]]))
    scenes[6]["nodes"].append(scenery("Canal y pasarela de la bancada",[
        box([-.79,.032,.38],[.57,.05,1.40],WATER),box([-1.12,.13,.4],[.09,.29,1.49],STEEL),
        box([-.46,.13,.4],[.09,.29,1.49],STEEL),*base.guardrail(-1.43,1.55,.32,-.72)]))
    scenes[7]["nodes"].append(scenery("Bóveda del alternador y bandeja de cableado",[
        wall("#293b50",-1.15),box([0,.12,-.16],[2.8,.16,.67],STEEL),
        *[rod([x,.29,-.46],[x,1.84,-.46],.05,COPPER) for x in (-.98,-.86,.97)],
        *[box([x,1.055,-.43],[.24,.085,.17],BRASS) for x in (-.93,.97)]]))

    panel = scenes[8]
    panel["location"] = "Pasillo de celdas de la central, frente al cuadro mural y al volante de transmisión"
    panel["strategy"] = ("Karlo acciona la palanca lateral del armario. El piloto de pared prende al cerrar "
                         "el contacto y permanece encendido. Por la abertura se ve girar el volante de transmisión.")
    panel["camera"] = dict(pos=[1.15,1.63,3.84], at=[.02,1.18,-.08], fov=39, move="truck",
                           keys=[{"t":1,"pos":[.55,1.52,3.55],"at":[.07,1.20,-.12]}])
    panel["reactionAt"] = .54
    # Un cuadro de pie ocupa toda la altura. El cableado de pared sale hacia el generador al otro lado del vano.
    steel, enamel, gasket = "#526979", "#14818c", "#142f3d"
    hall = [
        wall("#27556a",-2.28), box([0,-.105,1.35],[9,.21,9],steel),
        box([-.86,1.37,-1.09],[1.66,2.76,.19],"#285466"),
        box([.31,2.64,-.98],[4.75,.19,.30],COPPER),
        box([1.75,1.32,-1.05],[.19,2.66,.31],steel),
        box([.06,1.35,-.45],[.96,2.70,.42],gasket),
        box([.07,1.36,-.207],[.86,2.54,.09],enamel),
        box([.07,.08,-.42],[1.04,.16,.57],steel),
    ]
    for x in (-.31,.45):
        for y in (.19,2.48):
            hall.append(zdisk([x,y,-.133],.052,.03,BRASS))
    for y in (.31,.39,.47):
        hall.append(box([.08,y,-.143],[.55,.031,.025],gasket))
    for x in (-1.23,-1.09,-.95):
        hall.extend([rod([x,.06,-.89],[x,2.07,-.89],.035,COPPER),
                     rod([x,2.07,-.89],[x,2.07,-.43],.035,COPPER),
                     box([x,.91,-.86],[.11,.06,.05],BRASS)])
    for x in (.61,1.61):
        hall.append(box([x,1.13,-1.46],[.12,2.26,.16],steel))
    hall.append(box([1.11,2.16,-1.46],[1.12,.14,.17],steel))
    # Detrás del vano se ve la transmisión en una fosa, separada del cuadro por una barandilla.
    wheel = [zdisk([0,0,0],1.10,.13,"#1d4350","paint"),
             base.ring([0,0,.094],[1.07,.17,1.07],COPPER,[90,0,0],"paint")]
    for k in range(3):
        wheel.append(box([0,0,.102],[.085,.99,.07],BRASS,rot=[0,0,k*60]))
    wheel.append(zdisk([0,0,.158],.22,.07,enamel,"paint"))
    hall.extend([box([1.13,.77,-1.67],[1.36,1.44,.13],gasket),
                 group([1.10,1.14,-1.43],*wheel,keys=keys("rot",(1,[0,0,420]))),
                 *base.guardrail(.56,1.66,.49,-.78)])
    for x in (.59,.90,1.21,1.52):
        hall.append(box([x,.12,-.80],[.19,.075,.26],steel))
    # Palanca mural, dos terminales y piloto constituyen un circuito legible de abajo arriba.
    pivot, tip = [-.18,1.06,-.036], [.167,.967,-.032]
    lever = group(pivot,rod([0,0,0],[0,.36,0],.048,"#cd713c","paint"),
                  ball([0,.358,.015],[.14,.14,.13],"#de6945","paint"),
                  rot=[0,0,-24],keys=keys("rot",(.03,[0,0,-24]),(.20,[0,0,-105]),(1,[0,0,-105])),
                  focus=True)
    operator = base.presenter([-.50,.012,.13],1.,5,"react",.54)
    shoulder = next(part for part in operator["children"] if part.get("pos")==[.324,1.045,0])
    shoulder.update(rot=[2,0,156],size=[1,1.24,1],
                    keys=keys("rot",(.03,[2,0,156]),(.20,[2,0,75]),(.25,[2,0,75]),
                              (.44,[-8,0,8]),(.54,[-8,0,8]),(.68,[-32,0,47]),(1,[-15,0,25])))
    panel["nodes"] = [
        scenery("Cuadro vertical, pasillo de cables y fosa del volante",hall),
        *[zdisk(loc,.16,.10,BRASS,"paint") for loc in (pivot,tip)],
        *tube([[.167,.967,-.094],[.29,.967,-.094],[.28,1.83,-.094],
               [.09,1.83,-.094]],.026,"#f3ae43"),
        *tube([[-.18,1.06,-.093],[-.26,1.05,-.093],[-.26,.69,-.093],
               [-.39,.69,-.093]],.024,"#ee8655"),
        lever, zdisk(pivot,.105,.13,gasket,"paint"),
        zdisk([.045,1.91,-.10],.49,.15,gasket,"paint"),
        zdisk([.045,1.91,.004],.403,.095,BRASS,"paint"),
        zdisk([.045,1.91,.059],.345,.032,"#344847","rubber"),
        ball([.045,1.91,.076],[.34,.34,.20],"#889c92","glass",focus=True,proof="Piloto del cuadro mural"),
        ball([.045,1.91,.122],[.038,.038,.03],"#ffdc40","signal",
             keys=keys("size",(.20,[.038,.038,.03]),(.25,[.32,.32,.15]),(1,[.32,.32,.15]))),
        operator,
    ]
    for angle in (-48,0,48):
        a=math.radians(angle)
        panel["nodes"].append(group([.045+.31*math.sin(a),1.91+.31*math.cos(a),.06],
                   box([0,.05,0],[.033,.10,.03],"#ffd85b","signal"),
                   rot=[0,0,-angle],size=[.003]*3,
                   keys=keys("size",(.20,[.003]*3),(.25,[1]*3),(1,[1]*3))))
    for i,stone,paint,pane in ((3,"#354951","#294850","#28535d"),(6,"#41575a","#316262","#326c72")):
        floor,side,windows=scenes[i]["nodes"][:3]
        floor.update(pos=[0,-.17,1.4],size=[7,.26,8.0],color=stone)
        side["color"]=paint
        windows["color"]=pane
    for s in scenes:
        validate_scene(s)
    return scenes


if __name__=="__main__":
    save_json(Path(__file__).resolve().parents[1]/"DIRECCION_VISUAL.json",design())
