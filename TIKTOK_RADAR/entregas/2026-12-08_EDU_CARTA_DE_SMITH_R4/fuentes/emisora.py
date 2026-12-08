"""Localizaciones físicas de una emisora de barrio y sus instrumentos de radiofrecuencia."""
import math

SETTING = "Emisora de radio en una manzana urbana"
TREATMENT = ("Miga diagnostica el alimentador de una emisora. Seguimos el coaxial desde la azotea "
             "hasta la unidad móvil, entramos en los instrumentos y regresamos a la antena al anochecer.")
LOCATIONS = [
    ("Azotea del transmisor", "Miga prueba la toma exterior al pie de la antena, con las azoteas del barrio detrás."),
    ("Galería de acometidas", "En la boca del conducto se separan las capas del coaxial sobre sus soportes."),
    ("Pasamuros de la fachada", "El trazado abierto en el muro permite seguir la ida y la vuelta hasta la terminación."),
    ("Unidad móvil aparcada", "Desde la furgoneta que da a la calle se orienta la pantalla del analizador hacia el operador."),
    ("Consola de calibración", "Dos escalas empotradas en el pupitre de la cabina convierten los ohmios en una lectura normalizada."),
    ("Cajón de metrología", "Una mordaza de la guía de inspección recorre la primera de tres divisiones."),
    ("Panel de distribución", "En el cuadro de la emisora nueve testigos separan potencia devuelta y entregada."),
    ("Cabrestante de la torre", "El alimentador se desenrolla junto a la torre y el índice del tambor recorre un arco."),
    ("Caja de derivación abierta", "Sobre el muro exterior del edificio, una segunda resistencia entra en los carriles del registro."),
    ("Puesto de escucha", "En el receptor de control, entre los monitores de estudio, la señal converge al centro."),
    ("Terraza de enlace al anochecer", "Miga compara dos indicadores en la barandilla mientras la antena sigue al aire sobre el barrio."),
]

STEEL, TEAL, CONCRETE = "#485b68", "#49787b", "#c7beb0"
BRICK, SUN, SHADE, LAMP = "#b56c58", "#e9b873", "#303e50", "#f1d08e"


def slab(x,y,z,w,h,d,color,**extra):
    return dict(shape="box",pos=[x,y,z],size=[w,h,d],color=color,**extra)


def pipe(x,y,z,w,h,color,rot=None):
    return dict(shape="cylinder",pos=[x,y,z],size=[w,h,w],color=color,rot=rot or [0,0,0])


def diagonal(x1,y1,x2,y2,z,color,width):
    dx,dy=x2-x1,y2-y1
    return slab((x1+x2)/2,(y1+y2)/2,z,width,math.hypot(dx,dy),width,color,
                rot=[0,0,-math.degrees(math.atan2(dx,dy))])


def tower(x,z,base=-.35,scale=1):
    nodes=[]
    for level in range(4):
        a=.33-.059*level
        b=a-.059
        y0=level*.63
        y1=y0+.63
        for sign in (-1,1):
            nodes.append(diagonal(sign*a,y0,sign*b,y1,0,BRICK if level%2==0 else CONCRETE,.055))
        nodes.extend([diagonal(-a,y0,b,y1,.015,STEEL,.03),diagonal(a,y0,-b,y1,.019,STEEL,.03)])
    nodes.extend([pipe(0,2.75,0,.05,.53,STEEL),slab(0,3.02,0,.10,.10,.10,"#eb684b",material="signal")])
    return dict(pos=[x,base,z],size=[scale]*3,children=nodes)


def district(night=False):
    colors=("#58647a","#675e72","#455f6b") if night else ("#8aa0a6","#c59b89","#898995")
    panes="#efc786" if night else "#647785"
    shapes=[]
    for i,(x,z,w,top) in enumerate([(-4.8,-5.4,1.9,1.2),(-3.0,-5.7,1.45,2.4),(-1.36,-6.8,1.6,1.55),
                                    (.36,-7.3,1.35,2.38),(1.92,-6.6,1.42,1.15),(3.58,-5.5,1.65,2.06),
                                    (5.22,-5.8,1.2,1.42)]):
        shapes.extend([slab(x,top-2.5,z,w,5,1.15,colors[i%3]),
                       slab(x,top+.045,z,w+.08,.09,1.23,STEEL)])
        for j in range(3):
            for side in (-1,1):
                shapes.append(slab(x+side*w*.23,top-.31-j*.43,z+.588,w*.25,.18,.025,panes))
    return shapes


def roof(night=False):
    surface=[
        slab(0,-.45,0,7,.88,5,"#879398"),slab(0,-.025,0,7.10,.06,5.12,CONCRETE),
        slab(0,.13,-2.0,7,.3,.14,BRICK),slab(0,.31,-2.0,7.05,.055,.2,CONCRETE),
        tower(1.62 if not night else -1.72,-1.6,0,1.02 if not night else .90),
        slab(-2.38,.36,-1.1,.85,.72,.6,TEAL)]
    for y in (.17,.28,.39,.50,.61):
        surface.append(slab(-2.38,y,-.785,.72,.033,.035,STEEL))
    return surface+district(night)


def acoustic_wall():
    result=[slab(0,1.05,-1.45,6,4,.18,"#736f72"),slab(0,-.28,0,5,.51,3,STEEL)]
    for x in (-2.6,-2.04,-1.48,1.48,2.04,2.60):
        result.append(slab(x,1.02,-1.28,.43,2.5,.18,"#485364"))
    return result


def brickwork():
    result=[slab(0,1,-.67,5.5,4.5,.17,"#ad786a")]
    for j in range(6):
        y=-.63+j*.6
        result.append(slab(0,y,-.572,5.5,.032,.025,"#d4a790"))
        for shift in (-2,0,2):
            result.append(slab(shift+(.49 if j%2 else -.46),y+.3,-.573,.034,.57,.025,"#d4a790"))
    return result


def conduit(x,y,z,length,color):
    return pipe(x,y,z,.12,length,color,[0,0,90])


def location(index):
    if index==0:
        return roof()+[conduit(1.52,.18,.13,1.23,STEEL),slab(.98,.16,.06,.68,.32,.68,TEAL),
                       conduit(-1.45,.055,.19,1.25,SHADE)]
    if index==1:
        shapes=[slab(0,-.24,0,5,.46,2.6,CONCRETE),slab(0,.88,-.92,5.5,2.85,.23,"#9b9f9a")]
        for y in (.11,1.4,1.75):
            shapes.extend([conduit(0,y,-.62,5.6,STEEL if y!=1.4 else BRICK),
                           *[slab(x,y,-.58,.10,.19,.17,CONCRETE) for x in (-1.65,-.85,.92,1.75)]])
        return shapes+[slab(-1.36,.70,.0,1.1,1.2,.77,TEAL),pipe(-.86,.69,.0,.82,.22,STEEL,[0,0,90])]
    if index==2:
        return brickwork()+[slab(0,.57,-.34,3.38,.97,.40,SHADE),slab(-1.43,.57,-.06,.22,1.16,.38,STEEL),
                             slab(1.43,.57,-.06,.22,1.16,.38,STEEL),conduit(-1.95,.58,-.22,1.05,TEAL),
                             conduit(1.95,.58,-.22,1.05,TEAL)]
    if index==3:
        return [*district(),slab(0,-1.24,0,22,.19,20,"#6e7780"),
                slab(0,-1.05,-3.1,12,.22,1.35,CONCRETE),
                *[slab(x,-1.13,1.52,.91,.025,.1,"#d4caaa") for x in (-3,-1,1,3)],
                slab(0,-.32,0,4,.63,2.2,"#4a8785"),
                *[pipe(x,-.66,.84,.90,.25,SHADE,[90,0,0]) for x in (-1.29,1.35)],
                *[pipe(x,-.66,.98,.43,.065,"#b1b9b2",[90,0,0]) for x in (-1.29,1.35)],
                slab(2.0,.52,-.12,.98,1.48,1.55,"#dba953"),
                slab(2.0,.94,.68,.78,.51,.06,"#789caa"),
                slab(2.32,.05,.13,.74,.34,1.72,"#c2995d"),
                slab(2.10,.39,.72,.24,.055,.05,STEEL),
                slab(0,-.035,0,4,.09,1.65,TEAL),slab(0,2.43,-.33,5,.18,2.1,"#c2a486"),
                slab(-1.57,1.14,-.65,.25,2.60,.36,SUN),slab(1.56,1.14,-.65,.25,2.60,.36,SUN),
                slab(0,.45,-.82,4,.67,.16,"#a79377"),slab(0,1.81,-.83,3.2,.065,.14,STEEL),
                *[slab(x,-.12,.74,.09,.1,.07,LAMP) for x in (-1.42,-1.25,1.25,1.42)]]
    if index==4:
        return acoustic_wall()+[slab(0,.80,-.30,3.15,1.68,.45,TEAL),slab(0,-.14,-.05,3.65,.34,1.45,STEEL),
                *[slab(x,.08,.50,.14,.045,.39,SUN if i==3 else "#b2a69c") for i,x in enumerate((-1.21,-.86,-.51,-.16,.19,.54,.89,1.24))],
                *[slab(x,1.75,-.27,.075,.13,.12,LAMP) for x in (-.83,-.69,-.55)]]
    if index==5:
        return [slab(0,.57,-.26,3.22,1.27,.34,"#395d69"),slab(0,.02,.04,3.40,.15,.85,STEEL),
                *[slab(x,.47,.11,.14,.91,.12,SUN) for x in (-1.57,1.57)],
                slab(0,-.55,-.23,4.6,1,.92,"#a79176"),slab(0,-.36,.27,1.18,.12,.13,SHADE),
                *[slab(x,1.64,-1.1,.28,.9,.13,"#759494") for x in (-1.6,-1,.9,1.55)],
                slab(0,1.22,-1.23,6,3,.15,"#bfac91")]
    if index==6:
        return [slab(0,.72,-.31,3.27,2.04,.33,"#9aadb0"),slab(0,-.67,-.15,3.9,1.38,1.15,STEEL),
                *[slab(0,-.19-i*.135,.45,2.83,.045,.035,SHADE) for i in range(5)],
                *[slab(x,1.59,-.07,.085,.065,.075,LAMP) for x in (-1.37,-1.21,-1.05)],
                slab(0,1.4,-1.02,5,4,.2,"#8b9298"),
                *[conduit(0,y,-.77,5.4,STEEL) for y in (1.91,2.23)]]
    if index==7:
        return [slab(0,-2.02,0,5.8,3.98,3,"#ac9882"),tower(-1.44,-1.4,-.05,1.12),
                *district(),slab(0,.22,-.17,1.60,.44,.48,STEEL),
                pipe(0,1.19,-.18,.21,1.87,TEAL),conduit(1.36,.31,.02,1.06,SHADE)]
    if index==8:
        return brickwork()+[slab(0,.82,-.32,2.12,1.76,.32,"#98a7a2"),
               slab(-1.50,.77,-.20,.75,1.81,.12,TEAL,rot=[0,-32,0]),
               *[slab(-1.5,.4+i*.13,-.09,.44,.038,.04,STEEL,rot=[0,-32,0]) for i in range(5)],
               *[pipe(x,-.38,-.27,.14,1.18,STEEL) for x in (-.56,.54)]]
    if index==9:
        return acoustic_wall()+[slab(0,-.25,-.1,4,.47,1.6,BRICK),slab(0,1.06,-.57,4.6,1.9,.51,"#5f686b"),
               *[slab(x,1.08,-.1,.68,1.32,.39,SHADE) for x in (-1.43,1.43)],
               *[pipe(x,y,.112,w,.06,STEEL,[90,0,0]) for x in (-1.43,1.43) for y,w in ((.93,.46),(1.48,.21))],
               *[slab(x,-.03,.62,.08,.05,.26,CONCRETE) for x in (-.64,-.44,-.24,0,.24,.44,.64)]]
    return [*roof(night=True),pipe(1.85,1.02,-2.13,.76,1.34,"#846c62"),
            dict(shape="cone",pos=[1.85,1.81,-2.13],size=[.88,.32,.88],color=SHADE),
            slab(.09,.54,-.22,2.56,1.07,.27,"#45676c"),
            slab(.09,.035,-.08,2.63,.14,.66,STEEL),pipe(1.58,.57,-.62,.07,1.21,SUN),
            pipe(-1.94,.57,-.62,.07,1.21,SUN),conduit(-.19,1.15,-.62,3.55,TEAL)]


SKIES=[["#74b9cf","#f9d2a6"],["#697c86","#c0a281"],["#8b7d75","#c2aa97"],
       ["#8ec1c7","#e3c095"],["#85868e","#acbaa8"],["#966e55","#d3bf99"],
       ["#708495","#bdc5c0"],["#d59c80","#f5d2a0"],["#c49c82","#dfb49c"],
       ["#5f738a","#c1a393"],["#495979","#d4937d"]]
