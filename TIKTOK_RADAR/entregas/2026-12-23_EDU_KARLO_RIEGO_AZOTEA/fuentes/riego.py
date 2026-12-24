"""Riego por espiral, jardín en la azotea de Karlo."""
from math import sin,cos,radians
from karlo_experiment import choreograph
from miga import place_host
description='Huerto en la azotea de una casa costera, con jardineras escalonadas de barro, barandilla de cobre, cometas y girasoles frente a tejados pastel.'
BLUE='#183756'; DARK='#271F39'; MINT='#21B1A1'; AQUA='#9EE4CE'; YELLOW='#FFBB37'; RED='#CB3455'; PINK='#ff7967'; TEA='#FADCA6'; IVORY='#FFF2DB'; WOOD='#C57938'; GRAIN='#934221'; METAL='#A4CBEB'; ICE='#CAF4FF'; STEEL='#466398'; SKIN='#CF8556'; SAND='#F7B27E'; HEAT='#FF702D'; COLD='#268CFF'
def solid(shape,p,s,c,r=(0,0,0),mat='paint'):
    return dict(shape=shape,pos=list(p),size=list(s),color=c,rot=list(r),material=mat)
def box(p,s,c,r=(0,0,0),mat='paint'):return solid('box',p,s,c,r,mat)
def ball(p,s,c,mat='paint',r=(0,0,0)):return solid('sphere',p,[s]*3 if isinstance(s,(int,float)) else s,c,r,mat)
def cyl(p,s,c,r=(0,0,0),mat='metal'):return solid('cylinder',p,s,c,r,mat)
def group(*children,p=(0,0,0),r=(0,0,0),scale=1):return dict(pos=list(p),rot=list(r),size=[scale]*3,children=list(children))
def key(n,*keys,field='pos'):
    n['keys']=[dict(t=t,**{field:list(pt)}) for t,pt in keys]
    return n
def cam(x,y,z,tx=0,ty=1.5,move='locked',tz=0):
    return dict(pos=[x,y,z],at=[tx,ty,tz],move=move,fov=37)
from math import pi, degrees, acos, atan2, asin, dist
LEAF='#519B3D'; LIME='#97CE40'; PETAL='#FFBF01'; BROWN='#683523'; OCEAN='#0096FD'; PIPE='#FB9951'; SKY='#73D6F8'; COPPER='#B14A32'; SOIL='#53352B'; GREEN='#027D60'; RUBY='#F72F47'; NAVY='#162944'
def roof(i):
    items=[box([0,-.3,0],[22,.48,16],'#F2C999',mat='stone'),box([0,.37,-3.83],[20,1.31,.48],'#E88969',mat='stone'),
        box([0,1,-3.83],[20,.18,.65],'#FBDAA8'),box([0,2.17,-3.8],[20,.11,.11],GRAIN),ball([1.82,6.21,-8.2],2.22,'#FFF395','signal')]
    for k,c in enumerate(['#CC6D58','#27999D','#FCA645','#488FAD','#E99762','#479D96','#FFC770']):
        x=(k-3)*2.27
        h=[3,5,3.2,1.7,4,2.7,4.8][k]
        items.extend([box([x,h/2,-7.1],[2.32,h,1.6],c),box([x,h,-7.1],[2.44,.17,1.72],TEA),box([x-.49,h-.65,-6.23],[.65,.83,.1],BLUE),box([x+.48,h-.65,-6.23],[.65,.83,.1],ICE)])
    items.extend([cyl([k*.84,1.65,-3.8],[.07,1.16,.07],GRAIN) for k in range(-6,7)])
    for k in [-1,1]:
        x=k*2.63
        items += [box([x,.31,-1.8],[1.9,.86,.94],COPPER),box([x,.72,-1.8],[2.05,.18,1.07],PINK)]
        for j in range(5):items.append(ball([x+.32*j-.63,1.13,-1.8],[.55,1.19,.54],LEAF if j%2 else GREEN,'paint',[0,0,24*(-1)**j]))
    kite=group(box([0,0,0],[.85,.85,.078],RUBY,[0,0,45]),box([0,0,.056],[.06,1.2,.07],IVORY),box([0,0,.065],[1.2,.046,.06],TEA),box([-.17,-1.05,0],[.024,1.1,.022],TEA,[0,0,-17]),p=[-1.84,5.62,-5.4])
    items.append(key(kite,(.39,[-1.57,5.99,-5.45]),(1,[-1.08,5.64,-5.33])))
    result=group(*items)
    result['scenery']='Azotea con macetones, cometa y ciudad costera'
    return result
def flower(x,y,z,q=1,angle=-16):
    petals=[ball([.43*cos(k*pi/6),.43*sin(k*pi/6),.01],[.54,.25,.126],PETAL if k%2 else '#FFAD0B','paint',[0,0,k*30]) for k in range(12)]
    disk=group(*petals,ball([0,0,.113],[.715,.715,.23],BROWN),*[ball([.19*cos(k*1.257),.19*sin(k*1.257),.217],.081,WOOD) for k in range(5)],p=[0,1.17,0],r=[0,0,0])
    return group(cyl([0,.55,0],[.1,1.21,.105],GREEN),ball([.22,.52,.012],[.59,.27,.15],LEAF,r=[0,0,28]),ball([-.199,.32,.03],[.541,.216,.144],LIME,r=[0,0,-32]),disk,p=[x,y,z],r=[0,0,angle],scale=q)
def pot(x,y,z,q=1):
    return group(cyl([0,.4,0],[1.06,.8,1.06],COPPER,mat='ceramic'),cyl([0,.736,0],[1.219,.216,1.219],PINK,mat='ceramic'),cyl([0,.861,0],[1.12,.045,1.12],SOIL),cyl([0,.426,0],[1.073,.093,1.073],TEA),p=[x,y,z],scale=q)
def bucket(x,y,z,q=1):
    return group(cyl([0,.36,0],[1.29,.75,1.29],MINT),cyl([0,.7,0],[1.418,.128,1.418],NAVY),cyl([0,.774,0],[1.324,.044,1.324],OCEAN,mat='water'),cyl([0,.05,0],[1.316,.1,1.316],BLUE),*[ball([k*.653,.6,0],.156,TEA) for k in [-1,1]],p=[x,y,z],scale=q)
def drop(x,y,z,q=1):
    return group(ball([0,0,0],[.38,.424,.368],OCEAN,'water'),ball([-.044,.066,.171],[.111,.119,.054],ICE,'signal'),p=[x,y,z],scale=q)
def bar(a,b,d,c,mat='paint'):
    l=dist(a,b)
    return cyl([(x+y)/2 for x,y in zip(a,b)],[d,l*1.11,d],c,[degrees(atan2(b[2]-a[2],b[1]-a[1])),0,-degrees(asin((b[0]-a[0])/l))],mat)
def rollcoils(a=0,b=4,r=.36,pitch=.76,d=.145,steps=16,c=IVORY):
    n=round((b-a)*steps)
    def pt(t):return [(t-2)*pitch,-r*cos(t*2*pi),-r*sin(t*2*pi)]
    return [bar(pt(a+j/steps),pt(a+(j+1)/steps),d,RUBY if a+j/steps<.155 else c) for j in range(n)]
def screw(x,y,z,q=1,tilt=26,phase=0,turns=0,t=1):
    inside=group(cyl([0,0,0],[.56,3.24,.56],PIPE,[0,0,-90]),*rollcoils(),
       cyl([1.748,0,0],[.21,.366,.21],BLUE,[0,0,-90]),box([1.918,.218,0],[.144,.636,.136],RUBY),cyl([2.094,.48,0],[.213,.478,.213],NAVY,[0,0,90]),r=[phase,0,0])
    if turns:inside['keys']=[dict(t=t,rot=[phase-360*turns,0,0],ease='linear')]
    return group(inside,p=[x,y,z],r=[0,0,tilt],scale=q)
def host(s,x,y,z,q,gesture='point',ry=9):
    s['host']=dict(pos=[x,y,z],size=[q]*3,rot=[0,ry,0],gesture=gesture,outfit=[
        box([0,.893,0],[.55,.416,.407],IVORY,mat='cloth'),box([0,.81,.207],[.478,.562,.056],STEEL,mat='cloth'),
        box([0,.732,.252],[.31,.214,.046],NAVY,mat='cloth'),ball([0,.747,.291],.094,PETAL),
        *[box([k*.177,1.066,.129],[.069,.305,.225],HEAT,mat='cloth') for k in [-1,1]]])
    place_host(s)
def sign(title,*choices):return dict(kind='choice',title=title,labels=list(choices),at=1)
def scene(i,b,w,n):
    def wrap(a,end,ref,extra,camera,anchor,action,fix,story,area,person=None,graphic=None,field='pos',stage='actuacion',response=None):
        key(a,(1,end),field=field)
        if response is not None:key(ref,(1,response))
        s=dict(strategy=story,location=area,sky=['#45BDEB','#FFF1B3'],lighting=dict(key='#FFF4D9',rim='#FFE6A3',fill='#D9F4FF',exposure=1.04),
               camera=camera,nodes=[a,ref,*extra,roof(i)],render_role=stage,
               demonstration=dict(mode='compare' if response is None else 'response',anchor=anchor,referenceIndex=1,cause=action,effect=fix))
        if graphic:s['graphic']=graphic
        if i in [3,7,10,16]:s['sound']=dict(cue='click',at=.5)
        choreograph(s,dict(nodeIndex=0,field=field,end=end),b,w[b["word_start_idx"]:b["word_end_idx"]+1],n)
        if person:host(s,*person)
        return s
    if i==1:
        return wrap(flower(.84,1.67,.16,1.07,-2),[18,0,23],pot(.84,.723,.16,1.07),
          [box([.86,.31,0],[1.73,.806,1.63],WOOD,mat='wood'),bucket(-.25,-.032,.91,.73)],cam(.28,2.56,12.3,0,1.91),'tiene sed',
          'El girasol inclina su corola','La maceta se queda sobre el cajón de la azotea',
          'Una ráfaga se lleva la cometa entre los tejados y el enorme girasol agacha la cabeza junto a Karlo. En el suelo asoma el balde.',
          'Huerto en la azotea entre los tejados de colores y la baranda de cobre',(-.99,-.03,0,2.07),sign('¿Cómo riegas sin alzar el balde?'),field='rot')
    if i==2:
        return wrap(drop(-.345,2.31,.342,.96),[-.345,.82,.342],bucket(-.411,0,.13,1.041),
         [box([.95,.863,-.18],[1.21,1.83,1.24],WOOD),pot(.96,1.75,-.15,.814),flower(.94,2.45,-.15,.68,24)],
         cam(-1.17,4.59,8.58,.02,1.76),'allá abajo','Una gota cae desde el borde de la jardinera','El balde recoge el agua un piso por debajo de la tierra',
         'Picado entre dos niveles de cultivo. La caída de la última gota revela el desnivel que separa la maceta del agua.',
         'Peldaño inferior de la tarima del huerto',stage='explicacion')
    if i==3:
        return wrap(screw(-.22,1.88,0,.84,-7,23),[0,0,28],box([-.61,1.029,-.26],[2.58,.152,1.03],WOOD,mat='wood'),
          [box([-.63,.468,-.31],[.58,1.03,.74],COPPER),box([-.56,1.157,-.27],[.375,.192,.55],NAVY)],
          cam(.524,2.567,10.773,0,1.821),'enrollada en','El tubo de color naranja se endereza con su espiral blanca','El soporte de madera indica la horizontal',
          'El tubo pivota sobre un caballete y perfila cuatro vueltas en el cielo. El extremo rojo queda al lado izquierdo.',
          'Caballete para enrollar las mangueras',field='rot',graphic=sign('Una vuelta, otra vuelta…'))
    if i==4:
        return wrap(group(cyl([0,0,0],[1.08,.188,1.08],PIPE,[90,0,0]),box([0,.366,.143],[.193,.93,.157],RUBY),ball([0,.78,.277],.342,BLUE),p=[.81,2.39,.196],r=[0,0,-31]),[0,0,37],bucket(.85,.089,.082,1.07),
          [box([.85,1.58,-.26],[.263,1.83,.234],STEEL)],cam(-.97,2.384,11.66,0,1.92),'hago girar','Karlo coloca la manivela para iniciar la prueba','El balde sigue lleno debajo de la rueda',
          'A ras del eje se ve el mango deslizándose a su posición inicial. Karlo se gira hacia el espectador y da tiempo a elegir antes de bombear.',
          'Costado frontal de la bomba al lado del jardinero',(-.925,-.012,-.22,1.93),sign('Haz tu apuesta','Sube','Se queda'),field='rot')
    if i==5:
        # Mirada casi axial en el extremo inferior, el rojo cruza la lámina.
        rim=group(*[bar([1.17*cos(k*pi/15),1.17*sin(k*pi/15),-.048*k],[1.17*cos((k+1)*pi/15),1.17*sin((k+1)*pi/15),-.048*(k+1)],.349,RUBY if k<4 else IVORY) for k in range(30)],cyl([1.17,0,.037],[.279,.068,.279],NAVY,[90,0,0]),p=[0,2.31,0],r=[0,0,31])
        return wrap(rim,[0,0,-67],box([0,1.12,.01],[3.22,.47,1.97],OCEAN,mat='water'),
            [cyl([0,2.31,-.82],[1.839,1.65,1.839],PIPE,[90,0,0]),box([0,.451,.25],[3.44,.983,1.95],MINT),box([0,.97,1.21],[3.58,.199,.19],NAVY)],
            cam(.924,2.399,10.029,0,1.991),'Entra en el','La punta roja barre la mitad de la rueda hasta entrar en el agua','La superficie azul del depósito conserva el nivel',
            'El espectador mira de frente el orificio en el canto rojo que se sumerge por primera vez. El agua corta el círculo por abajo.',
            'Boca de la manguera al ras del balde',field='rot',stage='explicacion',graphic=sign('Fíjate en la punta roja'))
    if i==6:
        edge=group(cyl([0,.53,0],[.537,1.059,.537],RUBY,[0,0,0]),cyl([0,1.02,0],[.624,.19,.624],RED),cyl([0,1.127,0],[.439,.058,.439],NAVY),p=[.818,.957,0],r=[0,0,-35])
        return wrap(edge,[.214,2.479,0],box([0,.787,0],[3.641,.67,1.72],OCEAN,mat='water'),
           [box([0,.185,.41],[3.72,.563,1.085],MINT),box([0,.502,.992],[3.79,.19,.111],NAVY),key(drop(.69,1.086,.342,.76),(.38,[.274,1.881,.299]),(.69,[.116,2.31,.315]),(1,[-.346,2.164,.353])),
            group(*[bar([-.3-1.32*cos(k*pi/18),2.853-1.32*sin(k*pi/18),-.138],[-.3-1.32*cos((k+1)*pi/18),2.853-1.32*sin((k+1)*pi/18),-.138],.355,IVORY) for k in range(-5,17)])],
           cam(.92,3.787,9.974,0,1.922),'vuelve a salir','El borde rojo vuelve a asomar y deja una porción azul en el interior','Debajo queda el nivel del depósito',
           'Un corte lateral ampliado separa una gota azul del resto del balde y permite seguirla hacia el primer recodo mientras la boca vuelve a tomar aire.',
           'Corte ampliado en la entrada curvada de la manguera',stage='explicacion')
    if i==7:
        crank=group(box([0,.541,0],[.211,1.241,.176],RUBY),cyl([0,1.142,.348],[.317,.861,.317],NAVY,[90,0,0]),
          ball([0,1.143,.653],[.588,.591,.526],SKIN,'skin'),*[ball([j*.15,1.256,.845],[.159,.407,.184],SAND,'skin') for j in [-1,0,1]],
          cyl([0,0,.116],[.476,.376,.476],TEA,[90,0,0]),p=[-.024,2.059,.296],r=[0,0,52])
        crank['curve']='linear'
        return wrap(crank,[0,0,-661],cyl([-.024,2.059,0],[2.173,.29,2.173],PIPE,[90,0,0]),
          [box([0,1.06,-.331],[.549,2.243,.516],BLUE),box([0,.137,-.364],[2.441,.323,.964],GREEN),cyl([-.024,2.059,.157],[1.716,.146,1.716],YELLOW,[90,0,0]),key(drop(-1.18,.877,.16,1.16),(.57,[-1.18,.877,.16]),(.86,[-.652,1.047,.43]),(1,[-.652,.971,.44]))],
          cam(3.96,3.83,9.41,-.067,2.066),'gota azul','La mano impulsa el pomo de la manivela durante dos revoluciones','La tapa circular naranja marca el centro del giro',
          'La mano de Karlo rodea el pomo oscuro. El anteplano enseña la trayectoria circular completa y al terminar la segunda vuelta entra el testigo azul por abajo.',
          'Cojinete superior del tambor anaranjado',field='rot')
    if i==8:
        # El mínimo local de la hélice gana un paso por revolución.
        ss=screw(-.186,2.047,.06,.954,28,0,3,.747)
        def xy(u):return [-.186+.954*(u*cos(radians(28))+.36*sin(radians(28))),2.047+.954*(u*sin(radians(28))-.36*cos(radians(28))),.173]
        a=drop(*xy(-1.52),.89)
        a['curve']='linear'
        r=wrap(a,xy(.76),bucket(-1.201,.023,.121,.839),[ss,box([1.138,1.183,-.211],[.313,2.423,.524],COPPER),box([1.193,2.18,-.321],[.897,.215,.684],WOOD)],
          cam(.421,2.29,11.21,0,1.91),'por la espiral','La primera porción de agua sube tres pasos de la hélice','El balde de partida queda abajo a la izquierda',
          'Perfil entero de la bomba. Mientras gira el tubo, un punto de agua recorre tres mínimos sucesivos en diagonal. Una traza sigue el ascenso desde el balde.',
          'Perfil desde la calle de macetas',stage='explicacion',graphic=dict(kind='track',title='¡Hacia arriba!'))
        ss['children'][0]['keys'][0]['t']=a['keys'][0]['t']
        return r
    if i==9:
        water=drop(-.457,3.226,.305,1.22)
        water['curve']='fall'
        plant=flower(.548,1.289,.007,1.123,21)
        extra=[pot(.021,.129,.033,1.303),bar([-1.499,3.054,0],[-.652,3.674,0],.314,IVORY),bar([-.672,3.67,0],[-.452,3.388,0],.343,IVORY)]
        for j in range(3):
            t=.138+j*.159
            extra.append(key(drop(-.467,3.369,.074,.543),(t,[-.467,3.369,.074]),(t+.386,[-.412,1.394,.094]),(.999,[-.411,1.237,.078])))
        r=wrap(water,[-.447,1.36,.305],plant,extra,cam(-.32,3.634,9.34,.006,2.009),'primer chorrito','La primera gota cae de la salida de la manguera','El tallo vuelve a erguirse con la llegada del agua',
          'Gotas escalonadas caen en la tierra junto al tallo. La flor recobra el porte y mira de frente como agradecimiento.',
          'Interior de la maceta alta, al final del conducto',response=[.762,1.289,.007])
        for k in plant['keys']:
            k['rot']=[0,0,21 if k['ease']=='hold' else 0]
            k['pos']=list(plant['pos'])
        return r
    if i==10:
        mini=screw(.762,1.616,.124,.553,64,0,1)
        return wrap(mini,[0,0,24],cyl([.736,.476,.034],[1.526,.296,1.526],NAVY),
          [cyl([.736,.234,.034],[1.346,.341,1.346],WOOD),box([.767,.946,.007],[.139,.789,.195],STEEL)],cam(.298,2.54,11.89,0,1.76),
          'tornillo de Arquímedes','La miniatura bascula hasta mostrar la espiral entera','Un pedestal oscuro sostiene la réplica junto a Karlo',
          'De vuelta con Karlo aparece una reproducción en miniatura sobre una peana redonda. Se abre como una navaja para presentar al inventor.',
          'Peana de inventos del jardín',(-.981,-.032,.026,1.873),sign('Tornillo de Arquímedes'),field='rot')
    if i==11:
        # Aíslamos la segunda vuelta con un cuello dorado que se eleva del soporte.
        collar=group(*[bar([1.06*cos(k*pi/19),1.06*sin(k*pi/19),0],[1.06*cos((k+1)*pi/19),1.06*sin((k+1)*pi/19),0],.137,YELLOW) for k in range(19,38)],p=[.02,1.495,.986])
        return wrap(collar,[.02,2.332,.986],group(*rollcoils(1.5,2.5,r=.917,pitch=.81,d=.235,steps=28),p=[0,2.336,0],r=[0,79,0]),
            [cyl([0,2.336,-.992],[1.305,1.267,1.305],PIPE,[90,0,0]),box([0,2,-1.89],[3.162,3.692,.21],BLUE),box([0,.25,-.66],[2.81,.433,1.41],GRAIN)],
            cam(-.448,2.94,9.677,0,1.966),'una sola curva','Un arco amarillo enmarca la parte inferior de una vuelta','El recodo de la manguera se distingue contra el soporte azul',
            'Una horquilla dorada emerge del soporte para aislar solo la mitad inferior de un bucle visto en escorzo.',
            'Soporte de inspección al pie del enrollador',stage='explicacion',graphic=sign('Una sola curva'))
    if i==12:
        def hammock(t):return [2.848*(t-.5),1.451+3.909*(t-.5)**2,.214]
        sling=[bar(hammock(j/16),hammock((j+1)/16),.164,YELLOW if j%2 else HEAT,'cloth') for j in range(16)]
        for j in range(15):
            x,y,z=hammock((j+.5)/15)
            sling.append(box([x,y,z],[.255,.089,.861],TEA if j%2 else HEAT,[0,0,degrees(atan2(x*.99,1))],'cloth'))
        hammock_posts=group(*[cyl([k*1.447,1.388,.012],[.16,2.849,.16],GRAIN,mat='wood') for k in [-1,1]],*[ball([j*1.447,2.838,.012],.274,IVORY) for j in [-1,1]])
        return wrap(group(*sling,p=[0,0,0],r=[15,0,0]),[-9,0,0],hammock_posts,
          [box([0,.157,0],[3.31,.31,1.022],COPPER),box([0,.308,.022],[3.46,.102,1.15],PINK),*[ball([j*1.444,2.462,.121],.262,RUBY) for j in [-1,1]]],
          cam(1.915,4.106,10.435,0,1.621),'como una hamaca','El asiento de rayas se mece entre sus dos cuerdas','Los extremos altos se sujetan a dos estacas',
          'Una hamaca de rayas se balancea entre los tutores de los tomates. Los dos nudos rojos quedan por encima de la panza de tela.',
          'Dos tutores del huerto de tomates en la azotea',field='rot',graphic=sign('Dos extremos altos'))
    if i==13:
        def valley(k):return [1.34*sin(k*pi/28),2.38-1.34*cos(k*pi/28),0]
        pipe=group(*[bar(valley(k),valley(k+1),.38,IVORY) for k in range(-14,14)],bar([-1.34,2.347,0],[-1.34,3.11,0],.38,IVORY),bar([1.34,2.347,0],[1.34,3.11,0],.38,IVORY))
        a=drop(-.625,2.86,.253,1.057)
        a['curve']='fall'
        return wrap(a,[0,1.204,.282],pipe,[box([0,2.05,-.667],[3.68,3.45,.21],GREEN),key(ball([0,1.131,.229],[.295,.187,.124],OCEAN,'water'),(.4,[.295,.187,.124]),(.92,[1.141,.162,.124]),field='size')],
          cam(.185,2.61,9.943,0,1.963),'al fondo','La gota azul se precipita al punto bajo del corte abierto','Los laterales blancos impiden que el agua escape',
          'Se abre longitudinalmente el plástico sobre un panel verde. Una gota cae en el valle en forma de U y se junta con la que ya está en el fondo.',
          'Corte transparente de la curva frente al panel de jardinería',stage='explicacion')
    if i==14:
        def pt(j):return [j*.092,2.13+.407*.092*j-.428*cos((j+6)*pi/9),.015]
        def wave():return [bar(pt(j),pt(j+1),.137,IVORY) for j in range(-26,24)]
        trough=key(group(*wave()),(.754,[1.656,.674,0]))
        a=group(box([0,.242,.068],[.125,.42,.135],RUBY),box([-.104,.116,.067],[.117,.312,.133],RUBY,[0,0,44]),box([.105,.116,.066],[.117,.312,.133],RUBY,[0,0,-44]),p=[-.61,1.629,.141])
        a['curve']='linear'
        r=wrap(a,[1.046,2.303,.141],group(*[box([-.78+.56*k,.905+.224*k,0],[.49,.119,.19],YELLOW) for k in range(4)]),
            [trough,box([0,2.022,-.432],[6.81,3.29,.245],BLUE),box([0,3.686,-.432],[6.9,.08,.31],TEA),box([0,.395,-.432],[6.9,.08,.31],TEA),
             key(group(box([0,.22,0],[.084,.51,.132],RED),ball([0,.49,.098],.217,TEA),p=[-.934,3.061,.06]),(.9,[0,0,-360]),field='rot')],
          cam(.204,2.461,10.79,0,2.038),'avanza cuesta arriba','La flecha roja sigue la parte baja de la curva al girar','Cuatro peldaños permiten leer el desnivel recorrido',
          'La espiral se representa de perfil sobre una tablilla. Una flecha acompaña el valle de la onda blanca sobre una regla de peldaños fijos mientras se da un giro.',
          'Tablilla de niveles de las jardineras',stage='explicacion',graphic=sign('Sigue el fondo de la curva'))
        trough['keys'][0].update(t=a['keys'][0]['t'],ease='linear')
        return r
    if i==15:
        # Ventanas de corte que descubren el líquido separado por aire.
        t=group(*[group(*rollcoils(1.5,2.5,r=.584,pitch=.227,d=.181,steps=22),p=[-.67+j*.718,1.38+.716*j,0],r=[0,68,0]) for j in range(3)])
        beads=group(*[drop(-.69+.715*j,.81+.716*j,.169,.769) for j in range(3)],p=[.026,.018,0])
        return wrap(beads,[.175,.254,0],t,
          [bar([-.85,1.271,-.329],[.938,3.084,-.329],.487,PIPE),box([.105,.213,-.187],[2.4,.321,.825],MINT)],
          cam(1.996,3.11,9.47,0,2.045),'de vuelta en','Tres bolsitas de agua avanzan juntas','La parte inferior de cada una de las tres vueltas se distingue en el corte',
          'Desde la cara de salida vemos tres bolsillos azules separados por aire en anillos escalonados. Las tres porciones se mueven juntas.',
          'Vista oblicua entre las espiras abiertas hacia el cielo',stage='explicacion',graphic=sign('Una porción en cada vuelta'))
    if i==16:
        forearm=group(cyl([.396,0,0],[.313,.838,.313],SKIN,[0,0,-90],mat='skin'),
          ball([.862,0,0],[.52,.386,.415],SKIN,'skin'),*[ball([.987,j*.102,.114],[.264,.126,.24],SAND,'skin') for j in (-1,0,1)],
          cyl([.58,0,0],[.341,.121,.341],GREEN,[0,0,-90],mat='cloth'),p=[.342,1.409,.951],r=[0,0,-17])
        dial=group(cyl([0,0,0],[2.129,.21,2.129],PIPE,[90,0,0]),cyl([0,0,.12],[1.866,.131,1.866],TEA,[90,0,0]),p=[.351,1.418,.258])
        lever=key(group(box([.467,0,0],[1.051,.161,.174],RUBY),cyl([.904,0,.251],[.143,.711,.143],NAVY,[90,0,0]),p=[.342,1.409,.495],r=[0,0,-17]),(.696,[0,0,77]),field='rot')
        r=wrap(forearm,[0,0,77],dial,[lever,box([.34,.596,.17],[.533,1.11,.34],BLUE)],
           cam(.989,2.636,11.863,0,1.949),'Mi brazo','El brazo con pulsera hace fuerza en el mango','La tapa naranja sirve de referencia para el giro',
           'Karlo pregunta de dónde sale la energía. En primer término se ve el esfuerzo del antebrazo al empujar la manivela hacia la parte superior de la rueda.',
           'Frente a la manivela de la bomba',(-.903,.063,-.611,2.092,'point',16),field='rot')
        lever['keys'][0].update(t=forearm['keys'][0]['t'],ease='smooth')
        return r
    if i==17:
        pivot=group(screw(1.33,0,0,.874,0,0),p=[-1.031,.954,.021],r=[0,0,23])
        return wrap(pivot,[0,0,64],bucket(-1.044,.043,0,1.066),[box([1.058,.86,-.49],[.826,1.818,.67],GRAIN),pot(1.074,1.753,-.49,.788),flower(1.113,2.446,-.49,.659,0)],
          cam(-.19,2.327,11.768,0,2.048),'más este extremo','La salida se eleva para poner la bomba casi de pie','La punta inferior se mantiene dentro del mismo balde',
          'Desde la esquina de la tarima se eleva únicamente el lado de la manivela. El punto de giro permanece en el borde rojo del balde.',
          'Pivote junto a la jardinera elevada',field='rot',stage='explicacion',graphic=sign('Ahora, más inclinada'))
    if i==18:
        pointer=group(box([0,.293,0],[.136,.62,.144],PETAL),ball([0,.647,0],.278,RUBY),p=[.722,2.14,.552],r=[0,0,41])
        meter=group(*[box([.887*sin(k*.242),.887*cos(k*.242),0],[.057,.191,.135],IVORY,[0,0,-degrees(k*.242)]) for k in range(-4,5)],
            cyl([0,0,-.13],[2.014,.233,2.014],BLUE,[90,0,0]),p=[.722,2.14,.292])
        return wrap(pointer,[0,0,-47],meter,[bucket(.771,.108,.21,1.014),box([.71,1.018,.015],[.292,.583,.27],COPPER),
          key(drop(.836,.977,.192,.78),(.55,[.817,1.116,.184]),(.823,[.842,1.024,.172]),(1,[.821,.971,.147]))],
          cam(-.122,2.274,12.25,.02,1.98),'o se devolverá','La aguja oscila entre los dos topes de inclinación','El disco graduado conserva las dos opciones para elegir',
          'Un inclinómetro junto al balde marca el nuevo ángulo. Karlo abre la mano y espera mirando al espectador ante los dos posibles destinos del agua.',
          'Medidor de inclinación de la azotea, junto a la barandilla',(-.972,.031,-.083,1.988,'point',5),sign('¿Qué haría el agua?','Sube','Vuelve al balde'),field='rot')
