"""La paradoja de Simpson en el polideportivo de Karlo."""
from math import sin,cos,radians
from karlo_experiment import choreograph
from miga import place_host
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
description='Polideportivo escolar con cancha de arce, líneas de tiro, tableros rojos, gradas en azul petróleo y grandes ventanales al atardecer.'
treatment='Una pelota naranja hace de guía por la cancha. En el marcador se juntan diez fichas y luego se vuelve a las líneas de tiro para descubrir qué oculta el resultado. Un reto reparte turnos iguales.'
INK='#102441'; DARK='#10243B'; SLATE='#315982'; TEAL='#136975'; CREAM='#FFF4D6'; A='#FFBF29'; L='#30E0CA'; R='#F03745'; WHITE='#FAFDFF'; ORANGE='#FF7421'; FLOOR='#EAAA57'; GLASS='#FFC26B'; PLUM='#5E3B73'; BLUE='#246DAE'; RUST='#C95737'
card=dict(subject='El balón naranja con costuras oscuras que guía el juego',reference='Líneas de tiro y estrellas de acierto del marcador del gimnasio',pieces=[dict(shape='sphere',size=[.58]*3,name='Balón naranja de la cancha',color=ORANGE,count=1)])
def tor(p,s,c,r=(0,0,0)):return solid('torus',p,s,c,r)
def spin(obj,angle=245):
    obj['keys']=[dict(t=1,rot=[-14,23,angle],ease='linear')]
    return obj
def basket(x,y,z,move=True):
    leather=ball([0,0,0],.58,ORANGE,'rubber')
    seams=group(*[tor([0,0,0],[.6,.142,.6],INK,rt) for rt in [(0,0,0),(0,0,90),(0,0,54),(0,0,-54)]],r=[-14,23,16])
    if move:spin(seams,-250)
    return group(leather,seams,p=[x,y,z])
def hoop(x,y,z,q=1,pole=True):
    net=[cyl([.405*cos(k*pi/4),-.28,.405*sin(k*pi/4)],[.038,.58,.038],WHITE,[9*sin(k*pi/4),0,-9*cos(k*pi/4)]) for k in range(8)]
    items=[box([0,.51,-.75],[1.998,1.391,.115],INK),box([0,.51,-.658],[1.88,1.263,.08],CREAM),
        box([0,.35,-.6],[.954,.747,.042],R),box([0,.35,-.565],[.821,.621,.043],CREAM),
        box([0,0,-.587],[.248,.149,.23],R),tor([0,0,0],[1.36,.49,1.36],R),*net,tor([0,-.55,0],[.78,.117,.78],CREAM)]
    if pole:items += [box([0,-1.05,-.911],[.209,3.1,.228],INK),box([0,-2.14,-.92],[.544,1.05,.543],BLUE)]
    return group(*items,p=[x,y,z],scale=q)
def gym(variant=0):
    a=[box([0,-.158,0],[30,.3,25],FLOOR,mat='wood'),
      box([0,3.56,-6.93],[27,9.95,.34],INK),box([0,5.03,-6.6],[24,3.7,.21],GLASS),box([0,5.04,-6.42],[24,.124,.086],RUST),
      box([0,7.1,-6.5],[24,.24,.21],TEAL),box([0,6.67,-6.3],[24,.083,.07],WHITE)]
    for j in range(-3,4):
        x=j*1.68
        a += [box([x,5.05,-6.41],[.104,3.83,.17],INK),box([x+.57,4.24,-6.34],[.367,2.312,.04],'#FFD588',[0,0,-18])]
    for k,tone in enumerate([TEAL,SLATE,BLUE]):
        a += [box([0,.25+k*.51,-4.32-k*.635],[19,.57,1.2],tone),
         box([0,.487+k*.51,-3.7-k*.635],[18,.076,.116],CREAM)]
        for j in range(-2,3):
            a+=[box([j*1.1+.34*k,.603+.51*k,-4.087-k*.635],[.925,.163,.58],[R,BLUE,TEAL,INK][(j+2*k)%4])]
    a += [box([0,.002,z],[8,.017,.081],CREAM) for z in (-2.1,.38,3.19)]
    a += [box([x,.001,.42],[.079,.016,5.37],CREAM) for x in (-1.96,1.96)]
    a += [box([0,.0,5.9],[18,.02,.136],RUST)]
    for j in (-1,1):
        a += [box([j*3.87,2.57,-4.9],[.95,1.788,.128],A if j<0 else L),box([j*3.87,2.71,-4.8],[.55,.284,.079],INK),
          box([j*3.87,3.87,-4.9],[.05,1.018,.06],INK)]
    # Una banderola en movimiento da profundidad a la grada sin estorbar al marcador.
    ribbon=group(box([0,0,0],[.65,1.53,.06],R),box([0,-.48,.052],[.67,.131,.072],CREAM),p=[-1.914,3.595,-5.995])
    a.append(key(ribbon,(.45,[0,-14,-7]),(1,[0,2,6]),field='rot'))
    h=group(*a);h['scenery']='Grada, ventanales y líneas de la cancha de arce'
    return h
def star():
    items=[cyl([0,0,.109],[.264,.052,.264],WHITE,[90,0,0],mat='signal')]
    for k in range(5):
        a=2*pi*k/5
        items.append(solid('cone',[-.156*sin(a),.156*cos(a),.112],[.196,.238,.062],WHITE,[0,0,72*k],'signal'))
    return group(*items)
def tile(x,y,z,c=A,hit=True,q=1):
    shapes=[cyl([0,0,0],[.78,.13,.78],c,[90,0,0],mat='paint'),cyl([0,0,.06],[.626,.063,.626],INK,[90,0,0],mat='paint')]
    if hit is True:shapes.append(star())
    if hit is False:shapes += [box([0,0,.108],[.41,.095,.067],R,[0,0,angle]) for angle in (-45,45)]
    if hit is None:shapes.append(ball([0,0,.112],.142,c))
    return group(*shapes,p=[x,y,z],scale=q)
def line(c,flags,x,y,z,dx=.69,q=.785):
    return group(*[tile(dx*(k-(len(flags)-1)/2),0,0,c,f,q) for k,f in enumerate(flags)],p=[x,y,z])
def board(x,y,z,width,height,tone=INK):
    return group(box([0,0,0],[width,height,.14],tone),box([0,.5*height,0],[width+.09,.072,.19],CREAM),
        box([0,-.5*height,0],[width+.08,.072,.19],SLATE),
        *[box([j*(width*.5-.18),-.5*height-.62,-.043],[.12,1.291,.105],INK) for j in [-1,1]],p=[x,y,z])
def stripe(x,y,z,width,tone=WHITE):
    return group(box([0,0,0],[width,.06,.175],tone),*[box([j*width*.49,.014,0],[.08,.08,.36],tone) for j in [-1,1]],p=[x,y,z])
def coach(s,x,y,z,q,gesture='point',angle=7):
    pose=dict(pos=[x,y,z],rot=[0,angle,0],size=[q]*3,gesture=gesture,outfit=[
        box([0,.845,0],[.557,.553,.404],BLUE,mat='cloth'),box([0,.67,.21],[.562,.068,.045],A),
        box([0,1.024,.214],[.39,.063,.039],CREAM),box([0,.864,.226],[.148,.164,.04],A),
        box([0,.863,.25],[.073,.082,.03],BLUE)])
    s['host']=pose;place_host(s)
def label(title,*labels,kind="choice",at=None):
    r=dict(title=title,kind=kind,labels=list(labels))
    if at!=None:r['at']=at
    return r
def scene(i,b,w,n):
    def wrap(a,end,ref,extra,camera,anchor,action,fix,story,area,graphic,person=None,field='pos',stage=None):
        key(a,(1,end),field=field)
        s=dict(strategy=story,location=area,sky=['#292756','#ECA06B'],lighting=dict(key='#FFF2DA',rim='#FFD0C0',fill='#DBF4FF',exposure=1.045),camera=camera,nodes=[a,ref,*extra,gym(i)],
            render_role=stage or ('actuacion' if i in (1,2,3,6,7,8,10,12,14,16,18,20) else 'explicacion'),
            demonstration=dict(mode='compare',anchor=anchor,referenceIndex=1,cause=action,effect=fix),graphic=graphic)
        if i in (4,5,6,8,9,15,18):s['sound']=dict(cue='click',at=.5)
        if i in (7,17):s['sound']=dict(cue='paper',at=.5)
        choreograph(s,dict(nodeIndex=0,field=field,end=end),b,w[b["word_start_idx"]:b["word_end_idx"]+1],n)
        if person:coach(s,*person)
        return s
    if i==1:
        rack=group(board(.92,1.38,0,2.05,1.28),line(A,[None]*5,.92,1.661,.139,.375,.406),line(L,[None]*5,.92,1.11,.139,.375,.406))
        return wrap(basket(.058,2.85,.47),[.91,2.337,.47],rack,
         [hoop(.913,3.007,-1.43,.802),stripe(.91,.726,.074,2.144,BLUE)],cam(-.464,2.72,12.47,.04,1.77),
          'cinco veces','Balón naranja pasa al centro del contador','Dos hileras de cinco fichas bajo la canasta',
          'En la cancha iluminada, Karlo presenta el balón del partido sobre el casillero con cinco intentos de cada jugador. Se distinguen la red, el suelo de arce y las gradas.',
          'Bajo el tablero en el gimnasio de la escuela',label('Cinco tiros por persona','Ana','Leo'),(-.98,.01,.008,1.87,'point',7))
    if i==2:
        rail=group(stripe(0,.09,-.968,2.76,WHITE),stripe(0,.09,1.181,2.76,WHITE),
           *[group(tile(-.913,.462,z,A,True,.865),box([-.912,.22,z-.077],[.123,.481,.08],INK)) for z in [-.958,1.181]])
        return wrap(basket(.372,.32,-.957),[.372,.32,1.134],rail,
         [hoop(.2,1.66,-2.264,.64),box([0,.023,.083],[.066,.017,2.19],INK)],
         cam(1.43,6.06,8.02,0,.591),'de lejos','El balón recorre la separación entre las líneas','Una señal amarilla de Ana permanece en cada marca',
         'Picado sobre las dos líneas del parqué. La pelota rueda desde la marca de cerca a la de lejos, ambas señaladas con la ficha dorada de Ana.',
         'Carril de tiros cortos y largos',label('Ana falló menos seguido','De cerca','De lejos'))
    if i==3:
        flags=group(*[group(box([0,.57,0],[.072,1.376,.076],INK),box([.191,1.059,0],[.51,.452,.096],c),p=[x,.84,-.05]) for x,c in [(-1.25,A),(.439,L)]])
        return wrap(basket(-.89,1.251,.283),[.83,1.251,.283],flags,
         [box([0,.865,.161],[2.891,.168,.779],SLATE),*[box([x,.401,.087],[.128,.853,.476],INK) for x in [-1.212,1.212]],hoop(0,2.713,-2.22,.756)],
          cam(.476,2.013,9.49,.037,1.651),'en total','La pelota recorre el banco del árbitro entre las dos banderas','Los colores de Ana y Leo señalan las dos opciones',
          'La mirada se sitúa al nivel de un banquillo con dos banderines. El balón recorre el canto del asiento mientras se elige un nombre, con el marcador todavía oculto.',
          'Banquillo de los dos equipos',label('¿Más canastas?','Ana','Leo'))
    if i==4:
        token=tile(.492,1.776,0,A,True,1.63);token['rot']=[0,-156,0]
        return wrap(token,[0,0,0],basket(-.64,1.714,.045),[board(0,1.701,-.224,2.765,1.991),stripe(-.63,1.379,.091,.768,BLUE),
          tile(-.638,2.282,.023,L,False,.524)],cam(-.317,2.083,8.855,0,1.612),'una estrella',
          'El reverso de una ficha amarilla gira y revela una estrella blanca','La pelota naranja ocupa la otra mitad del casillero de anotación',
          'La cámara entra en el tarjetero del anotador. Junto al balón, una gran ficha gira sobre su eje y enseña la estrella de canasta. Una cruz pequeña muestra el fallo.',
          'Detalle del tarjetero junto a la mesa del anotador',label('Una ficha por tiro','★  Acierto','×  Fallo'),field='rot')
    if i==5:
        top=line(A,[None]*5,0,2.921,.19,.581,.612);key(top,(.382,[0,2.297,.19]))
        bottom=line(L,[None]*5,0,.901,.19,.581,.612)
        return wrap(bottom,[0,1.552,.19],basket(0,3.464,.07),[top,board(0,1.977,-.043,3.302,2.711),stripe(0,1.916,.01,3.21,WHITE)],
         cam(.556,2.931,10.97,0,2.091),'Leo abajo','La fila turquesa encaja debajo de la amarilla','El balón marca la parte superior del clasificador',
         'En la mesa de control las filas llegan por lados opuestos y se enganchan en el riel central. Los diez discos están boca abajo para contar juntos.',
         'Carril vertical de las fichas bajo el balón',label('Dos filas','Ana arriba','Leo abajo'))
    if i==6:
        # Las dos filas se vuelven hacia la cámara antes del gesto del entrenador.
        result=group(line(A,[True,True,False,False,False],0,.319,.038,.486,.54),
                     line(L,[True,True,True,False,False],0,-.319,.038,.486,.54),
                     box([0,0,-.083],[2.603,1.415,.131],INK),p=[.742,1.687,.337],r=[-109,0,0])
        s=wrap(result,[0,0,0],basket(.742,2.826,.021),[stripe(.74,.826,.116,2.631,TEAL),box([.747,.36,.061],[1.18,.811,.522],BLUE),
               box([1.761,2.218,-2.643],[.116,4.52,.111],TEAL)],
          cam(-.376,2.627,12.674,0,1.764),'tres canastas','El marcador abatible revela tres estrellas turquesa y dos amarillas','El balón cuelga sobre el tablero mientras se leen las dos filas',
          'Se abre la tapa articulada con el resultado completo. Dos estrellas arriba y tres abajo. A la izquierda, Karlo reacciona cuando ya se pueden comparar las fichas.',
          'Marcador abatible de la cancha',label('¡Gana Leo!','Ana  2 de 5','Leo  3 de 5',kind='reading'),(-1.27,.0,-.11,1.71,'react',8),field='rot')
        s['graphic']['title']='Canastas totales'
        return s
    if i==7:
        # Repartir por distancia sin cambiar el número de aciertos.
        near=group(tile(0,.349,0,A,True,.587),line(L,[True,True,True,False],0,-.32,0,.339,.384),
          box([0,0,-.124],[1.50,1.507,.173],TEAL),p=[-.691,1.605,.094])
        far=group(line(A,[True,False,False,False],0,.349,0,.339,.384),tile(0,-.32,0,L,False,.587),
          box([0,0,-.126],[1.501,1.507,.173],INK),p=[.829,1.605,.094])
        key(far,(.92,[1.03,1.405,-.173]))
        return wrap(near,[-.988,2.115,.321],basket(.09,.611,.447),
         [far,box([.14,.24,.331],[3.825,.156,.94],FLOOR),hoop(-.18,2.955,-2.31,.681)],cam(1.214,2.565,11.86,0,1.769),
          'separar los tiros','Se aparta la bandeja del tiro cercano','El balón queda en la mesa entre ambos registros',
          'El archivador se parte en diagonal. Las fichas de tiro corto suben juntas a la izquierda y las del largo se deslizan a la derecha.',
          'Bandejas de repetición al lado de la pista',label('Separamos por distancia','Cerca','Lejos'))
    if i==8:
        b1=basket(.017,2.936,.048);b1['curve']='fall'
        badge=tile(-.972,1.48,-.02,A,True,.873)
        badge['rot']=[-100,0,0];key(badge,(.52,[-100,0,0]),(.9,[0,0,0]),field='rot')
        return wrap(b1,[.017,.921,.048],hoop(.017,1.957,.048,1.095),[badge,box([-.97,.751,-.136],[.11,1.493,.118],TEAL),stripe(.03,.035,.944,2.51,A)],
         cam(-.54,2.561,9.62,0,1.728),'y encestó','El balón atraviesa el centro del aro y sale por debajo de la red','Tablero y aro se mantienen fijos en la repetición de Ana',
          'Desde debajo del tablero seguimos en cámara lenta la primera canasta. La única ficha de Ana se enciende junto a la red.',
          'Debajo de la canasta del tiro cercano',label('Ana de cerca','1 de 1',kind='reading'))
    if i==9:
        tile4=tile(1.127,2.013,.144,L,False,.855)
        return wrap(tile4,[1.127,1.027,.144],basket(-1.083,1.02,.134),[line(L,[True]*3,-.382,2.013,.144,.756,.843),board(0,1.552,-.151,3.3,1.95),
            stripe(-.393,1.614,.04,2.23,L),stripe(-1.108,.68,.102,.762,TEAL)],
            cam(-.38,2.378,10.239,0,1.538),'se le escapó','La cuarta ficha de Leo, con una cruz, cae al cajetín de abajo','Tres aciertos quedan en el riel superior sobre la pelota',
            'Una compuerta suelta el cuarto disco turquesa. El fallo cae y deja las tres estrellas enganchadas arriba.',
            'Cajetín de los intentos de Leo',label('Leo de cerca','3 de 4',kind='reading'))
    if i==10:
        success=group(box([-.007,0,.005],[2.45,.359,.122],A),*[box([k*.598,0,.082],[.025,.37,.038],WHITE) for k in (-1,0,1)],p=[0,2.169,0])
        three=group(box([-.307,0,0],[1.83,.359,.113],L),box([.917,0,0],[.59,.357,.113],SLATE),
            *[box([k*.598,0,.084],[.023,.369,.042],WHITE) for k in (-1,0,1)],p=[0,1.528,0])
        return wrap(basket(-1.146,2.671,.06),[1.176,2.671,.06],group(success,three),[board(0,1.857,-.187,2.931,1.347),hoop(1.592,2.59,-2.577,.857)],
          cam(.167,2.22,9.953,0,1.928),'todos sus tiros','La pelota mide de extremo a extremo la franja llena de Ana','La de Leo cubre tres cuartos del mismo ancho',
          'Pasamos de cantidades a proporciones en las dos barras luminosas del tablero. El balón recorre toda la dorada y señala dónde se queda corta la turquesa.',
          'Indicador de puntería sobre la línea cercana',label('Puntería de cerca','Ana  1 de 1','Leo  3 de 4'))
    if i==11:
        # Repetición de la única canasta lejana. El desplazamiento en profundidad se combina con una parábola.
        orb=basket(0,0,0);lift=group(orb,p=[.04,1.33,1.692]);lift['curve']='linear'
        dots=line(A,[True,False,False,False],-.025,.825,-.116,.588,.632)
        s=wrap(lift,[.04,1.33,-1.71],hoop(.04,2.12,-1.446,1.11),[dots,stripe(0,.072,1.791,2.533,A),box([0,.74,-.327],[2.47,.94,.107],SLATE)],
          cam(4.456,3.26,9.783,0,1.809),'una de cuatro','La pelota de Ana traza una parábola desde la marca lejana hasta la red','Aro al fondo y una estrella entre los cuatro intentos amarillos',
          'La vista lateral comprime un lanzamiento largo de Ana. La pelota recorre el campo hasta caer por el aro. Un registro de cuatro fichas recuerda que solo este tiro entró.',
          'Diagonal entre la línea lejana y la canasta',label('Ana de lejos','1 de 4',kind='reading'))
        end=s['experiment']['action_frame']/(n-1)
        orb['keys']=[dict(t=end*k/16,pos=[0,7.54*(k/16)*(1-k/16),0],ease='linear') for k in range(1,17)]
        return s
    if i==12:
        orb=basket(.129,3.377,.135);orb['curve']='fall'
        miss=group(*[box([0,0,0],[.694,.138,.131],R,[0,0,rot]) for rot in (45,-45)],p=[.924,1.793,-.066])
        miss['keys']=[dict(t=.44,size=[.071]*3),dict(t=.85,size=[1.048]*3)]
        miss['size']=[.06]*3
        return wrap(orb,[1.332,1.018,.319],hoop(-.616,2.139,.145,1.005),[miss,tile(-.539,.823,.31,L,False,.809),stripe(1.003,.588,.345,1.181,L)],
           cam(-.743,2.913,10.209,0,1.962),'y falló','El balón pasa por la derecha y cae fuera del aro','La red permanece vacía y se enciende una cruz al costado',
           'El único tiro largo de Leo se desvía hacia el lateral del tablero. La pelota pasa por fuera de la red y la cruz indica que el intento terminó sin canasta.',
           'Lado derecho del tablero de rebotes',label('Leo de lejos','0 de 1',kind='reading'))
    if i==13:
        gold=group(tile(0,.864,0,A,True,.885),cyl([0,.333,0],[.102,.681,.102],A),p=[-.85,1.035,0],r=[0,0,78])
        return wrap(gold,[0,0,0],basket(0,.879,.457),[tile(.832,1.342,0,L,False,.895),
          box([.838,1.089,-.082],[.095,.542,.109],L),box([0,.511,0],[2.62,.174,1.24],TEAL),hoop(0,2.182,-1.836,.741)],
          cam(1.17,2.401,8.221,0,1.468),'Ana también','Se levanta la paleta de acierto de Ana','El balón separa la estrella elevada de la cruz de Leo',
          'Dos paletas de decisión flanquean la pelota sobre una pequeña mesa junto a la red. Solo se alza la paleta con la estrella dorada.',
          'Mesa del juez de la línea lejana',label('Puntería de lejos','Ana  1 de 4','Leo  0 de 1'),field='rot')
    if i==14:
        marks=group(stripe(0,.079,-.842,2.882,CREAM),stripe(0,.078,1.764,2.882,CREAM),
            box([0,.054,-1.21],[2.858,.045,.51],TEAL),box([0,.054,1.409],[2.874,.042,.51],PLUM))
        ball1=basket(0,.405,1.411)
        return wrap(ball1,[0,.405,-1.161],marks,[hoop(0,1.66,-2.678,.735),
            *[box([.796*j,.091,-1.222],[.946 if j<0 else .713,.035,.276],c) for j,c in [(-1,A),(1,L)]],
            box([-.869,.094,1.405],[.239,.033,.265],A),box([.84,.093,1.405],[.063,.027,.254],INK)],
          cam(-.99,8.191,5.983,.001,.357),'más seguido','El balón retrocede hacia la raya más próxima al aro','Dos bandas enfrentan el punto de salida lejano y el cercano',
          'Desde la pasarela del gimnasio, el balón lleva la vista a la franja donde ambos acertaron más seguido. Las dos barras de la fila próxima son más largas que sus equivalentes de la lejana.',
          'Pasarela de la grada sobre la zona pintada',label('Mejor de cerca','Ana  1 de 1','Leo  3 de 4'))
    if i==15:
        # Cuatro fichas físicas en las cuatro ranuras de salida próximas a la red.
        tray=group(*[tile(.596*(k-1.5),0,0,L,None,.65) for k in range(4)],p=[0,.597,1.183])
        slots=[box([.596*(j-1.5),.191,-.56],[.535,.114,.73],TEAL) for j in range(4)]
        return wrap(tray,[0,.597,-.657],basket(.02,1.482,-.54),[hoop(.02,2.418,-1.571,.905),
            stripe(0,.124,-.526,2.917,L),*slots],cam(1.913,4.186,7.919,0,1.169),'cuatro veces',
            'Cuatro fichas de Leo avanzan por las ranuras hasta la raya corta','La pelota espera debajo de la red y sobre la línea de salida',
            'El suelo se convierte en un distribuidor de turnos. Por cuatro ranuras llegan juntas las fichas turquesa de Leo a la línea que está cerca del aro.',
            'Distribuidor de intentos en la zona próxima',label('Tiros de Leo','4 de 5 cerca',kind='reading'))
    if i==16:
        four=group(*[tile(dx,dy,0,A,None,.732) for dx in [-.32,.32] for dy in [-.319,.319]],
             box([0,0,-.155],[1.385,1.419,.18],SLATE),p=[-.918,1.396,1.223],r=[0,-78,0])
        alone=tile(.992,1.56,-1.717,A,None,.811)
        return wrap(four,[0,0,0],basket(.362,.452,1.313),[alone,hoop(.695,2.115,-2.403,.821),stripe(0,.096,1.247,2.968,WHITE),
            stripe(.147,.077,-1.471,2.686,WHITE),box([.976,.825,-1.855],[.127,1.546,.123],INK),
            box([-.802,.35,1.102],[.2,.71,.18],INK)],cam(-2.52,3.75,10.188,0,1.329),'desde lejos',
            'Un panel con cuatro fichas de Ana se vuelve hacia el espectador en primer término','El balón está en la línea lejana y la quinta ficha queda junto al aro',
            'Con la cancha en diagonal, un panel de cuatro intentos se abre a ras de la cámara. La quinta ficha de Ana queda sola al otro extremo, junto al aro.',
            'Límite de los lanzamientos largos de Ana',label('Tiros de Ana','4 de 5 lejos',kind='reading'),field='rot')
    if i==17:
        strips=group(*[box([0,dy,0],[2.585,.172,.158],c) for dy,c in [(.327,TEAL),(-.327,PLUM)]],p=[0,1.753,.11])
        # Las referencias de distancia se retiran y quedan dos cantidades globales.
        strips['rot']=[0,0,0]
        left=line(A,[True,True,False,False,False],0,2.392,.1,.526,.582)
        right=line(L,[True,True,True,False,False],0,1.102,.14,.526,.582)
        key(left,(.92,[0,2.06,.1]));key(right,(.92,[0,1.439,.115]))
        return wrap(strips,[0,0,-.873],basket(.01,3.134,0),[board(0,1.754,-.623,3.26,2.017),left,right],
         cam(-1.563,2.352,10.888,0,1.902),'la pista','Las dos bandas de distancia desaparecen en el interior del marcador','La pelota sobre el marco fija el lugar del recuento total',
         'Se retraen las regletas de distancia dentro del contador. Al juntarse las fichas en dos filas ya solo podemos leer dos y tres canastas.',
         'Ranura trasera del contador de intentos',label('El total oculta la distancia','Ana  2','Leo  3'))
    if i==18:
        arrows=group(box([0,0,0],[.156,1.476,.138],INK),solid('cone',[0,.788,0],[.645,.587,.218],A),solid('cone',[0,-.788,0],[.647,.589,.218],L,[0,0,180]),p=[.878,1.926,.04],r=[0,0,0])
        return wrap(arrows,[0,0,180],basket(.864,.479,.103),[box([.871,.104,.034],[1.32,.15,.984],BLUE),hoop(1.133,2.408,-2.765,.694)],
          cam(.622,2.393,10.701,.044,1.706),'paradoja de Simpson','Las flechas invierten el orden de Ana y Leo','El balón queda abajo en el pedestal del premio',
          'El indicador de posiciones da media vuelta sobre la pelota. Karlo señala cómo el orden de los colores se invierte al pasar de puntería a canastas totales.',
          'Indicador giratorio de los puestos junto al entrenador',label('Paradoja de Simpson','Por línea · Ana','Total · Leo'),(-.806,.01,.049,1.687,'point',6),field='rot')
    if i==19:
        wheel=group(*[tile(.826*cos(k*pi/2),.826*sin(k*pi/2),0,A if k%2==0 else L,None,.617) for k in range(4)],
          *[box([0,0,-.082],[.103,1.638,.079],SLATE,[0,0,deg]) for deg in (0,90)],p=[0,1.828,-.147])
        return wrap(wheel,[0,0,-180],basket(0,1.828,.157),[board(0,1.833,-.479,2.709,2.586),tor([0,1.825,-.245],[2.512,.223,2.517],BLUE,[90,0,0])],
         cam(.216,1.906,8.66,0,1.681),'misma puntería','La rueda de turnos vuelve a colocar cada color en su posición inicial','El balón funciona como eje central del turno de revancha',
         'El reloj de posesión se convierte en rueda de revancha. Media vuelta mantiene los dos colores en las mismas posiciones a ambos lados del balón.',
         'Reloj de posesión del polideportivo',label('Misma puntería por línea'),field='rot')
    if i==20:
        sites=group(*[group(*[tor([.473*(j-1.5),dy,0],[.39,.254,.39],CREAM,[90,0,0]) for j in range(4)],
                                   box([0,dy,-.085],[2.09,.54,.104],color))
                      for dy,color in [(.384,TEAL),(-.384,PLUM)]],p=[.788,1.784,.024])
        return wrap(basket(.712,2.918,.218),[.72,.575,.22],sites,
          [stripe(.748,.23,.164,2.198,BLUE),hoop(.983,2.629,-1.817,.795)],
          cam(-.27,2.476,11.833,.013,1.67),'cuatro de lejos','La pelota recorre las dos tandas sin ocupar ninguna casilla','Se ven cuatro espacios de tiro por línea para cada jugador',
          'Karlo ofrece la revancha sin puntuarla. La pelota señala las dos filas de cuatro huecos vacíos del nuevo juego. El entrenador espera la elección del espectador.',
          'Pizarra de la revancha junto a la pista',label('Cada uno · 4 cerca y 4 lejos','¿Ana?','¿Leo?'),(-.993,0,-.02,1.738,'hold',5))
    raise ValueError(i)
