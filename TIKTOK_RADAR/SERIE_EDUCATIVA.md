# TikTok Radar · Paradojas e ingeniería

## Blender y React para los episodios de Karlo

El modo `hybrid` elige planos enteros y busca dedicar cerca del 60 % de la duración a Blender. La apertura y las intervenciones de Karlo conservan su rostro de Blender, la mirada y la articulación de la toma elegida. En escenas con Karlo se pueden superponer gráficos. La duración de la acción manda sobre el porcentaje. La ficha `metadata.json` registra el reparto en `hybrid_plan`.

La cámara, las curvas y los cuerpos se calculan en el mismo reloj de 24 fps. Blender Workbench genera los planos de actuación y guarda cada fuente en `SHxx.blend`. Las maquetas explicativas se dibujan con EGL. React y Remotion montan todas las tomas en `KarloHybrid` y crean la portada en `KarloCover`. El sonido, la música y la pista de subtítulos se integran con FFmpeg. Se mantienen los controles de originalidad, visibilidad, movimiento, audio e inspección editorial antes del envío.

En `DIRECCION_VISUAL.json`, el campo opcional `render_role` admite `actuacion` o `explicacion`. Para un gráfico se puede definir `graphic` con `kind` (`track`, `choice`, `thermal` o `reading`), `title`, hasta dos `labels` y el fotograma local `at` contado desde cero. La traza usa la proyección del sujeto. El rótulo automático `highlight` procede de palabras consecutivas de la narración. El generador preserva la caché verificada de los planos mientras dure el trabajo y retira los intermedios al certificar el vídeo.

El bot entrega el MP4 original como archivo, la portada como imagen y los hashtags en el mensaje del vídeo. Los proyectos, textos, subtítulos e informes permanecen en el archivo de producción.

## Cómo se monta un descubrimiento de Karlo

Las series nuevas de paradojas e ingeniería se escriben en cinco etapas. El público elige una respuesta, Karlo hace una prueba, se ve el resultado, se explica la causa y queda un reto diferente. El guionista apunta a 170–180 palabras antes de añadir el saludo. Presenta una pista visible antes de preguntar y empieza la prueba en la apertura. Puede extender la explicación cuando hagan falta pasos con respaldo. El primer resultado debe empezar en la primera mitad del texto. El auditor contrasta las frases con los pasajes y comprueba que la pregunta final se pueda resolver con lo aprendido.

El auditor lee la narración sin divisiones y señala la primera frase que revela la respuesta. Tiene que coincidir con la frase que abre el resultado para que el cambio visible y la reacción de Karlo ocurran a tiempo. El auditor también debe resolver el reto a partir de lo explicado.

La ficha de investigación guarda los cinco textos. En `metadata.json`, `discovery` conserva la versión aprobada y cada frase de `beats` lleva `discovery_stage`. El montaje comprueba que las marcas de la locución cubren el guion en orden con una sola presentación. Los episodios antiguos conservan su diseño cuando se reanudan.

El auditor debe citar el pasaje que sustenta el resultado, la causa y la respuesta al reto. El motor coteja cada cita con las fuentes enviadas y guarda las tres en `discovery_evidence`. Un dictamen con reservas o sin citas verificables detiene el paso a locución. La pertinencia de cada cita depende del auditor. Si solo se ha documentado cómo funciona el mecanismo, se puede mostrar el paso del reposo al funcionamiento sin atribuirle mejoras de rendimiento.

### Voz y tiempo para pensar

La voz elegida para los descubrimientos nuevos es la **toma italiana B de Puck**. Karlo habla español claro con entonación italiana hasta la pregunta final. Las interjecciones italianas son breves y las preguntas, la causa y el reto deben entenderse por completo en español. El texto del episodio se revisa antes de añadir el saludo grabado.

El objetivo es una media de 150 palabras por minuto. Si está habilitado, se prueba primero Gemini 3.1 Flash TTS, que produjo la mayor parte de la referencia. El cuerpo se sintetiza de nuevo para cada guion y la entonación puede variar. El motor iguala los niveles del saludo y el cuerpo y puede moderar el cuerpo hasta un 4 % antes de medir las palabras. Si la toma queda por debajo de 60,1 s o supera 180 palabras por minuto, pide una segunda lectura del mismo guion con información de la primera. Si ambas fallan, se conserva la toma anterior.

Tras la pregunta de predicción se busca un intervalo de 1,1 s entre palabras. Se amplían hasta dos pausas en huecos de voz comprobados y se desplazan las marcas posteriores. Si no hay un hueco seguro, el audio queda intacto y el perfil registra `unverified`. En `PERFIL_LOCUCION.json`, `direction.reflections` distingue el intervalo entre marcas, el silencio medido y los segundos añadidos.

La [prueba de la balanza con Puck](referencias_tiktok/balanza_descubrimiento/Karlo_balanza_Puck.mp3) dura 66,01 s. Se puede escuchar la pregunta desde el segundo 7,38 y el resultado desde el 30,26. El [guion de prueba](referencias_tiktok/balanza_descubrimiento/GUION.txt) y el [perfil de voz](referencias_tiktok/balanza_descubrimiento/PERFIL_LOCUCION.json) acompañan la toma. Es una referencia de ritmo y sincronización, pendiente de aceptación.

### Seguimiento del experimento

Los nuevos descubrimientos llevan `revision_infantil` en los metadatos. El auditor de guion comprueba si un niño de siete años podría contar la causa tras oír el relato una vez. El reto final debe permitir aplicar esa causa. Los subtítulos procuran mantener juntas las expresiones que identifican una pista y respetan las pausas de voz.

El director guarda en `visual_continuity` el protagonista, la referencia y las piezas reconocibles. Cada plano tiene una acción propia. El motor exige la misma cantidad, forma, color y dimensiones de las piezas identificadas, también al reanudar un montaje. El inspector comprueba que permanezcan visibles.

El auditor examina ambos lados de los cortes, localiza la pista y el resultado en planos concretos y cuenta con palabras sencillas qué ocurrió y por qué. Su dictamen se guarda en `comprension_infantil`. La entrega queda bloqueada si falla la comprensión, aunque los planos aislados se vean bien. Es una evaluación automática. La aceptación del episodio corresponde al usuario.

### Demostración y revisión automática

Cada frase selecciona de una a cuatro palabras consecutivas de la voz. Su marca temporal fija el fotograma de la acción en la maqueta a 24 fps. Una pieza muestra el cambio y otra permite comprobarlo. El plano guarda en `DIRECCION_VISUAL.json` la palabra, el fotograma de la acción y el del resultado en `experiment`. Los índices de cada plano empiezan en cero.

| Movimiento | Qué comprueba el motor |
|---|---|
| Comparación | La cámara y la pieza de referencia quedan fijas. |
| Respuesta | La segunda pieza espera a que llegue la primera. |
| Contacto | Una esfera o caja se detiene en la cara de una caja fija alineada con los ejes. |
| Rodadura | Una esfera avanza en horizontal y gira según la distancia recorrida y su radio. |

En comparaciones y respuestas, las piezas sujetas a la principal pueden compartir su giro y su desplazamiento. El motor admite caída desde el reposo, giro uniforme, frenado y espera. Son relaciones geométricas y trayectorias programadas. Para un mecanismo complejo se sigue necesitando un diseño propio que respete sus restricciones físicas.

El inspector comprueba la visibilidad de las piezas en las claves de movimiento. La revisión contrasta la frase con el inicio, la acción y la consecuencia. Si una segunda pieza responde y Karlo reacciona al resultado, el inspector separa el resultado y el gesto en dos muestras. Una pausa o una nueva locución que cambie el reloj obliga a comprobar de nuevo las marcas de la maqueta.

En las entregas con `discovery`, el monitor y el bot de WhatsApp comprueban que la etapa de cada plano coincida con su frase. Cada fila de `REVISION_VISUAL.json` debe incluir `demostracion_clara` con valor verdadero y una descripción en `evidencia_observada`. Si falta alguno de estos datos se bloquea el envío.

El [fragmento de calibración](referencias_tiktok/balanza_descubrimiento/plano/Karlo_balanza_prueba.mp4) corresponde a «¡Baja el extremo izquierdo!». En la [maqueta](referencias_tiktok/balanza_descubrimiento/plano/maqueta.json) de 39 fotogramas, la barra termina de girar en el fotograma 24 y Karlo abre los brazos después. La [revisión automática](referencias_tiktok/balanza_descubrimiento/plano/control.json) se limita a ese plano de prueba. El fragmento usa la locución sin música y los subtítulos del mismo tramo.

## Plan de trabajo del 8 de diciembre de 2026

1. Conectar AUTO, los dos turnos diarios y los pedidos temáticos al investigador y al auditor de guiones. Registrar la consulta, los artículos y su procedencia por episodio.
2. Conservar las miniaturas 3D, la voz y los subtítulos. Animar geometría original en Remotion y dar al personaje una identidad reconocible.
3. Instalar un calendario en el servidor de Perú (AWS usa UTC), con entrega del documento por WhatsApp y control de fallos.
4. Conservar las dos entregas recientes, sus fuentes y el historial visual. Retirar vídeos de distribución y cachés de montaje antiguos con una lista previa de afectados.
5. Probar las rutas, revisar el render, sincronizar y dejar anotados los resultados.

## Dirección editorial

La referencia de montaje para un tema sencillo es de 61 a 65 segundos. Cuando una explicación requiere encadenar conceptos, desarrollar un ejemplo o interpretar un resultado, el guion puede extenderse. La voz marca la duración del montaje. El control técnico conserva el mínimo superior al minuto y permite que los episodios educativos superen los 65 segundos.

Una paradoja por episodio. El espectador hace una predicción, ve el resultado inesperado y descubre el supuesto que explica la sorpresa. El guion sitúa la pregunta en su contexto histórico si las fuentes lo permiten. Cierra con una idea que el espectador pueda aplicar a otro ejemplo.

En ingeniería se construye una maqueta virtual por etapas. Cada intento cambia una cosa y muestra una consecuencia. Para un avión pueden entrar en juego el ala, el aire y la orientación. Para un cohete se visualizan el intercambio de movimiento y la diferencia entre empuje y dirección, al nivel de principios físicos.

El personaje se llama **Karlo** y se presenta en voz alta al abrir cada vídeo. El primer plano ya muestra el tema mientras dice «Soy Karlo». Los subtítulos siguen esas mismas palabras. Tiene pelo oscuro con un mechón escalonado, ojos cuadrados y un pasador turquesa de dos bloques. Dice «¡Mira esto!» ligado a la pregunta de apertura. Viste una prenda relacionada con el trabajo del día y la menciona en contexto. El personaje puede repetirse. La acción, la puesta en escena y el encuadre se diseñan por frase y se comparan con las entregas anteriores.

Cada episodio transcurre en un lugar distinto donde el fenómeno pueda observarse o explicarse. El desglose guarda el escenario principal y la localización de cada plano. La apertura permite reconocer el lugar. Después, la cámara puede seguir el proceso hacia otras zonas o acercarse hasta una pieza. La arquitectura, el terreno y los objetos de uso deben ayudar a entender qué ocurre. El historial conserva los lugares utilizados para detectar repeticiones aunque cambie el experimento. La revisión del máster contrasta las imágenes con ese recorrido.

**@thevanroblox** se suma a las referencias visuales de la serie. En dos cortos se ve cómo el encuadre pasa de la plaza, la calle o la cancha a la postura de un personaje. Para Karlo, este recurso sirve cuando ver su reacción ayuda a interpretar el experimento. Por ejemplo, si una balanza se inclina hacia el lado inesperado, el encuadre puede reunir el platillo que baja y el gesto de Karlo justo después. El desglose decide en qué frase encaja y diseña el lugar y la acción para ese episodio. [Corto del pueblo](https://www.tiktok.com/@thevanroblox/video/7716275370185526548) · [Corto del partido](https://www.tiktok.com/@thevanroblox/video/7716362711138979073)

La muestra V2 de la balanza dura 4,54 s. Una nueva toma de Puck pronuncia «Soy Karlo». El subtítulo permanece 15 fotogramas más para acompañarla. La balanza baja y Karlo abre los brazos después. La mesa y la pared lisa sirven para revisar el gesto. Al probar la muestra como apertura de una lonja, la revisión rechazó el escenario porque faltaban elementos que identificaran el lugar. V2 está pendiente de aceptación. [Ver V2](referencias_tiktok/Karlo_apertura_muestra_V2.mp4) · [Voz y reconstrucción V2](referencias_tiktok/Karlo_apertura_fuentes_V2.zip)

La muestra V1 y sus fuentes se conservan. El subtítulo escribe «Karlo», pero una escucha comparativa identificó «Carlos» en esa toma. [Muestra V1](referencias_tiktok/Karlo_apertura_muestra.mp4) · [Fuentes V1](referencias_tiktok/Karlo_apertura_fuentes.zip)

Los descubrimientos nuevos usan [«Ciao, amici! Soy Karlo.»](audio_assets/Karlo_presentacion_Puck_IT_B.wav), extraído de la toma B de las cucharas. El saludo dura 2,72 s y se añade una pausa de 0,12 s. Las marcas de la narración se desplazan 2,84 s. El primer plano reúne el saludo, «¡Mira esto!» y la primera acción. Los guiones anteriores que comienzan con [«Soy Karlo.»](audio_assets/Karlo_presentacion_Puck.wav) conservan su presentación y sus tiempos al reanudarse.

## Operación

El usuario autorizó índices académicos alternativos cuando Google Scholar esté inaccesible. El investigador debe identificar los proveedores reales y conservar el expediente antes de sintetizar la voz. El horario inicial usa Perú y dos entregas diarias, siguiendo la frecuencia anterior. Las 18:00 y las 20:30 son ventanas de publicación propuestas; la producción arranca antes. Se envía el documento al WhatsApp configurado para que el usuario publique. Son horas de prueba hasta disponer de las estadísticas de espectadores de la cuenta. [Datos agregados de Buffer](https://buffer.com/resources/best-time-to-post-on-tiktok/)

Los turnos comparten un cerrojo. Los pedidos de WhatsApp quedan en disco y cron los recoge por orden cada minuto. El bot puede reiniciarse durante la espera o el montaje. `!parar` retira los pedidos en espera y pide al turno activo de esta instalación que detenga su propio grupo de procesos.

Si falla el diseño, el montador conserva la voz y los planos verificados. Espera 90 segundos y retoma el desglose. Para una entrega automática nueva que sigue sin máster, el recuperador de cron admite dos intentos diferidos, a partir de 15 minutos y una hora, comprobando guion y voz. También revisa cada 15 minutos los adjuntos pendientes. Las ediciones con el mismo titular se distinguen por las huellas del vídeo y de la portada. Un envío con JPEG recomprimido puede acreditarse por la referencia del paquete incluida en el mensaje.

El bot coteja el MP4 y la portada con sus informes y envía los mismos bytes que comprobó. El monitor guarda en `WHATSAPP_RECIBO.json` la huella SHA-256, el identificador y el acuse de cada adjunto. Un acuse de nivel 1 indica confirmación del servidor de WhatsApp. La lectura en el teléfono y la aceptación editorial se registran por separado.

Si el proceso se interrumpe, el bot puede recuperar la portada por su identificador y el documento por su huella o su recibo histórico. El monitor puede cerrar un pendiente incluso con el bot desconectado si ambos adjuntos coinciden con el recibo y sus revisiones. Un bloqueo de control de calidad termina el turno con error. El registro `~/produccion_radar.log` identifica el turno y `!fallas` muestra la causa.

Cuando la revisión pide ajustes de encuadre o del montaje, el siguiente intento recupera las observaciones, la locución y sus marcas de tiempo de la misma versión. Al certificar un máster se guarda una copia por SHA-256 en `historial_visual/masters/`. Para cotejar el archivo con las entregas se ejecuta `python3 tools/respaldo_masters.py`. La opción `--completar` respalda originales verificados y recupera un MP4 ausente si existe una copia exacta.

## Diagnóstico inicial, antes de instalar el cronograma

Implementación en curso. La nueva IP responde por SSH. El bot y cron están activos. El usuario ubuntu carecía de crontab. Google Scholar devolvió 403 desde AWS y la cuenta de producción carece de clave SerpApi.

### Punto de retoma tras la petición de priorizar Google Scholar

- Sincronizados en las dos copias locales y en ubuntu@3.137.158.128 los cambios iniciales de selección de serie, doble consulta, extracción de pasajes y ficha de investigación. Pasó la prueba existente del expediente académico en local y AWS. Falta validar las dos rutas de extremo a extremo.
- Se comprobó una búsqueda real desde AWS. Google Scholar devolvió HTTP 403, SerpApi sin credencial devolvió HTTP 401 y OpenAlex sí devolvió publicaciones. La prueba del candidato de Braess llegó a revisión de evidencia y falló la exigencia de dos pasajes literales. El piloto se detuvo durante la investigación del candidato siguiente. Sin MP4 nuevo.
- El usuario puede ejecutar en una terminal del servidor `python3 ~/TIKTOK-NEWS/tools/conectar_scholar.py --configurar`. El asistente de terminal oculta la entrada, consulta Scholar a través de SerpApi y guarda la clave en el directorio privado del usuario solo después de obtener un artículo con enlace. Para comprobar después se ejecuta el mismo comando sin el indicador de configuración. La clave se obtiene desde [la cuenta de SerpApi](https://serpapi.com/manage-api-key).
- Próximo trabajo de vídeo: verificar filtrado de evidencia y guion, implementar y revisar presentación/vestuario de Miga y animación de maquetas en Remotion, instalar y verificar ambos turnos, probar entrega a WhatsApp y aplicar la retención. A este corte siguen las entregas anteriores en disco. La R6 continúa como último máster revisado.

### Retoma del 8 de diciembre

- Cron activo y habilitado en AWS. Inicia investigación a las 16:30 y 19:00 de Perú para las ventanas editoriales de 18:00 y 20:30. Revisa documentos pendientes cada 15 minutos. El bot volvió a estado listo tras cargar la actualización.
- La composición Remotion SerieMiga interpreta las geometrías y los movimientos diseñados para cada entrega. La cara, el mechón y el pasador turquesa provienen del modelo común. Las prendas se construyen con cada maqueta. Revisada visualmente una prueba de Miga con chaleco de movilidad.
- Investigación recuperada mediante selección de pasajes por identificador. Braess y el cohete recuperaron fuentes de OpenAlex y generaron voz. Se descartó antes de renderizar el primer guion del cohete por generalizar un límite energético. Se produjo otra locución centrada en un carrito y una pelota. Google Scholar continúa pendiente de la clave privada.
- Tras el envío confirmado se aplica la retención. Las copias locales retiraron 186,4 y 154,0 MiB de medios y cachés. Se conservan las fuentes, las muestras para comparar planos y los proyectos ajenos. La revisión visual automática compara dos momentos de cada plano final con la frase correspondiente y verifica la portada antes de entregar.
- Pilotos en AWS: montaje de paradoja en radar-render-miga.log y preparación de ingeniería en radar-arte-ingenieria.log, ambos en el directorio personal de ubuntu. Las ventanas propuestas deberán contrastarse con la actividad real de seguidores en TikTok Studio.

### Conexión de Google Scholar restablecida

A las 02:20 UTC del 8 de diciembre, la prueba del conector de producción en AWS devolvió el artículo «The braess paradox». Una búsqueda adicional para cada piloto devolvió tres publicaciones con enlaces por tema. Las búsquedas y sus resultados se añadieron a INVESTIGACION.md de ambas entregas. Las fuentes usadas antes para redactar la locución siguen identificadas por separado. La clave privada está disponible para el usuario de producción.

### Relevo de cuenta

El punto de entrada es ESTADO_PROYECTO.md en la raíz del repositorio. Este documento también está en ~/TIKTOK-NEWS/SERIE_EDUCATIVA.md del servidor. La conexión académica pertenece al servicio de producción. Otra cuenta con acceso autorizado al mismo repositorio y servidor puede retomar usando esos archivos, sin copiar claves al chat.

La producción encontró saturación y límites de cuota en algunos modelos de Gemini. Se añadió un esquema de geometría más sencillo, reanudación del diseño de planos y validación de las escenas. Una prueba en AWS generó y validó diez grupos 3D con el esquema nuevo. Los desgloses usados para montar los dos pilotos se prepararon expresamente para las locuciones de Braess y del cohete. Comprobar siempre los recibos de entrega y aceptación al retomar.

### Retomar un render de Karlo interrumpido

Si la carpeta todavía carece de máster, se puede repetir el montaje con su voz y desglose originales. Desde la raíz de TikTok News, sustituir `CARPETA_DEL_EPISODIO` por el nombre de la entrega.

```bash
python3 tools/ejecutar_todo.py --dir entregas/CARPETA_DEL_EPISODIO --skip-flow --no-whatsapp
```

El render conserva los planos en `.render_miga/` mientras el episodio está en curso. Para los planos largos, verifica tramos de 48 fotogramas y reanuda desde el primer tramo pendiente. Comprueba los fotogramas al guardarlos y su SHA-256 al recuperarlos. La duración de una locución MP3 se calcula a partir de sus muestras decodificadas para que AWS y la copia local usen el mismo último fotograma. Una modificación de la escena, su duración o el motor invalida el plano correspondiente. Tras verificar y archivar el máster, el ensamblador retira esa caché y los directorios de montaje abandonados de la misma entrega. El comando deja el vídeo disponible para revisión. Si ya existe el máster, consultar primero `QC_AUDIT_REPORT.json` y `REVISION_VISUAL.json`, ya que ensamblar de nuevo abre otra versión.

Para una corrección visual, la ficha `entregas/<episodio>_AJUSTES.json` indica las acciones que necesitan rediseño. El ensamblador conserva la voz y las marcas de palabra del episodio al preparar esa revisión. La nueva versión incluye la ficha de investigación. El bot ofrece los episodios de la serie cuya revisión visual recomienda conservar todos los planos.

### Calidad visual de las maquetas

El tiempo de render puede aumentar cuando la acción gana claridad. Cada frase necesita una causa que se vea, un cambio reconocible y una consecuencia que permanezca en campo. Una regla fija permite comparar desplazamientos. Un arco o un desplazamiento lateral sirve para descubrir profundidad o una pieza oculta. La cámara puede acercarse a un contacto cuando ese contacto explica la frase.

SerieMiga admite acabados de pintura, goma, tela, madera, cerámica, metal pulido, vidrio y señales. El metal consulta la geometría de la escena para sus reflejos. El vidrio calcula la entrada y la salida del rayo y el color que hay detrás. Las otras superficies usan iluminación de estudio, sombras y, según el material, trama filtrada. La ropa y los gestos de Karlo se articulan en hombros y cuello. En el desglose, `focus` identifica los objetos que tienen que caber juntos por encima de los subtítulos. Los giros de rueda, la deformación y el desplazamiento de las piezas secundarias deben tener una causa visible en el plano.

Las piezas que explican una frase llevan uno o dos acentos de color. Las paredes, el terreno y las aberturas tienen los pigmentos y materiales del lugar. El diseño de cada plano elige el color de la luz principal, el relleno ambiental, el contraluz y la exposición. La nieve, el papel y otras superficies claras pueden conservar su aspecto. En un detalle, el anclaje de la pieza, un conducto o una ventana permiten situar la acción. La revisión identifica esa pista en cada plano del vídeo y comprueba que siga visible en movimiento. Una corrección del mismo episodio se coteja con su máster de origen por separado.

La revisión automática compara tres instantes de cada plano con su frase y examina la portada. En física puede recibir además una comparación del contacto o la liberación y su consecuencia. El turno usa el dictamen del algoritmo para entregar o corregir. La revisión visual manual queda a petición del usuario. Se conservan los másteres, las fuentes y las huellas visuales. La rotación retira copias de inspección y cachés de montaje.

Antes de renderizar, el motor proyecta las piezas protagonistas en cada fotograma y lanza rayos en varios instantes para detectar si otra pieza oculta la evidencia. Puede proteger el encuadre y probar un ángulo próximo sin cambiar la acción ni la voz. Un plano nuevo debe identificar el objeto principal. El campo `proof` permite señalar una parte indispensable, por ejemplo la punta de una flecha. `visibleDuring` delimita cuándo debe verse una pieza que entra o se descubre durante la demostración.

Después del montaje, `REVISION_LOCAL.json` registra encuadre, visibilidad y movimiento medido en la imagen decodificada por encima de los subtítulos. Un fallo bloquea la entrega antes de consultar la IA. Para un montaje nuevo, la auditoría editorial contrasta las imágenes con la frase. Si coinciden el MP4, su portada, el desglose y las frases, se reutiliza la revisión firmada. El bot comprueba que los dos informes correspondan al mismo máster.
