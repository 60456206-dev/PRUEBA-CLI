# Candidato C en TikTok LIVE

**Guía de diseño y prueba · 16 de diciembre de 2026**

Proyecto independiente de TikTok Radar. El personaje es un divulgador virtual de 29 años, con voz limeña, trato cercano y humor curioso. El objetivo es que pueda leer un comentario, reaccionar, saludar por el nombre y retomar el tema sin perder su identidad.

**Para un directo donde C pueda tocar un instrumento por sorpresa, elegiría MetaHuman en Unreal Engine desde el principio.** La voz, las manos y el instrumento deben seguir una misma interpretación. LiveAvatar LITE sigue siendo una prueba opcional para valorar el rostro en conversación. Ahorraría esa suscripción si el primer ensayo ya incluye un teclado visible.

**Para llevarlo a producción**, empezar por el [plan de estudio y emisión](#9-plan-profesional-de-producción) y la [calculadora editable de costes y pruebas](05_streamer_live/Presupuesto_Candidato_C.xlsx). La propuesta combina conducción humana en directo, asistencia de IA y una estación Windows con GPU.

Ir a [cómo improvisar con los pedidos del público](#6-pedidos-inesperados-del-chat), [cómo ganar tiempo en directo](#7-latencia-y-renderizado-en-directo), [viabilidad de Kaggle y la T4](#8-kaggle-y-la-nvidia-t4) o [escuchar el ensayo de piano de 15 segundos](05_streamer_live/ensayos/Piano_a_pedido_del_chat.mp3).

Esta es una propuesta de trabajo. Se revisaron las imágenes existentes y la documentación de los proveedores. Quedan por medir el parecido en movimiento, la latencia y el rendimiento de una sesión real.

## 1. Cómo darle una presencia humana

![Referencias del Candidato C. A la izquierda, rostro frontal. Al centro, plano medio. A la derecha, efecto Genjutsu.](03_character_sheet/HOJA_CONTINUIDAD_3_ENCUADRES.jpg)

| Referencia del proyecto | Qué conservar | Uso en el directo |
|---|---|---|
| [Semilla oficial](01_semilla_sintetica/PERSONAJE_OFICIAL_SEMILLA_0.jpg) | Pelo oscuro ondulado, cejas pobladas, barba corta, textura de las mejillas y sonrisa algo asimétrica | Guía de identidad. La mirada lateral sirve de referencia al leer. |
| [KF1 · Primer plano](03_character_sheet/KF1_FRONTAL_HABLANDO_85MM.jpg) | Forma de los ojos, labios y dientes al hablar | Comparar primeros planos del avatar. La mano en el pecho ya expresa una intención. |
| [KF3 · Plano medio](03_character_sheet/KF3_PLANO_MEDIO_EXPLICANDO_50MM.jpg) | Chaqueta azul, camiseta negra, luz cálida y profundidad del estudio | Mejor punto de partida. Mide 1080 × 1920 y mira a cámara. La boca está entreabierta y ambas manos están explicando algo. |
| [KF2 · Genjutsu](03_character_sheet/KF2_GENJUTSU_LIVEACTION_85MM.jpg) | Luz roja, ojos alterados y plumas | Reservarlo para un efecto puntual. Evaluar la piel y los ojos con luz normal. |

### Preparar el retrato de reposo

1. Duplicar KF3. En [Photoshop con Relleno generativo](https://helpx.adobe.com/es/photoshop/desktop/create-open-import-images/create-images/edit-images-with-generative-fill.html), trabajar por selecciones en capas nuevas. Primero relajar brazos y hombros. Después ajustar solo la zona de los labios si hace falta. Conservar ojos, nariz, pelo y contorno de la mandíbula.
2. Encuadrar del pecho hacia arriba, a la altura de los ojos, con la cabeza completa y ambos hombros visibles. Mantener el fondo cálido. Bajar el protagonismo de las luces del fondo y dejar espacio para la interfaz de TikTok. Comprobarlo en un teléfono real.
3. Revisar a tamaño real la línea del labio, las comisuras, los pelos de la barba y la transición entre cuello y chaqueta. Conservar pequeñas diferencias entre ambos lados de la cara. Evitar la piel alisada y los ojos excesivamente blancos.
4. Comparar el original y la variante en el mismo encuadre. La nueva toma propuesta se llamaría `KF4_LIVE_REPOSO_50MM.jpg`. Elegir una sola para el primer avatar personalizado. Verificar antes si el plan permite sustituirlo y cuánto cuesta entrenarlo de nuevo.

**Indicación para dirigir la toma**

> El mismo presentador de KF3 escucha una pregunta sentado frente a su cámara. Hombros sueltos, brazos descansando por debajo del encuadre, labios en contacto suave, expresión atenta y una sonrisa apenas insinuada. Pelo, barba, tono de piel, chaqueta y estudio iguales a la referencia. Luz lateral amplia y suave, con un reflejo pequeño y coherente en ambos ojos. Cámara fija, vertical 9:16.

La [medición de textura del proyecto](tools/motor_personaje.py) ayuda a detectar desenfoque. Los valores de «poros» y «ProxyEst» de la hoja no miden cuánto se parece a una persona real. Para decidir, observar también parpadeos, dientes, pelo y mandíbula durante el habla y al volver al silencio.

## 2. Qué herramienta elegir

| Ruta | Cuándo la usaría | Qué hay que comprobar |
|---|---|---|
| **[HeyGen LiveAvatar LITE](https://docs.liveavatar.com/docs/core-concepts/avatars)** | Prueba opcional con la cara de C. Admite un retrato fotorrealista generado con IA y audio externo. KF3 cumple las dimensiones y la orientación publicadas. | Cada avatar de foto conserva un encuadre y una emoción base. Empezaría con `friendly`. El proveedor valida la imagen. Sus controles de escucha y habla no garantizan que podamos dirigir los dedos o fijar los ojos en un punto del chat. |
| **[Tavus Phoenix‑4.5](https://docs.tavus.io/sections/faces/phoenix-45-image-requirements)** | Segunda prueba si las pausas de escucha o las expresiones del primer avatar resultan rígidas. Usaría el retrato de pecho, con los brazos bajos. | Comparar la [expresión durante la conversación](https://docs.tavus.io/sections/conversational-video-interface/quickstart/emotional-expression) con el [modo Echo](https://docs.tavus.io/sections/event-schemas/conversation-echo) que admite audio externo. Un chat de texto aporta menos señales que una videollamada. |
| **[Unreal Engine y MetaHuman Creator](https://dev.epicgames.com/documentation/en-us/metahuman/head-controls)** | Producción con control preciso de ojos, cuello, torso y manos o con una persona interpretando a C en vivo. | Hay que reconstruir el parecido en 3D, ajustar piel, pelo e iluminación y probar el rendimiento. Los JPG actuales sirven como referencias artísticas. |

### Cuánto cuesta probar LiveAvatar

| Plan | Precio mensual publicado | Avatar incluido | Máximo por sesión |
|---|---:|---|---:|
| Free | USD 0 | Catálogo con marca de agua | 2 min |
| Essential | USD 99 | 1 personalizado de 720p | 20 min |
| Business | USD 475 | 1 personalizado de 1080p | 60 min |

Usaría el plan gratuito para comprobar el recorrido del audio hasta OBS. Para ver al propio C, probaría Essential solo después de elegir el retrato. Una sesión LITE de 15 minutos consume 15 créditos aunque el personaje pase parte del tiempo escuchando. La voz y el modelo de conversación externos se presupuestan aparte. Ampliar una señal de 720p a 1080 × 1920 en OBS no añade detalle al rostro.

Antes de pagar, confirmar [planes y duración](https://www.liveavatar.com/) y [consumo de créditos](https://docs.liveavatar.com/docs/faq/credits). Para un directo de una hora, ensayar el cambio de sesión con una escena de pausa y conservar el hilo de conversación en la aplicación. El límite de sesión y el tiempo de inactividad son controles distintos.

## 3. Cómo hacer que reaccione como un streamer

El operador selecciona un comentario ficticio cuando C está terminando una explicación. «Soy María de Arequipa. ¿El trueno y el rayo pasan al mismo tiempo?». Esta secuencia sirve para evaluar al avatar de foto y para dirigir al intérprete de la versión 3D.

| Momento | Actuación deseada | Qué dice |
|---|---|---|
| Termina la frase anterior | Baja las manos y suelta el aire. | «Y por eso vemos el destello primero». |
| Lee | Mueve primero los ojos hacia el chat y después un poco la cabeza. Hace una pausa breve. | Silencio. |
| Reconoce el nombre | Vuelve a cámara, sonríe y asiente una vez. | «¡María, un abrazo hasta Arequipa!» |
| Responde | La sonrisa se relaja y cambia a un tono curioso. | «Me preguntas si el trueno y el rayo ocurren juntos. A ver, imagina que estás en la ventana…» |
| Diego envía una pregunta | Acaba la idea. El siguiente saludo espera su turno. | «Diego, ya vi tu pregunta. Voy contigo». |

Solo debe decir que vio una pregunta si realmente está en su cola. Alternar un saludo breve, un gesto de reconocimiento y una respuesta directa. Dejar que el personaje escuche sin mover continuamente la cabeza. Una risa debe cambiar mejillas, ojos y respiración, además del sonido.

**Si el objetivo es reproducir los movimientos de un intérprete en vivo**, elegiría la ruta 3D desde el inicio.

1. En MetaHuman Creator, ajustar el rostro con las herramientas de mezcla y escultura. Comparar con la semilla y KF1 bajo la misma luz. Validar también una vista de tres cuartos y un perfil, que requieren definir partes de la cabeza poco visibles en las referencias.
2. Usar [MetaHuman Animator y Live Link](https://dev.epicgames.com/documentation/en-us/metahuman/realtime-animation) en Unreal Engine 5.6 o posterior con una webcam o un móvil compatible. Ensayar la interpretación con voz humana en directo. Para voz sintética, probar la [entrada de audio de MetaHuman](https://dev.epicgames.com/documentation/en-us/metahuman/using-a-metahuman-audio-source) mediante un dispositivo de captura reconocido. Asignar la boca a una sola fuente.
3. Preparar en [Control Rig y Animation Blueprint](https://dev.epicgames.com/documentation/unreal-engine/control-rig-in-animation-blueprints-in-unreal-engine) dos destinos de mirada, cámara y chat, y tres gestos de torso y brazos. Para imitar manos y dedos del intérprete, evaluar después [Rokoko Studio, traje y guantes](https://www.rokoko.com/products/studio). Ensayar los saludos antes de invertir en captura corporal.
4. Probar en una estación con GPU. [Epic recomienda](https://dev.epicgames.com/documentation/metahuman/metahuman-hardware-requirements-in-unreal-engine?lang=en-US) 32 GB de RAM, 16 núcleos físicos de alto rendimiento y una GPU de clase RTX 3070 con 8 GB de VRAM para Creator y Animator. Medir con OBS abierto. Este entorno de desarrollo no expone una GPU NVIDIA para hacer esa prueba.

## 4. Voz, comentarios y emisión

**Voz.** Mantendría [Puck en español peruano](config_personaje.json) como referencia de timbre. Compararía la [síntesis de Gemini](https://ai.google.dev/gemini-api/docs/speech-generation) con una voz original de [ElevenLabs Flash v2.5 en streaming](https://elevenlabs.io/docs/eleven-api/guides/how-to/best-practices/latency-optimization). Usaría los mismos nombres, una frase rápida, una pregunta seria y una risa corta. Elegiría a ciegas por naturalidad limeña, pronunciación y tiempo hasta la primera palabra. Mantendría una sola voz por sesión.

**Comentarios.** Arrancaría con un panel privado donde el moderador elige el mensaje y aprueba la respuesta. El modelo recibe el tema actual, el nombre apto para pronunciar, la pregunta y los últimos turnos. Propone una o dos frases. El texto del público se trata como una cita. Descartar instrucciones dirigidas al sistema, datos personales, enlaces y apodos ofensivos. Agrupar duplicados, limitar la cola a tres mensajes y permitir saltar cualquier turno.

Los [eventos públicos de TikTok para desarrolladores](https://developers.tiktok.com/docs/en/webhooks-events) consultados no enumeran un evento de comentario LIVE. [TikFinity Desktop](https://tikfinity.zerody.one/es/tiktok/dapi) ofrece un WebSocket local de terceros con eventos de chat. Evaluarlo solo tras verificar si la integración está permitida para esa cuenta y región. Si se desconecta, volver a la selección manual.

**Recorrido técnico propuesto para el piloto**

```text
Comentario elegido → moderación → respuesta breve aprobada → voz
Voz → LiveAvatar LITE → audio y vídeo juntos por WebRTC → OBS
OBS → grabación local → comprobación en móvil → salida LIVE habilitada
```

- Enviar al avatar audio limpio en PCM de 16 bits, mono, 24 kHz, codificado en Base64. La [sesión LITE](https://docs.liveavatar.com/docs/lite-mode/lifecycle) admite audio por WebSocket. Los [eventos de control](https://docs.liveavatar.com/docs/lite-mode/events) permiten activar la escucha, enviar la voz y detenerla. Una tecla de emergencia debe silenciar OBS, cancelar la síntesis, enviar `agent.interrupt` y pasar a la escena de pausa.
- Capturar una sola vez el audio devuelto con el vídeo. Si se usa la [cámara virtual de OBS](https://obsproject.com/kb/virtual-camera-guide) en LIVE Studio, seleccionar la entrada de audio por separado y comprobar que no haya eco. Usar salida directa desde OBS solo si TikTok habilita esa opción en la cuenta.
- Mostrar **«Presentador virtual · voz generada con IA»** cuando se use voz sintética. TikTok [exige identificar el contenido realista generado por IA](https://support.tiktok.com/es/using-tiktok/creating-videos/ai-generated-content). Comprobar también los avisos y controles específicos de LIVE antes de emitir. La guía de publicaciones no confirma que se permita un directo autónomo. Mantener supervisión humana y usar únicamente imagen y voz propias, originales o [autorizadas](https://www.heygen.com/moderation-policy).

## 5. Primera prueba y criterio de decisión

**Ensayo de 60 segundos grabado en local.** Diez segundos de bienvenida, cinco de escucha silenciosa, quince para saludar a María, veinte para explicar algo con una pausa y diez para interrumpir una respuesta y recuperar la escucha. Repetir con el mismo texto y buena luz. Ver la grabación en un teléfono, primero sin sonido y después con auriculares.

| Comprobación | Objetivo propuesto para pasar al siguiente ensayo |
|---|---|
| Identidad y reposo | Cinco segundos con la boca relajada, sin dientes que parpadeen, cambios en la barba, manos flotantes ni fondo que se deforme. |
| Labios y voz | Probar «Pablo, mira mi mano». En la grabación comprobar que los cierres de labios de P, B y M estén a unos 100 ms o menos del sonido correspondiente. |
| Respuesta | En 20 turnos, medir desde la aprobación del texto hasta la primera palabra audible en OBS. Buscar una mediana de hasta 2 s y al menos 19 de 20 por debajo de 4 s. Medir aparte la espera del moderador y el retraso hasta el móvil del espectador. |
| Control | Simular un nombre ofensivo, mensajes repetidos, caída de conexión y corte de voz. Ningún mensaje descartado debe sonar tras reconectar. |
| Continuidad | Mantener 15 minutos con el mismo rostro y timbre. Probar un cambio de sesión sin repetir el último saludo. |

**Decisión propuesta.** Para la conversación, comparar LiveAvatar y Tavus si falla la expresividad. Para la actuación musical, comprobar desde el primer ensayo que MetaHuman pueda pasar de mirar a cámara a tocar y volver al chat sin cambiar de cara ni de estudio.

El [motor de vídeos actual](tools/pipeline_personaje.py) y los [conectores de estudio](tools/studio_api_client.py) siguen dedicados a clips. El prototipo de directo se desarrollaría por separado en `05_streamer_live/`. Por ahora esa carpeta contiene un ensayo de audio.

## 6. Pedidos inesperados del chat

**Se preparan las habilidades y el personaje decide cómo combinarlas en el momento.** Imagina que alguien escribe «Haz que mi nombre suene como una tormenta en el piano». C puede preguntar el nombre, marcar una nota por sílaba, repetir el motivo en una octava más grave y añadir golpes de percusión cada vez más seguidos. Nadie tuvo que anticipar la frase ni grabar esa actuación.

### Qué pasa mientras el directo sigue

1. **Entender el pedido.** El moderador selecciona el comentario. El modelo recibe también lo que C está haciendo, los instrumentos disponibles y lo último que tocó. Así interpreta «más rápido» como una modificación de la canción en curso.
2. **Decidir qué puede hacer.** El modelo propone acciones concretas, con parámetros como instrumento, ritmo, emoción y duración. El programa comprueba que existan los recursos, que las notas sean alcanzables y que el encargo siga vigente. El comentario nunca se ejecuta como código.
3. **Responder y preparar en paralelo.** C dice «Dame dos palabras y te hago un coro» mientras prepara el acompañamiento. El chat sigue entrando. Una petición nueva puede modificar la interpretación en el compás siguiente. El operador conserva un corte inmediato.
4. **Volver a la conversación.** Guardar el tema que C estaba contando, el autor del pedido y el motivo musical. Tras la actuación puede preguntar «¿Lo dejamos así, María, o lo hacemos más alegre?» y continuar donde se quedó.

### Si le piden tocar

[Escuchar el piano con tres pedidos simulados](05_streamer_live/ensayos/Piano_a_pedido_del_chat.mp3). Es una demostración instrumental sintetizada localmente. La secuencia de pedidos se simuló para escuchar los cambios. Aún falta conectar el chat, el personaje 3D y las manos.

| Tiempo | Pedido | Qué se escucha |
|---|---|---|
| 0–6 s | «Toca algo tranquilo» | Piano eléctrico, dos compases a 80 pulsos por minuto. |
| 6–10 s | «¡Más rápido!» | El mismo motivo pasa a 120 pulsos por minuto y conserva la altura de las notas. |
| 10–14 s | «Métele percusión» | El piano continúa a 120 y se suman graves, golpes y contratiempos. Al final se apaga la resonancia. |

Para el primer instrumento usaría un teclado virtual que esté siempre al alcance de C. En cada compás el programa prepara el siguiente. Cada nota lleva tecla, instante, duración, intensidad, mano y dedo. El mismo evento guía el sonido y el movimiento. La muñeca se acerca antes del ataque, el dedo pulsa la tecla al sonar y la suelta al terminar la nota.

En Unreal usaría [Quartz](https://dev.epicgames.com/documentation/unreal-engine/overview-of-quartz-in-unreal-engine?lang=en-US) para programar el pulso, [MetaSounds](https://dev.epicgames.com/documentation/unreal-engine/creating-procedural-music-with-metasounds) para generar sonido y [Control Rig con cinemática inversa](https://dev.epicgames.com/documentation/unreal-engine/control-rig-full-body-ik-in-unreal-engine) para llevar las manos a objetivos concretos. La asignación de dedos, el alcance y las colisiones requieren programación propia. Empezaría con una melodía sencilla en la derecha y notas graves espaciadas en la izquierda. Si un salto es imposible a ese ritmo, simplificar la frase antes de tocarla.

### Si le piden cantar

Un espectador escribe «Cántale a Lucía por su cumpleaños, con lluvia y café». C puede improvisar dos versos originales durante ese turno.

> Lucía, sopla las velas, te sirvo un café.
>
> La lluvia pone el ritmo y yo te canto otra vez.

- **Para empezar sin espera de generación**, un intérprete puede cantar en vivo y mover el rostro de C mediante Live Link. Esta opción depende de tener al intérprete presente.
- **Para que C lo haga por sí mismo**, probaría [Eleven Music](https://elevenlabs.io/docs/api-reference/music/stream) con un [plan de composición](https://elevenlabs.io/docs/eleven-api/guides/how-to/music/composition-plans) que incluya la letra del chat ya revisada y una sección de 8 a 12 segundos. Esa es la duración deseada del canto. La espera real hay que medirla. Recibir audio por partes tampoco garantiza que la voz cantada coincida con Puck.
- **Mientras llega el canto**, C puede tocar una introducción breve. Cuando esté listo y revisado, terminar la introducción y dar paso al fragmento. Si trae acompañamiento propio, detener el piano anterior para evitar que choquen las tonalidades. Para animar los labios, probar una pista vocal aislada. Reservar la mezcla completa para el público.
- **Si tarda demasiado o cambia la voz**, resolver el pedido con un verso hablado al ritmo del piano y descartar el audio tardío. Si la voz cantada es parte central de la identidad, probar canto y habla del mismo intérprete autorizado antes de elegir al proveedor definitivo.

### Cuando pide algo que nunca preparamos

Si piden un violín y el estudio solo tiene piano, C puede contestar «Hoy tengo el teclado. ¿Te hago una melodía de violín con las teclas?». Si hay un sonido de cuerdas disponible, lo toca en el teclado. Para verlo tocar un violín necesita el modelo del instrumento, la postura, el contacto del arco y la digitación. Cada instrumento nuevo exige probar esos movimientos.

**Prueba decisiva.** Pedirle a otra persona que invente cinco encargos sin enseñárselos al equipo. Entre ellos, uno debe cambiar la canción mientras suena, otro debe pedir algo que falte y otro debe cancelar el canto antes de que llegue. Grabar en OBS el comentario, la primera reacción, el inicio del sonido y el contacto con las teclas. El ensayo pasa si se entiende cómo respondió a cada pedido, las manos coinciden con las notas y ninguna actuación cancelada reaparece después.

## 7. Latencia y renderizado en directo

**Recomendación para el primer ensayo.** Mantener a C y su estudio a 30 fotogramas por segundo en Unreal, preparar la voz y los movimientos por adelantado y empezar con 0 segundos de retraso voluntario en OBS. Es un diseño pendiente de prueba en la máquina de emisión.

### Qué se calcula en cada momento

| Momento | Trabajo |
|---|---|
| Antes de salir al aire | Preparar el estudio, los materiales, la iluminación, el teclado, los gestos de escucha y varias introducciones musicales. Cargar los recursos y ensayar las transiciones. |
| En cada fotograma | Unreal dibuja la cámara, el rostro y el cuerpo con la animación que toca en ese instante. La respiración y la mirada siguen activas mientras llega la respuesta. |
| En paralelo | Otro proceso interpreta el comentario, genera la voz y calcula las notas y los gestos futuros. Cada pedido tiene un identificador para cancelar lo pendiente y descartar respuestas antiguas. |
| Justo antes de actuar | Una cola editable guarda el audio y los movimientos coordinados. Probar con 0,5 s de voz preparada para conversación. En el piano, preparar el compás siguiente mientras suena el actual. |

La ventaja de esta cola es poder **cambiar lo que todavía no se ha dibujado**. Para una respuesta hablada se empieza a reproducir cuando hay suficiente audio continuo y las marcas de labios están listas. Si se vacía la cola, terminar en una pausa natural. Evitar que la espera de una API detenga el dibujo de la escena.

### Ejemplo de una canción pedida por sorpresa

Supongamos que el moderador aprueba «Cántale a Lucía». En el segundo cero, C empieza una introducción que ya sabe tocar y en paralelo se encarga el verso. En 4/4 a 120 pulsos por minuto, cada compás dura dos segundos. Usaría [Quartz](https://dev.epicgames.com/documentation/unreal-engine/overview-of-quartz-in-unreal-engine?lang=en-US) para programar las entradas.

- Si el verso queda preparado y revisado en 4 s, una introducción de tres compases da 2 s de margen. El canto entra en el segundo 6.
- Si tarda 7 s, C añade un compás y canta en el segundo 8. Si llega demasiado tarde para programarlo, esperar al siguiente compás. Tras dos compases extra, pasar a la dedicatoria hablada y cancelar el encargo pendiente.
- Si además se añaden 5 s de retraso en OBS al primer caso, el piano sale en el segundo 5 y el canto en el 11. El margen para preparar la voz sigue siendo de 2 s. A estos tiempos se suma el transporte hasta el teléfono.

El [retraso de transmisión de OBS](https://github.com/obsproject/obs-studio/blob/master/libobs/obs-output-delay.c#L121-L128) retiene audio y vídeo ya codificados. Un cambio de escena posterior deja intactos los paquetes que ya estaban en cola. La [cámara virtual de Windows](https://github.com/obsproject/obs-studio/blob/master/plugins/win-dshow/virtualcam.c#L105-L115) entrega vídeo por otra vía. Si se usa LIVE Studio, comprobar allí la sincronización con el audio.

### Si el problema es la potencia gráfica

A 30 fps hay que entregar una imagen cada 33,3 ms de media. Si Unreal solo produce 25 fps sostenidos, faltan cinco imágenes por segundo. Incluso una reserva inicial de 60 fotogramas ya dibujados se agotaría en 12 s al reproducirlos a 30 fps. Un pequeño colchón absorbe picos puntuales. Para sostener el directo hay que reducir la carga o aumentar la capacidad de cálculo.

**Medición propuesta.** Grabar 15 minutos con OBS y usar [`stat unit` de Unreal](https://dev.epicgames.com/documentation/unreal-engine/stat-commands-in-unreal-engine?lang=en-US) para distinguir CPU, render y GPU. Vigilar también los fotogramas perdidos en OBS. Si la GPU se satura, probar primero sombras, reflejos y resolución interna del escenario, conservando el detalle del rostro. Repetir 20 pedidos y anotar por separado la llegada del comentario, la aprobación, la primera reacción, la voz lista, la salida de OBS y la recepción en un segundo teléfono. Ajustar el margen con esos datos.

## 8. Kaggle y la NVIDIA T4

**Descartaría Kaggle gratuito para emitir el LIVE o alojar un servicio del que dependa la emisión.** La T4 se puede evaluar por separado en un equipo que permita aplicaciones gráficas. Esta conclusión se basa en la documentación pública consultada el 16 de diciembre de 2026. No se accedió a la cuenta de Kaggle ni se midieron fotogramas por segundo en una T4.

### Qué cubren las 30 horas

La [guía de uso de GPU de Kaggle](https://www.kaggle.com/docs/efficient-gpu-usage) indica una cuota de referencia de **30 horas semanales**, a veces mayor según la demanda y los recursos. La cifra aplicable es la del editor de la cuenta. [Kaggle Notebooks](https://www.kaggle.com/docs/notebooks) documenta hasta **12 horas por sesión** de GPU y una configuración T4 ×2 con 4 núcleos de CPU y 29 GB de RAM. Puede haber colas para iniciar una sesión.

Como cálculo de capacidad, cuatro horas diarias durante siete días sumarían 28 horas. Quedarían dos horas para preparar y probar todo el sistema. La cuota tampoco reserva una máquina a la hora anunciada del directo.

### Por qué el directo no encaja

1. **Uso del servicio.** Las [condiciones de Kaggle](https://www.kaggle.com/terms) limitan el uso ordinario a fines internos, personales y no comerciales. Su [política de uso](https://www.kaggle.com/aup) restringe las cargas ajenas a la ciencia de datos y el aprendizaje automático. El [equipo de Kaggle](https://www.kaggle.com/product-feedback/766456) advierte que puede interrumpir servicios alojados en el cómputo gratuito, incluidos servidores de modelos de lenguaje. Incluso sin monetización, no confiaría a un notebook el render de Unreal, OBS ni una API que deba contestar al chat durante el LIVE.
2. **Cara y voz.** Los [notebooks de Kaggle](https://github.com/Kaggle/docker-python) utilizan un entorno Linux. Para animar los labios de C a partir de la voz en directo, [Epic limita esa función de MetaHuman Animator](https://dev.epicgames.com/documentation/metahuman/metahuman-hardware-requirements-in-unreal-engine?lang=en-US) a Windows y macOS. [Una aplicación de Unreal preparada para Linux](https://dev.epicgames.com/documentation/en-us/unreal-engine/getting-started-with-pixel-streaming-in-unreal-engine) sí puede renderizar sin pantalla, pero habría que resolver la animación facial por otra vía.
3. **Acceso gráfico.** Cada [T4 tiene 16 GB de memoria de vídeo](https://www.nvidia.com/en-us/data-center/tesla-t4/). Dos tarjetas no se convierten automáticamente en una GPU de 32 GB para una escena. [NVIDIA distingue el acceso a cálculo, gráficos y vídeo](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/docker-specialized.html). Que CUDA detecte la GPU no confirma que el contenedor pueda renderizar con Vulkan y codificar con NVENC. Añadir retraso en OBS tampoco resuelve estas restricciones.

### Dónde haría la prueba

- **En Kaggle**, únicamente para experimentos personales de aprendizaje automático sin fines comerciales. Por ejemplo, comparar dos modelos de sincronización labial con un conjunto de audios de prueba y medir el desfase de boca y voz. Cada sesión debe poder terminar sin afectar al directo.
- **Para el LIVE**, probaría primero un PC Windows con GPU y controladores gráficos compatibles. Ejecutaría allí Unreal, MetaHuman y OBS. Para evaluar específicamente una T4 de alquiler, una candidata de pago es [AWS EC2 G4dn](https://docs.aws.amazon.com/ec2/latest/instancetypes/ac.html) con Windows y [controlador gráfico NVIDIA](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/nvidia-GRID-driver.html). Comprobar antes la compatibilidad de la imagen de Windows y del controlador con las versiones elegidas de Unreal y MetaHuman.
- **Antes de pagar por sesiones largas**, ensayar durante 15 minutos con pelo, labios, manos, teclado y OBS activos a 720 × 1280 y 30 fps. Si se sostienen los 30 fps sin pérdida de sincronía ni acumulación de fotogramas, repetir a 1080 × 1920. Confirmar después la estabilidad durante un ensayo de la duración prevista del LIVE.

## 9. Plan profesional de producción

### Decisión para el estreno

Montaría un programa de entretenimiento dirigido por el creador a través del Candidato C. El creador elige a quién responde, conversa con el público, dirige los cambios musicales e interviene al instante. La IA ordena preguntas, propone respuestas y prepara versos y gestos. Un moderador puede ayudar a filtrar el chat.

Las [normas de monetización de TikTok LIVE](https://www.tiktok.com/live/creators/es-ES/rules_and_guidance/live_monetization_guidelines) contemplan retirar la monetización a emisiones operadas principalmente por IA que carecen de participación significativa del creador. Revisar la versión de la cuenta en Perú. No presupuestar ingresos por regalos. Mantener visible la identificación del personaje virtual y de la voz sintética cuando se utilice.

**Primera comprobación sin gasto.** Abrir el panel de la cuenta y confirmar acceso a LIVE desde ordenador, método de emisión y herramientas de [moderación](https://www.tiktok.com/support/faq_detail?id=7543897461618711045&lang=es). Hacer una grabación vertical de prueba con OBS y el [audio de piano](05_streamer_live/ensayos/Piano_a_pedido_del_chat.mp3). Si falta acceso, seguir trabajando con grabaciones locales.

### Dónde ejecutar el programa

| Opción | Cuándo elegirla | Ensayo de 5 h | Mes con 60 h al aire |
|---|---|---:|---:|
| PC Windows propia | Primera opción si ya hay una GPU adecuada. Especialmente útil para cantar o tocar en vivo sin depender del retorno remoto. | Según equipo | Electricidad y amortización |
| AWS G5.4xlarge · A10G, 64 GiB | Mi elección de alquiler para la primera prueba técnica. Control sobre la estación y sus recursos. | USD 29,83 | USD 200,47 |
| AWS G5.2xlarge · A10G, 32 GiB | Probar después de la anterior si sobran CPU y memoria. Mantiene el modelo de GPU. | USD 25,93 | USD 145,87 |
| Vagon Blaze · A10G, 64 GB | Escritorio administrado si se quiere evitar la configuración de EC2 o falta cuota. | USD 40,84 | USD 314,89 |

**Solo infraestructura.** Ejemplos independientes en Virginia, EE. UU., consultados el 16 de diciembre de 2026. Se incluye un mes de disco de 225 GB incluso para el ensayo. El mes de operación contempla 20 emisiones de 3 h más 30 min por sesión para preparar y cerrar. Suman 70 h de máquina encendida. Se estiman 6 Mb/s de programa durante 60 h y otros 4 Mb/s de escritorio remoto durante 70 h. Son 288 GB de salida antes de franquicias. El ensayo supone únicamente 9 GB de escritorio remoto. Ajustar el tráfico según las mediciones y qué cobre cada proveedor.

Los precios de [EC2 Windows bajo demanda](https://aws.amazon.com/ec2/pricing/on-demand/) proceden del [catálogo regional de AWS](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/us-east-1/index.csv) (CSV grande). G5.4xlarge cuesta USD 2,36/h y G5.2xlarge USD 1,58/h. Se añadieron [gp3](https://aws.amazon.com/ebs/pricing/), [IPv4 pública](https://aws.amazon.com/vpc/pricing/) y transferencia. En Vagon se usaron las [tarifas regionales](https://vagon.io/region-prices) y el [plan con almacenamiento y transferencia](https://vagon.io/cloud-computer/pricing). Medir la conexión desde el lugar de emisión antes de cargar el proyecto.

La [calculadora](05_streamer_live/Presupuesto_Candidato_C.xlsx) incluye también T4 y Vagon Flame. En **Entradas**, añadir cotizaciones de arte, programación, interpretación, voz, IA, licencias e impuestos. Las cifras iniciales de esas partidas son cero porque aún falta cotizarlas. Las cinco horas de ensayo presuponen una escena de prueba disponible. Crear el personaje definitivo es un trabajo aparte.

Como ejemplo de [consumo de API de ElevenLabs](https://elevenlabs.io/pricing/api), 30.000 caracteres con v4 Turbo a USD 0,04 por mil equivalen a USD 1,20. Diez minutos de generación musical a USD 0,15 por minuto equivalen a USD 1,50. El precio final depende del plan, los créditos incluidos y los reintentos. Registrar solo el gasto adicional que corresponda y la suscripción aplicable.

### Montaje recomendado

1. **Estación.** Usar una máquina distinta a la de TikTok Radar. En AWS, comprobar la [cuota regional de instancias G](https://docs.aws.amazon.com/ec2/latest/instancetypes/ec2-instance-quotas.html) y disponibilidad de 16 vCPU para G5.4xlarge. Elegir On-Demand, [Windows y controlador NVIDIA GRID](https://docs.aws.amazon.com/deadline-cloud/latest/userguide/epic-unreal-engine.html) y [Amazon DCV](https://aws.amazon.com/hpc/dcv/) para el escritorio. Probar que la sesión conserve vídeo y audio al reconectar. Apagar la instancia al terminar y controlar el coste del disco persistente.
2. **Personaje.** Primero ensayar con un MetaHuman de catálogo de complejidad similar. Después reconstruir C con la semilla, KF1 y KF3, peinado, barba, dientes, ojos, ropa e iluminación propios. Encargar a un artista técnico el modelo editable y las animaciones de reposo, lectura, saludo y teclado. Exigir una prueba hablando, callado y de perfil antes de cerrar el parecido.
3. **Voz y música.** Para máxima continuidad, el mismo intérprete habla y canta. En remoto, usar auriculares y una guía rítmica local. Medir el desfase en la grabación final. Para automatizar frases, comparar Puck con una voz original o un [clon verificado por su titular](https://elevenlabs.io/docs/help-center/product/voices/voice-cloning/can-i-create-a-professional-voice-clone-of-someone-elses-voice). [Voice Changer v2](https://elevenlabs.io/docs/overview/capabilities/voice-changer) puede convertir canto ya grabado. Exige una interpretación de origen y un ensayo de latencia. Revisar la letra, el audio y los [derechos musicales](https://elevenlabs.io/music-terms) antes de utilizarlos.
4. **Control.** Preparar un panel con cinco acciones para elegir comentario, aprobar respuesta, tocar, cantar y cortar. El corte detiene voz y música, cancela los pedidos en espera y muestra una escena de pausa. Usar un teclado virtual al principio. Cada instrumento adicional necesita su propio trabajo de manos y contactos.
5. **Salida.** Capturar la ventana de Unreal y una sola mezcla de audio en OBS con [NVENC](https://obsproject.com/kb/hardware-encoding). Con clave de emisión habilitada, enviar desde la misma estación a TikTok. Si solo se dispone de LIVE Studio local, ensayar una señal [SRT hacia OBS local](https://obsproject.com/kb/srt-protocol-streaming-guide) y la cámara virtual con audio separado. Verificar las entradas admitidas y medir el retraso adicional antes de usar esa ruta.

### Orden de inversión

- **Primero, comprobar el equipo.** Durante el ensayo de cinco horas, medir rendimiento con escena de prueba, audio y OBS. Si la GPU se satura, reducir carga gráfica. Si falta CPU o RAM, cambiar el tamaño de la estación. Comparar el coste de los perfiles que funcionen.
- **Después, encargar la identidad y la interacción.** Pedir por separado presupuesto del artista de personajes, del programador de Unreal y del integrador de voz y chat. Solicitar el proyecto fuente, los permisos de uso, una instalación reproducible y una grabación de las pruebas de la hoja **Ensayo**.
- **Por último, ensayar un programa completo.** Incluir preguntas sorpresa, un pedido musical que cambie sobre la marcha, caída de voz, pérdida de conexión y recuperación. Mantener el micrófono del conductor y la escena de pausa disponibles. Medir el retraso en otro teléfono. Conservar el equipo más económico que pase esas pruebas.

Si el uso mensual justifica una estación propia, cotizaría como referencia un [Ryzen 9 9950X](https://www.amd.com/en/products/processors/desktops/ryzen/9000-series/amd-ryzen-9-9950x.html), [RTX 5070 Ti de 16 GB](https://www.nvidia.com/es-la/geforce/graphics-cards/50-series/rtx-5070-family/), 64 GB de RAM y SSD NVMe de 2 TB. Es una configuración candidata. La compra dependería de una prueba con la escena final y del coste local en Perú.
