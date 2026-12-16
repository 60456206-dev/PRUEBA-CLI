# TikTok News · Plan de corrección y relevo técnico

**Auditoría del 11 de diciembre de 2026. El commit `c8f8575` incorpora correcciones posteriores al diagnóstico.**

Este documento permite retomar la auditoría sin el chat anterior. El resultado esperado es que un episodio tenga fuentes que respalden lo que se dice, voz y subtítulos completos, planos originales que expliquen cada frase, una portada legible y una entrega al destinatario correcto solo cuando se pidió. La comprobación final tiene que abarcar todo ese recorrido.

Las **141 pruebas de Python y 22 del bot** pasaron en la auditoría previa. Ensayos adicionales revelaron, entre otros casos, una aprobación factual con reservas, un archivo sin imagen aceptado como plano, un dictamen técnico de 100/100 con cero líneas de subtítulos y un envío solicitado por el monitor pese a haberse omitido WhatsApp en el turno. Las mediciones y ejemplos que siguen corresponden a pruebas locales o a inspección de código. El estado del servicio AWS el día de la auditoría quedó sin verificar.

**Ir a la sección** · [Investigación y guion](#editorial) · [Montaje y publicación](#montaje) · [WhatsApp y recuperación](#operacion) · [Historial visual](#historial) · [Pruebas integradas](#pruebas)

## Dónde retomar

### Verificación en el servidor del 12 de diciembre

Se desplegaron las correcciones en `~/TIKTOK-NEWS`. Pasaron 171 pruebas de Python y 27 del bot por copia, sin omisiones. El monitor y el bot aplican los controles de escenario de Karlo a su serie. Las noticias con el mismo presentador se validan con el dictamen de noticia y los cortes del montaje. El monitor y la portada verifican que los planos contengan imagen. Los pedidos ilegibles se conservan para revisión. Un reintento dañado queda bloqueado y permite comprobar el siguiente. La recuperación tras reconexión consulta el chat directo del titular y admite la lectura del contador sin cargar la ficha completa.

Los dos recorridos de integración se completaron en una copia aislada. Se simularon las fuentes, las respuestas de los modelos, el cuerpo de la voz, la imagen de los planos y el transporte. La mezcla, el montaje de prueba, los subtítulos, la portada, la decodificación, las huellas, el respaldo y el control técnico usaron archivos reales. En la serie se verificaron dos fuentes, 14 planos y cero envíos. En RSS se descartó una suscripción, se corrigió una causa sin fuente y se obtuvo un solo acuse de paquete simulado para 18 planos, con identificadores del vídeo y de la portada. Los dos ensayos rechazaron subtítulos vacíos y detectaron la repetición del primer plano.

El siguiente turno programado permitirá comprobar los proveedores, el render final y los acuses reales. El resto del documento conserva el diagnóstico y las pruebas de referencia previas al despliegue.

### Verificación local posterior a `c8f8575`

| Ficha | Caso reproducido | Resultado de la corrección local |
|---|---|---|
| O2 | Reanudar un diseño con `--no-whatsapp` podía reactivar una orden de envío anterior. | El reintento conserva la decisión al volver a ejecutarse desde cron. Con el envío omitido se observaron cero llamadas al transporte y cero recibos. Con envío autorizado se observó un envío y un recibo. Una ficha dañada o una identidad distinta también retiran los avisos pendientes cuando se pide omitir WhatsApp. |
| E3 | Una página de pago podía aportar como cita un párrafo de una noticia vecina. | El extractor limita la búsqueda al cuerpo editorial seleccionado. El ensayo conserva el texto de un artículo accesible y descarta las páginas de suscripción con tarjetas relacionadas. |
| M3 | El montaje y el control de calidad todavía elegían planos por tamaño de archivo. | Flow, el montaje FFmpeg, la línea de tiempo de Remotion y el control de calidad comparten la lectura de fotogramas. En la prueba, aceptaron un vídeo mudo de dos segundos y descartaron un MP4 más grande que solo contenía audio. |
| O3 | Un registro de progreso truncado detenía el lector de la cola en el mismo pedido. | El trabajador conserva el pedido en `.revision`, identifica el registro dañado y deja disponible el pedido siguiente. Se comprobaron el contenido original conservado y cero llamadas a producción para el pedido afectado. |

**Resultado local del 11 de diciembre.** Pasaron 167 pruebas de Python y 26 del bot, con cero fallos y cero omisiones. La comprobación rápida del plan también devolvió los tres resultados esperados. Para reproducir la suite de montaje se usaron los audios WAV de Git LFS, las cuatro pistas locales `*_64S_FULL.mp3` de la instalación y las dependencias de `motion_engine`. Los ensayos de entrega usaron transporte simulado.

Queda por comprobar un episodio de Karlo y una noticia RSS desde la selección hasta el paquete final en una misma ejecución por episodio. Contrastar en cada entrega las fuentes, la voz, los subtítulos, la portada y los acuses. Los dos recorridos y los casos de rechazo se detallan en [Pruebas integradas](#pruebas).

### Copias y rutas

- En el repositorio compartido, la raíz del motor es `TIKTOK_RADAR/`. En la copia independiente de `TIKTOK-NEWS` es la raíz del repositorio. Los enlaces y comandos de este documento parten de la raíz del motor. Si se recibe el Markdown suelto, buscar los mismos archivos y símbolos allí.
- Leer primero `ESTADO_PROYECTO.md` en la raíz de cada repositorio y las reglas de su `AGENTS.md`. La dirección editorial de Karlo, las dos series y los acuerdos de revisión están en [Serie educativa](SERIE_EDUCATIVA.md). El calendario que llama al motor está en [cron](tools/crontab_2videos_peru.tab).
- En la auditoría, los commits locales de referencia eran `8f95595` en `PRUEBA-CLI` y `17cad6b` en el repositorio independiente. **Había cambios locales**, entre ellos piezas de la cola y los reintentos. Se cotejaron los archivos de trabajo. Para retomar, revisar `git status --short --branch`, el diff y los archivos sin seguimiento de cada copia antes de aplicar los cambios. Un checkout de esos commits por sí solo puede tener otra lógica.
- El orquestador normal es `produce_single_genre` en [ejecutar_todo.py](tools/ejecutar_todo.py). El flujo editorial empieza en [pipeline_autonomo.py](tools/pipeline_autonomo.py). El ensamblador público llama a [original_episode.py](tools/original_episode.py). Seguir ambas variantes: las series educativas de Karlo y las noticias RSS del modo `news_25d`. Una prueba de una sola variante puede ocultar un defecto de la otra.
- Mantener separados el dictamen técnico, el editorial visual, la orden de enviar, el acuse de WhatsApp y la aceptación del usuario. Cada uno responde una pregunta distinta. El proyecto entrega el paquete para publicación por el usuario. La revisión visual ordinaria de TikTok Radar corresponde al algoritmo.

## Orden de implementación

Los identificadores de las fichas son estables para repartir el trabajo. El orden siguiente es una propuesta. Las tres primeras filas cubren riesgos de acceso, envíos involuntarios y contenido incorrecto.

| Orden | Fichas | Resultado comprobable |
|---|---|---|
| 1 | O1, O2 | El bot reconoce al propietario y las rutas automáticas respetan la decisión de envío. |
| 2 | E1–E4, E6 | Solo pasa a locución un guion respaldado por evidencia recuperada. Una reserva del auditor da lugar a corrección. |
| 3 | M1–M3, M5, M6 | Los controles detectan voz truncada, subtítulos ausentes y planos sin vídeo. Un rechazo conserva su causa y su informe. |
| 4 | O3–O5, M4 | Una caída conserva la identidad del pedido. Un plano repetido se rediseña. El estado del turno explica qué ocurrió. |
| 5 | E5, M7, M8 | AUTO llega a candidatos válidos. La portada cabe en el recorte editorial y el texto de publicación conserva los hechos del episodio. |
| 6 | M9, M10, O6 | Las opciones de montaje surten efecto, se identifica la voz utilizada y transcribir una nota permite seguir atendiendo al bot. |

Las secciones de historial y pruebas integradas cierran el plan. Los ejemplos de corrección son propuestas de implementación. Se puede elegir otra si conserva los contratos y pasa los casos de aceptación.

<a id="editorial"></a>

## Investigación, selección y guion

### E1 · Un tema manual puede obtener el distintivo de verificación sin fuentes

**Evidencia.** En la auditoría se pidió un tema libre ajeno al catálogo y a las series de Karlo. Con Wikipedia y los índices académicos simulados sin resultados, la ficha devolvió cero trabajos, `fetched_ok=False` y «✓ ESTUDIO · CIENCIA VERIFICADA». `research_manual_curiosity` construye `verified_fallback_facts` con la propia petición. `_build_verified_edutainment_item` puede formar una URL a partir de la consulta. El guionista admite un expediente con cualquier texto y una clave de servicio. [Tema manual y construcción de la ficha](tools/edutainment_researcher.py#L850) · [Condición que habilita la redacción](tools/scholar_researcher.py#L657)

**Corrección propuesta.** Mantener la pregunta y las notas editoriales como instrucciones. Identificar como evidencia los pasajes que tienen una procedencia comprobable y conservar juntos el texto, su URL y el proveedor. Un tema libre sin evidencia debe devolver un error editorial identificable antes del distintivo, el guion y la voz. El catálogo tiene entradas con guion ya revisado y fuentes explícitas que requieren su propia prueba de compatibilidad. Las series ya piden dos trabajos pertinentes con pasajes identificados. [Selección de ruta](tools/edutainment_researcher.py#L899) · [Investigación de las series](tools/serie_educativa.py#L61)

**Prueba de cierre.** Invocar `select_verified_curiosity` con pilar E1, un tema ajeno al catálogo, respuestas vacías de búsqueda y extracción, y un historial temporal. En el orquestador, comprobar cero llamadas al guionista y al sintetizador. Repetir con un extracto pertinente y su URL devuelta por el proveedor. El expediente debe conservar ambos y permitir la redacción. Añadir un caso con un guion de catálogo revisado. [Prueba existente de investigación manual](tests/test_pipeline_tools.py#L1561)

### E2 · El auditor acepta aprobaciones parciales o contradictorias

**Evidencia.** `_parse_audit_verdict` inspecciona la primera línea y acepta prefijos de «RESPALDADO». En la auditoría aceptó «RESPALDADO parcialmente» y una primera línea «RESPALDADO» seguida de «REVISAR: la cifra final carece de fuente». El texto llega a la salida del guionista al obtener esa aprobación. [Intérprete](tools/scholar_researcher.py#L601) · [Uso del dictamen](tools/scholar_researcher.py#L715)

**Corrección propuesta.** Definir un formato inequívoco de aprobación para la respuesta completa. Por ejemplo, aceptar la palabra acordada como respuesta íntegra tras normalizar espacios y el formato Markdown admitido. Mantener el motivo cuando el auditor pide corregir. Ante observaciones, contradicción o respuesta ilegible, usar el ciclo de reparación existente y volver a auditar el texto corregido.

**Prueba de cierre.** Cubrir las dos respuestas anteriores, una vacía, un rechazo con motivo y una aprobación limpia. En el flujo completo, hacer que el auditor rechace la primera versión, señale una cifra y apruebe la segunda después de eliminarla. Si agota las correcciones, debe detenerse antes de locutar. [Prueba existente de autorreparación](tests/test_pipeline_tools.py#L1953)

### E3 · Un aviso de suscripción puede pasar por cuerpo de una noticia

**Evidencia.** Un HTML simulado con un aviso comercial de unos 120 caracteres produjo `fetched_ok=True`. La cita se extrajo del mismo aviso y después se encontró en el texto descargado. Ambas comprobaciones pasaron pese a que el supuesto artículo no explicaba el titular. [Extracción de párrafos](tools/news_radar.py#L675) · [Estado de la descarga](tools/news_radar.py#L839) · [Selección del artículo](tools/pipeline_autonomo.py#L750)

**Corrección propuesta.** Distinguir descarga HTTP correcta, cuerpo editorial disponible y pasaje pertinente. Mejorar la selección de párrafos y evaluar si el texto restante trata el hecho del titular. Si solo hay suscripción, navegación o resumen RSS, registrar la razón y probar el siguiente candidato disponible. Cuando un artículo incluya un aviso junto a sus párrafos reales, conservar los párrafos editoriales.

**Prueba de cierre.** Entregar a `fetch_full_article_context` mediante transporte simulado tres páginas con URL de artículo válida. La primera contiene solo un aviso largo, la segunda un artículo con un aviso al pie y la tercera un cuerpo sobre otro suceso. Solo la segunda debe aportar su cita al guionista. Con todos los candidatos rechazados, comprobar que el proceso termina antes de generar voz. [Pruebas del extractor](tests/test_pipeline_tools.py#L1165) · [Fallo antes del guion](tests/test_turnos_radar.py#L36)

### E4 · Un guion de noticias puede aprobarse únicamente por su longitud

**Evidencia.** En modo `news_25d`, una respuesta simulada de 225 palabras en inglés sobre otro asunto se aceptó después de una sola llamada al modelo. `generate_dynamic_news_script` solicita el contenido correcto en el prompt, pero la decisión final de devolver el texto se basa en que tenga al menos 205 palabras. Este problema es independiente del auditor educativo de E2. [Guionista de noticias](tools/pipeline_autonomo.py#L170) · [Condición de salida](tools/pipeline_autonomo.py#L255)

**Corrección propuesta.** Comprobar el guion definitivo después de cualquier expansión o recorte. Revisar idioma, correspondencia con el hecho, atribución y apoyo para cifras, causas y desenlace. El auditor debe recibir el cuerpo y la cita admitidos en E3. Una contradicción debería producir una observación concreta y permitir una corrección acotada. Si se agotan los intentos, registrar la causa e interrumpir antes de sintetizar.

**Prueba de cierre.** Usar un artículo inventado en español y respuestas del proveedor simuladas. Rechazar un guion largo ajeno al tema y otro en español que atribuye una causa ausente. Aprobar una versión que atribuye correctamente el dato y expresa la incertidumbre de la fuente. Contar las llamadas al TTS y comprobar que solo el texto aprobado lo alcanza. La prueba previa de condensación verifica longitud con palabras sintéticas. Separar ese contrato de la certificación factual. [Prueba de condensación](tests/test_pipeline_tools.py#L1146)

### E5 · AUTO repite las consultas RSS y puede perder la segunda noticia válida

**Evidencia.** `get_daily_4_genres` pide un solo candidato para cada uno de los cuatro géneros. Cada llamada a `get_top_news_by_genre` vuelve a recorrer los feeds. Con los 20 feeds de la auditoría se contaron 80 llamadas a `fetch_feed`. En un ensayo con la primera página de G4 inaccesible y la segunda verificable, AUTO terminó con «Sin artículo verificable». Elegir G4 directamente sí alcanzó la segunda noticia. [Barrido RSS](tools/news_radar.py#L620) · [Selección por género](tools/news_radar.py#L961) · [Selección AUTO](tools/pipeline_autonomo.py#L739)

**Corrección propuesta.** Obtener una colección de noticias por decisión y reutilizarla al clasificar los géneros. Conservar suficientes candidatos ordenados hasta encontrar el puesto solicitado entre los verificables. Respetar la deduplicación por noticia y enlace, la prioridad de incidentes de aviación y el significado actual de `--rank`. Revisar también `SLOT_2`, que consulta varios géneros. Hay consumidores de `get_daily_4_genres` que esperan un diccionario con un elegido por género. [Contrato del selector diario](tools/news_radar.py#L1001)

**Prueba de cierre.** Sustituir `fetch_feed` y el enriquecimiento por respuestas fijas. Contar exactamente una consulta por feed configurado en esa decisión. Con primer artículo fallido y segundo válido, AUTO debe seleccionar el segundo. Un enlace repetido debe contar una sola vez para el rango. Dos decisiones independientes deben poder obtener noticias nuevas. [Pruebas de clasificación](tests/test_pipeline_tools.py#L206) · [Pruebas de turnos y fuentes](tests/test_turnos_radar.py#L36)

### E6 · La deduplicación de estudios descarta el resumen que necesita la serie

**Evidencia.** Scholar devolvió dos títulos con fragmentos cortos y OpenAlex aportó los mismos dos trabajos con resúmenes útiles. `fetch_scholar_dossier` conservó la primera ficha de cada título y descartó la segunda antes de ordenar por calidad del resumen. La serie acabó rechazando el episodio porque carecía de dos pasajes verificables. La clave actual se recorta a 60 caracteres del título normalizado. [Combinación de resultados](tools/scholar_researcher.py#L451) · [Selección de pasajes](tools/serie_educativa.py#L61)

**Corrección propuesta.** Reconciliar las fichas por DOI cuando esté disponible y por identidad bibliográfica suficientemente precisa en los demás casos. Elegir el extracto pertinente y conservar su procedencia al integrar metadatos de otro proveedor. Evitar que una coincidencia parcial de título fusione dos estudios distintos. En la serie, seguir contando estudios distintos y conservar los pasajes literales seleccionados.

**Prueba de cierre.** Simular los dos proveedores, las dos obras y la selección de pasajes por índices. Esperar dos estudios, dos pasajes y la procedencia correcta. Invertir el orden de llegada debe conservar la evidencia útil. Dos fichas del mismo estudio siguen contando como uno. Dos DOI distintos con un prefijo largo de título común deben permanecer separados. [Prueba existente del expediente OpenAlex](tests/test_pipeline_tools.py#L1669)

<a id="montaje"></a>

## Montaje, locución y certificación

### M1 · Una toma incompleta supera el minuto con relleno

**Observación reproducida.** Se sustituyó el proveedor de voz por una pista local de 10 s con la última marca al final y se ejecutó el ajuste real de FFmpeg. La función devolvió 61,50 s. La última palabra acababa en 10,417 s, dejando 51,08 s sin locución. El ajuste de tempo tiene límite, pero el relleno posterior se calcula como la diferencia completa hasta 61,5 s. Por separado, el control técnico registró un silencio de 12 s y dio 100/100 al suministrarle valores válidos para las demás mediciones. Son pruebas de componentes. La música puede ocultar la falta de voz en la mezcla. [Ajuste de voz](tools/pipeline_autonomo.py#L589) · [Medición del audio](tools/video_qc_inspector.py#L179) · [Veredicto técnico](tools/video_qc_inspector.py#L365)

**Cambio propuesto.** En `synthesize_voiceover`, validar la cobertura de voz antes del relleno. Contrastar duración decodificada de la toma, primera y última palabra, cobertura del guion y pausas previstas en el montaje. Permitir una cola breve de cierre y documentar el máximo elegido con ejemplos reales. Si harían falta decenas de segundos, pedir una nueva toma o detener la producción con una causa precisa. Guardar en el informe cuánto duró la voz y cuánto relleno se añadió. Hacer que el evaluador tenga en cuenta esa evidencia y distinga una pausa editorial documentada.

**Prueba de cierre.** En un directorio temporal, repetir el caso de 10 s con el proveedor simulado. Toda salida certificada debe tener voz suficiente para ese guion. Añadir controles con una toma válida cerca del minuto, otra de más de 65 s para una explicación educativa y una con música después de la última palabra. Revisar la expectativa de `test_synthesize_voiceover_guarantees_monetizable_duration`, que hoy considera suficiente alargar una pista silenciosa. [Prueba existente](tests/test_pipeline_tools.py#L407)

### M2 · Los subtítulos pueden omitir parte de la locución

**Observación reproducida.** Con el guion «uno dos tres cuatro cinco seis siete ocho nueve diez» y marcas solo para las siete primeras palabras, el ASS perdió «ocho nueve diez». `generate_kinetic_ass` acepta una fracción de las marcas y toma sus palabras como texto a mostrar. `build_kinetic_caption_bursts` usa la misma condición para Remotion. El control de calidad cuenta las líneas de diálogo, pero su puntuación puede llegar a 100/100 con cero líneas. [Subtítulos ASS](tools/ensamblador_final.py#L339) · [Subtítulos Remotion](tools/ensamblador_final.py#L495) · [Inspección editorial](tools/video_qc_inspector.py#L321)

**Cambio propuesto.** Usar el guion final, incluida la presentación de Karlo, como origen de las palabras. Alinear las marcas al guion, admitiendo diferencias de puntuación, mayúsculas y representaciones equivalentes. Cuando falte un tramo, recuperar sus tiempos con las marcas de oración o la alineación acústica existentes. Si la alineación resulta inviable, comunicar el tramo afectado y detener la certificación. Aplicar el mismo criterio a ASS y a las ráfagas de Remotion. En el QC comprobar texto, orden y tiempos sobre la representación que utiliza realmente cada motor. Para ASS, interpretar las etiquetas de estilo y las repeticiones empleadas para resaltar palabras.

**Prueba de cierre.** Ejecutar ambas rutas con el ejemplo de diez palabras. La salida recupera las diez en orden o da una causa explícita de bloqueo. Añadir marcas de longitud correcta con palabras distintas, tiempos invertidos, una oración sin marcas y un ASS vacío. Con marcas completas, «Soy Karlo» queda sincronizado y el QC aprueba el montaje válido. [Pruebas de las dos salidas](tests/test_pipeline_tools.py) · [Continuidad de la presentación](tests/test_serie_miga.py#L94)

### M3 · Flow acepta un archivo de audio como plano terminado

**Observación reproducida.** Un MP4 de cuatro segundos con una sola pista AAC, de 64.812 bytes, dio `True` en `verify_mp4`. El comando filtra por vídeo pero pide `format=duration`, un dato del contenedor. El mecanismo de reanudación cuenta ese archivo como plano ya resuelto. [Verificación](tools/flow_generator.py#L200) · [Selección de planos pendientes](tools/flow_generator.py#L1133)

**Cambio propuesto.** Exigir un flujo de vídeo con dimensiones válidas y duración de imagen suficiente. Aprovechar las utilidades de duración existentes cuando el contenedor omita la duración individual. Verificar que se pueden decodificar los fotogramas del clip corto antes de reutilizarlo. Admitir los planos fuente válidos sin audio y las distintas resoluciones que normaliza el montador. Aplicar la misma comprobación a la descarga y al arranque después de una interrupción. [Utilidades de duración](tools/media_timing.py)

**Prueba de cierre.** Generar en una carpeta temporal el MP4 solo de audio con FFmpeg y otro con vídeo válido sin audio. El primero queda pendiente y el segundo se reutiliza. Probar también un clip truncado y un contenedor cuya pista de sonido dura más que su imagen. Ejecutar los casos con el verificador real, pues la prueba de rotación de perfiles sustituye esa función por un doble. [Prueba de rotación](tests/test_pipeline_tools.py#L801)

### M4 · La detección de un plano repetido detiene el turno sin rediseñarlo

**Observación reproducida y consecuencia por lectura.** Dos juegos de muestras iguales provocaron un `ValueError` en `check_pictures`. La excepción sale de `certify` fuera del circuito de ajuste visual. En las series, `assemble` ya ha guardado el desglose en disco. Sin observación de rechazo, la siguiente ejecución puede recuperar el mismo desglose y encontrar otra vez la coincidencia. [Comparador](tools/visual_originality.py#L179) · [Certificación](tools/original_episode.py#L263) · [Recuperación del desglose](tools/original_episode.py#L387) · [Reintentos del turno](tools/ejecutar_todo.py#L198)

**Cambio propuesto.** Distinguir la coincidencia visual de los errores de lectura o decodificación. Entregar al mecanismo de corrección el ID del plano, la frase afectada y la referencia que se parece, tanto si pertenece al propio vídeo como al historial. Vincular el rechazo a la versión concreta, conservar voz y marcas, e invalidar la escena y los clips afectados. Verificar que el nuevo diseño ofrece otra acción o puesta en escena para esa frase y contrastar su encuadre y estrategia con el plano rechazado. Un cambio aislado de ángulo, color o vestuario sigue contando como repetición. Consumir el presupuesto de reintentos existente y dejar un motivo si se agota. [Paquete de corrección](tools/original_episode.py#L99) · [Reintento del ensamblador](tools/ensamblador_final.py#L2179)

**Prueba de cierre.** En un historial temporal, preparar una coincidencia inequívoca y un rediseño distinto. Verificar que el diseñador recibe la observación, que el segundo intento usa el nuevo plano y que se conservan la voz y su temporización. Repetir dentro del mismo episodio y después de reiniciar el trabajador. Si todos los intentos repiten el plano, debe quedar bloqueado con el ID y la causa, sin archivar ese montaje como aprobado. [Pruebas de originalidad](tests/test_visual_originality.py) · [Pruebas de recuperación](tests/test_reintento_visual.py)

### M5 · Las noticias fuera de la serie omiten la revisión semántica del vídeo y la portada

**Comportamiento por lectura.** `certify` invoca la revisión de imágenes final únicamente al existir `meta.serie`. Para otras entregas el QC guarda las huellas del MP4 y la portada. El monitor y el bot pueden admitirlas con ese informe. Además, ambos descartan actualmente una entrega sin serie si encuentran los informes visuales reservados a la serie. Modificar solo el productor dejaría paquetes nuevos bloqueados durante el envío. [Certificación](tools/original_episode.py#L254) · [Huellas en el QC](tools/video_qc_inspector.py#L314) · [Monitor](tools/whatsapp_monitor.py#L154) · [Bot](whatsapp_bot/bot_helpers.js#L78)

**Cambio propuesto.** Incorporar a las noticias un dictamen automático que reciba fotogramas representativos de cada plano, su frase, el titular y la portada. Comprobar correspondencia, legibilidad y originalidad con el historial disponible. Separar los criterios comunes de los específicos de Karlo, como el gesto o la prenda. En noticias antiguas puede faltar un desglose 3D, de modo que llamar directamente a `revision_miga.verify` con metadatos incompletos también fallaría. Vincular el dictamen a los bytes de ambos archivos y actualizar conjuntamente productor, lector Python y lector Node. Documentar cómo reauditar un paquete anterior antes de un nuevo envío y cómo reconocer sus recibos históricos válidos. [Entradas del revisor de la serie](tools/revision_miga.py#L119)

**Prueba de cierre.** Con transportes y revisor simulados, preparar noticias con QC técnico válido. Una imagen ajena a la frase, una portada ilegible, un dictamen de ajuste o un informe perteneciente a otro archivo impiden el envío. El paquete correcto supera ambos lectores y el reintento respeta los acuses existentes. Añadir un caso de serie con todos los controles específicos y otro de noticia anterior. [Recuperación en Python](tests/test_whatsapp_recovery.py) · [Validación en Node](tests/test_bot_helpers.test.js)

### M6 · Un fallo de calidad puede perder el informe y convertirse en un error genérico

**Comportamiento por lectura.** Si `run_full_qc` devuelve `FAIL`, `certify` lanza `ValueError` desde la carpeta temporal de montaje. Al salir, `assembly_workspace` retira esa carpeta. El registro de `blocked_qc` en `produce_single_genre` se ejecuta después de recibir un máster del montador. En este camino recibe la excepción y el manejador exterior puede registrar `failed`, con el detalle del QC ya fuera de disco. [Carpeta temporal](tools/original_episode.py#L117) · [Rechazo](tools/original_episode.py#L265) · [Estado específico](tools/ejecutar_todo.py#L223) · [Estado genérico](tools/ejecutar_todo.py#L395)

**Cambio propuesto.** Guardar de forma atómica, antes de retirar el temporal, un informe de ese intento con causa, métricas, huella del máster inspeccionado e identificador de versión. Si ya hay un máster aprobado, conservar intactos su informe y sus recibos y guardar el intento rechazado aparte. Propagar un error de calidad distinguible hasta el orquestador y registrar `blocked_qc` mientras el turno conserva el cerrojo. Evitar que el monitor confunda el rechazo con un paquete nuevo listo para enviar. Mantener la limpieza del resto del montaje temporal.

**Prueba de cierre.** Recorrer el montador real en un directorio temporal, simular únicamente el resultado técnico `FAIL` y atravesar el manejador del turno. Verificar código de salida de error, estado específico, causa legible, informe consultable después de limpiar el temporal y cero entregas del paquete. Con un máster anterior, cotejar sus huellas después del rechazo. Ejecutar además el camino positivo con QC aprobado. Un doble que devuelve directamente un MP4 marcado como fallido cubre otra rama. [Pruebas del orquestador](tests/test_pipeline_tools.py#L522) · [Conservación del máster anterior](tests/test_visual_originality.py#L130)

### M7 · La primera línea del título desaparece al recortar la portada de Karlo

**Evidencia medida.** El proyecto prevé una portada vertical de 1080 × 1920 y un recorte central de proporción 3:4. A 1080 píxeles de ancho, el recorte tiene 1440 de alto y abarca desde `y=240` hasta antes de `y=1680`. En `make_cover`, la primera línea empieza a dibujarse en `y=165`. Con la fuente que usa el programa, los píxeles de «LA TURBINA» ocupan de `y=184` a `238`. Se pierde la línea entera en el recorte definido por el proyecto. La revisión actual reduce el JPEG vertical completo. [Contrato de portada](tools/generador_portada.py#L3) · [Composición](tools/original_episode.py#L128) · [Imagen examinada por el revisor](tools/revision_miga.py#L251)

**Corrección propuesta.** Calcular el rectángulo útil a partir del tamaño real y medir las cajas de texto, tildes, fondos y márgenes con la tipografía efectiva. Distribuir las líneas dentro del área común a ambos formatos. Para títulos largos, envolver y ajustar el tamaño respetando el título editorial y su legibilidad. Entregar al revisor automatizado la vista completa y el recorte calculado del **mismo JPEG final**. Evitar que una portada recompuesta después herede una revisión anterior.

**Prueba de cierre.** En una carpeta temporal, aplicar el diseño a «LA TURBINA», a una pregunta de varias líneas y a una que incluya tildes y signos de apertura. Comprobar que los límites de cada línea y su fondo caben en el recorte. Probar además una imagen donde colocar el título en el centro taparía la pieza que explica el episodio. El revisor debe poder pedir ajustes de composición. Conservar un caso de título corto que ya cabía y verificar que el informe se vincula al SHA-256 del JPEG entregable. [Pruebas de portada existentes](tests/test_pipeline_tools.py#L1811)

### M8 · La descripción de TikTok puede añadir hechos y etiquetas ajenos al episodio

**Evidencia reproducida.** Para «La paradoja de los cumpleaños» en E4, `generate_tiktok_hashtags` añadió «Datos físicos reales», `#oceano` y `#astronomia`. Para «Se inaugura una terminal de pasajeros» en G1, afirmó que peritos analizaban parámetros de vuelo y añadió `#accidenteaereo` y `#boeing`. Las afirmaciones salen de plantillas por género. El texto pasa a `metadata.json`, a `HASHTAGS_TIKTOK.txt` y al proceso que prepara el mensaje para el usuario. [Plantillas E4 y G1](tools/generador_portada.py#L121) · [Exportación del paquete](tools/original_episode.py#L161) · [Lectura en el bot](whatsapp_bot/bot.js#L216)

**Corrección propuesta.** Tomar el título revisado y los hechos del guion aprobado como base del texto. Reservar etiquetas específicas, marcas, accidentes, investigaciones y atribuciones para episodios que los sustenten. Si el generador sólo recibe título y género, producir un texto neutro y fiel con esa información. Hacer que el primer guardado de metadatos y la preparación final de la portada usen el mismo resultado o los mismos datos revisados. Conservar la carga de paquetes históricos con los campos que ya existen. [Primer guardado](tools/pipeline_autonomo.py#L855) · [Exportación por el generador de portadas](tools/generador_portada.py#L816)

**Prueba de cierre.** Ejecutar los dos títulos de la evidencia y comprobar el texto completo, las etiquetas y la copia que leería el bot. En el primer caso debe reconocerse la probabilidad o el tema de los cumpleaños. En el segundo, la inauguración. Como control positivo, proporcionar un artículo de investigación aeronáutica que sí identifique un fabricante y comprobar que se admiten hechos y etiquetas respaldados. Repetir con una fuente o un subtipo desconocido.

### M9 · Las opciones de reconstrucción y limpieza se pierden en el ensamblador

**Evidencia reproducida en la llamada interna.** La CLI acepta `--force-rebuild` y `--clean-cache`, pero `assemble_final_video` invoca `assemble` con los mismos argumentos en ambas modalidades. En el camino de montaje legado se pasan ambas opciones como verdaderas. En las series se pueden recuperar planos firmados de `.render_miga/`. Un usuario puede pedir un render nuevo y recibir un resultado reutilizado durante una reanudación. [CLI y ensamblador](tools/ensamblador_final.py#L2173) · [Invocación del montador legado](tools/original_episode.py#L453) · [Caché por plano](tools/miga.py#L397)

**Corrección propuesta.** Propagar las opciones desde la CLI en la primera llamada y en las llamadas tras una corrección visual. Definir su efecto por ruta: la reconstrucción fuerza el trabajo de render solicitado aunque ya haya clips válidos. La limpieza afecta a temporales de esa ejecución. Respetar la retirada ordinaria de temporales tras certificar, el paquete de reintento que todavía se necesita y la conservación de fuentes y másteres. En el camino legado, distinguir la reconstrucción necesaria por trabajar en una carpeta nueva de la reconstrucción pedida expresamente.

**Prueba de cierre.** Simular un episodio interrumpido con dos clips válidos y contar llamadas al renderizador. Al reanudar ordinariamente se aprovechan los clips aptos. La reconstrucción forzada vuelve a renderizarlos. Comprobar ambas banderas por la entrada pública y en un reintento. Verificar con archivos testigo que la limpieza posterior al éxito conserva las fuentes, el máster, las huellas y las otras entregas. Si el turno falla, debe poder explicar y retomar su estado. [Pruebas de caché y renders parciales](tests/test_serie_miga.py#L388)

### M10 · El saludo y el cuerpo de Karlo pueden usar voces distintas

**Evidencia por lectura de código.** `generate_presented_speech` une la grabación revisada «Soy Karlo» de Puck con la síntesis del cuerpo. Si falla Gemini, `generate_speech` admite Edge con la voz Andrew según la configuración auditada. El perfil de la ficha se construye con los valores configurados, de modo que no identifica al proveedor que terminó la toma. La auditoría no atribuyó este cambio de voz a ningún episodio publicado. [Montaje del saludo](tools/audio_generator.py#L523) · [Orden de proveedores](tools/audio_generator.py#L1417) · [Perfil en los metadatos](tools/pipeline_autonomo.py#L883)

**Corrección propuesta.** Guardar para cada toma el proveedor y voz efectivos del saludo y del cuerpo, junto a la identidad del audio. Conservar el contrato de las funciones que devuelven la duración. Para la serie que requiere Puck, priorizar una toma coherente con el saludo revisado. Si no se obtiene, devolver una incidencia identificable para reintento. Si el proyecto admite otra voz para una modalidad determinada, exigir coherencia durante la locución y describir esa modalidad en la ficha. Mantener el respaldo normal de los formatos que ya lo permiten.

**Prueba de cierre.** Simular éxito de Puck, fallo de Puck con éxito de Edge y fallo de todos los proveedores. Verificar las marcas del saludo y de la primera palabra del cuerpo, el perfil que se publica y la conservación de la toma anterior cuando falla la generación. Un paquete antiguo con sólo preferencias de voz debe seguir leyéndose y debe distinguirse de uno con proveedor efectivo conocido. [Pruebas del saludo](tests/test_serie_miga.py#L94) · [Pruebas del respaldo de voz](tests/test_reintento_locucion.py)

<a id="operacion"></a>

## Operación, WhatsApp y recuperación

### O1 · Vinculación del administrador de WhatsApp

**Prioridad alta. Evidencia por lectura de código.** La decisión de validar la identidad y la decisión de guardar al titular pasan por ramas diferentes. En una instalación sin titular persistido ni teléfono preconfigurado, una rama permite el alta aunque exista un PIN configurado. El resultado afecta a quién puede ordenar producción y recibir las entregas. La auditoría examinó el código local. [Decisión de autorización en `authorizeMessage`](whatsapp_bot/bot_helpers.js#L312) · [Uso y persistencia en el manejador](whatsapp_bot/bot.js#L851)

**Corrección propuesta.** Centralizar los requisitos del alta y comprobarlos antes de devolver `bindOwner`. Distinguir el permiso para atender un mensaje del permiso para cambiar al propietario. Definir expresamente cómo se combinan las credenciales cuando hay teléfono y PIN configurados. Mantener la vinculación ya válida después de un reinicio y la consulta del bot desde su propio chat.

**Prueba de cierre.** Añadir una matriz unitaria con identidades ficticias de titular, otro remitente y el propio bot, combinadas con propietario persistido y credenciales configuradas. La decisión y la escritura del propietario deben coincidir. Una identidad sin acreditar produce cero cambios de titular y cero pedidos. Cubrir también el alta legítima, los chats de grupo, los mensajes salientes y la carga del titular tras reiniciar. [Pruebas actuales de autorización](tests/test_bot_helpers.test.js#L187)

### O2 · La intención de envío debe sobrevivir a todos los procesos

**Prioridad alta. Reproducido con transporte simulado.** El orquestador crea `WHATSAPP_PENDIENTE` cuando corresponde enviar. El monitor independiente puede descubrir el MP4 de otra forma y enviarlo al ver una auditoría favorable. Un paquete local preparado sin orden de envío provocó una llamada al transporte simulado y la escritura de un recibo. `notify=False` al arrancar el monitor sólo cubre el primer barrido. [Creación del pendiente en el orquestador](tools/ejecutar_todo.py#L262) · [Detección del máster en el monitor](tools/whatsapp_monitor.py#L435) · [Recuperador de pendientes](tools/reintentar_entregas.py#L35)

**Corrección propuesta.** Usar una intención persistente de la entrega como condición de los emisores automáticos. Reutilizar el marcador existente para que un paquete antiguo sin orden quede en espera de una petición explícita. Coordinar al orquestador, monitor y cron para que sólo un emisor tramite el pendiente a la vez. Conservar el cotejo de huellas del MP4 y de la portada y los acuses por separado. Dar por entregado el paquete cuando se acrediten ambos adjuntos. Mantener disponible la entrega manual solicitada por su titular.

**Prueba de cierre.** Ejecutar la ruta `--no-whatsapp` en un directorio temporal con transporte interceptado. Hacer que el monitor observe el paquete después del primer barrido y repetir tras reiniciarlo. Debe haber cero envíos automáticos del paquete y cero recibos nuevos. Repetir con un pendiente autorizado, dos emisores coincidentes y pérdida de respuesta después de la portada. El resultado debe ser un documento y una portada confirmados, aunque haya varios intentos de consulta. [Pruebas de recuperación](tests/test_whatsapp_recovery.py) · [Escaneo con y sin notificación](tests/test_pipeline_tools.py#L113)

### O3 · Recuperar un pedido interrumpido después de reclamarlo

**Prioridad alta. Reproducido en carpeta temporal.** Bajo el cerrojo, el trabajador renombra el pedido de `.json` a `.en-curso`. Un cierre abrupto puede dejar ese archivo fuera del siguiente barrido, que sólo enumera `*.json`. El problema afecta a un pedido que ya estaba en manos del trabajador. [Reclamación del pedido](tools/ejecutar_todo.py#L383) · [Selección del siguiente pedido](tools/procesar_pedidos.py#L11)

**Corrección propuesta.** Conciliar los pedidos en curso bajo el mismo cerrojo de producción. Asociar por escrito el identificador del pedido con la carpeta de entrega, el avance del lote y, cuando corresponda, los recibos. Si el trabajador sigue activo, conservar su turno. Si se interrumpió, reanudar desde la última etapa demostrable. Si el paquete ya tiene acuses válidos, cerrar el pedido. Cuando el estado antiguo deje ambigua la entrega, mostrar la incidencia y conservar los archivos para resolverla. Respetar los pedidos cancelados con `!parar`. [Control del turno](tools/control_turno.py#L20) · [Persistencia de la cola](whatsapp_bot/production_queue.js)

**Prueba de cierre.** Simular cortes tras reclamar, tras crear el máster y tras confirmar el envío antes de cerrar el pedido. Añadir un lote de dos vídeos con el primero confirmado y dos consumidores simultáneos. Verificar el número de renders y envíos, la conservación de tema, notas y orden, y que cada pedido termine o muestre una causa recuperable. [Prueba existente de reclamación única](tests/test_turnos_radar.py#L106)

### O4 · Recuperar todos los mensajes pendientes al reconectar

**Prioridad alta. Reproducido con un chat simulado.** Con siete mensajes sin leer, el manejador recuperó los pedidos 3 a 7 y marcó el chat entero como leído. Además, emite un evento para procesar cada mensaje y continúa sin esperar a la confirmación de que el pedido ha quedado guardado. [Recuperación en `ready`](whatsapp_bot/bot.js#L672) · [Manejador y deduplicación](whatsapp_bot/bot.js#L835)

**Corrección propuesta.** Recuperar la secuencia pendiente hasta cubrir la frontera conocida del chat y tramitarla en orden. Compartir el manejador entre mensajes en directo y recuperados. Para un pedido de producción, guardar el identificador del mensaje con el pedido de forma duradera y atómica. Así una reconexión repetida puede reconocer la operación ya registrada. Sólo marcar el chat como leído cuando se haya acreditado el tratamiento del lote. Conservar los filtros de titular y tipo de conversación.

**Prueba de cierre.** Combinar siete mensajes pendientes con la llegada en directo de uno de esos mismos mensajes. Simular además un cierre tras guardar el tercer pedido y repetir la conexión. Deben quedar siete pedidos autorizados, en orden y una sola vez cada uno. Una avería al guardar debe dejar identificable el primer mensaje pendiente. [Pruebas del bot y de la cola](tests/test_bot_helpers.test.js)

### O5 · Diagnóstico de `!fallas` sin datos o con resultados antiguos

**Prioridad media. Reproducido con registro y estado ausentes.** `getFailureReport` busca patrones en las últimas 120 líneas y examina el último estado. Al faltar ambas fuentes respondió «100% OPERATIVO» y atribuyó buen funcionamiento al guion y al render. Ese resultado también puede ocultar la diferencia entre una entrega completada ayer y el estado del turno actual. [Generación del diagnóstico](whatsapp_bot/bot.js#L533)

**Corrección propuesta.** Indicar el último resultado conocido, su fecha, la entrega y las fuentes que se pudieron leer. Reservar las afirmaciones sobre un componente para observaciones concretas. Cuando falten el estado y el registro, mostrar «Estado desconocido». Distinguir turno cancelado por el usuario, bloqueo de calidad, error de producción y aviso de mantenimiento. Evitar que una sola línea antigua describa otro turno como fallido.

**Prueba de cierre.** Cubrir archivos ausentes, ilegibles y vacíos, un fallo antiguo seguido de un éxito fechado, un turno activo y un bloqueo de calidad actual. Comprobar la respuesta visible de `!fallas`. El mensaje debe permitir identificar el último hecho observado y su antigüedad sin iniciar renders ni llamar a proveedores.

### O6 · Transcripción local de notas de voz sin bloquear el bot

**Prioridad media. Evidencia por lectura de código.** Cuando falla la transcripción remota, `tryWhisperLocalFallback` ejecuta Python con `execFileSync` y un límite de 25 segundos en el mismo proceso Node que sirve las órdenes. Durante la llamada se retrasa la atención de `!parar`, los estados y los acuses. [Proceso de Whisper](whatsapp_bot/audio_transcriber.js#L52) · [Selección del respaldo](whatsapp_bot/audio_transcriber.js#L166)

**Corrección propuesta.** Esperar el proceso de Whisper con una API asíncrona, conservar el tiempo límite y retirar el archivo temporal al terminar o fallar. Limitar la concurrencia local para evitar una instancia del modelo por cada nota simultánea. El manejador del mensaje debe esperar su propia transcripción mientras el bot continúa atendiendo el resto de peticiones.

**Prueba de cierre.** Simular el fallo remoto y mantener pendiente un sustituto del transcriptor local. Antes de resolver esa promesa, una segunda consulta de estado debe obtener respuesta. Al finalizar, la nota genera una sola orden. Cubrir transcripción vacía, tiempo agotado y terminación del proceso con error, comprobando la limpieza del temporal. Si Gemini devuelve texto válido, el contador de invocaciones del respaldo debe permanecer en cero. [Pruebas existentes de transcripción](tests/test_bot_helpers.test.js#L339)

<a id="historial"></a>

## Historial visual y reinicio del archivo

**Situación observada.** La cabecera del estado recoge una petición del 9 de diciembre para retirar medios y huellas y partir de cero. El inventario previo registraba 19 másteres, 31 portadas finales y 29 huellas por copia. En el árbol de trabajo auditado había **cero huellas JSON activas**, y Git mostraba **29 retiradas preparadas** en `TIKTOK_RADAR/historial_visual/`. Son observaciones de fechas y alcances distintos. Un borrado preparado en Git no demuestra un borrado definitivo, ni permite deducir el contenido actual de AWS.

**Efecto.** En las copias locales, el primer episodio tras el reinicio puede compararse con sus propios planos. La comparación con episodios posteriores se recupera conforme se archivan másteres nuevos. Las 29 huellas anteriores no entran en la comparación mientras estén fuera del historial activo y sus másteres no estén disponibles allí para reconstruirlas. Las referencias de estilo de Karlo y el historial de temas cumplen funciones diferentes del registro de huellas de los planos. [Carga y reconstrucción de huellas](tools/visual_originality.py#L125) · [Auditor de originales y respaldos](tools/respaldo_masters.py#L63)

**Trabajo recomendado.** Informar en cada certificación cuántos másteres históricos se compararon y si hubo comprobación interna entre planos. En un reinicio intencional, un historial vacío es válido. Si hay huellas ilegibles, medios sin huella o respaldos que difieren, informar la discrepancia específica. Conservar los másteres certificados, sus fuentes y las huellas nuevas. La decisión sobre el destino del material anterior corresponde al acuerdo del reinicio. Las reparaciones funcionales y sus pruebas se pueden completar en archivos temporales sin resolver esa decisión ni alterar el índice de Git.

**Prueba de cierre.** Crear un archivo de prueba vacío, certificar un primer episodio y comprobar que informa cero antecedentes. Incorporar su huella e intentar un segundo con una secuencia repetida. Debe identificar el plano previo. Ensayar un segundo episodio genuinamente distinto y un respaldo con huella incorrecta. Comprobar con `audit(root, complete=False)` las incidencias y cotejar los archivos antes y después. [Pruebas de archivo vacío](tests/test_turnos_radar.py#L27) · [Pruebas de respaldo y retención](tests/test_respaldo_masters.py)

<a id="pruebas"></a>

## Pruebas integradas y criterio de entrega

Ejecutar desde la raíz del motor en una copia de trabajo aislada. La suite incluye pruebas con FFmpeg y pruebas 3D que dependen de las dependencias instaladas. Registrar aprobadas, fallidas y omitidas por separado. Las rutas normales de producción pueden consultar proveedores y enviar mensajes. Para los ensayos que se describen aquí usar un directorio temporal, servicios simulados, un transporte que cuente envíos y el binario local de FFmpeg cuando se validen archivos reales. Interceptar los emisores también al ensayar `--no-whatsapp`, precisamente porque O2 afecta a esa opción.

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
node --test tests/test_bot_helpers.test.js
```

### Comprobación rápida de tres fallos

Este ejemplo ejecutable usa el intérprete del auditor, el generador de etiquetas y el verificador de archivos reales. En la versión auditada, el primer resultado fue `True`, el segundo mostró etiquetas de océano o astronomía y el tercero fue `True`. Una vez corregidos E2, M8 y M3, los resultados esperados son `False`, una lista vacía y `False`. Las dependencias Python y los binarios FFmpeg y ffprobe deben estar disponibles.

```bash
PYTHONPATH=tools python3 - <<'PY'
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from flow_generator import verify_mp4
from generador_portada import generate_tiktok_hashtags
from scholar_researcher import _parse_audit_verdict

dictamen = "RESPALDADO\nREVISAR: falta la fuente de la cifra final."
aprobado, _ = _parse_audit_verdict(dictamen)
print("¿Aprueba con una reserva factual?", aprobado)

ficha = generate_tiktok_hashtags("E4_ESPACIO_PARADOJAS", "La paradoja de los cumpleaños")
print("Etiquetas fuera de tema:", sorted(set(ficha["hashtags"]) & {"#oceano", "#astronomia"}))

with TemporaryDirectory() as folder:
    pista = Path(folder) / "SH01.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi",
        "-i", "sine=d=4", "-c:a", "aac", "-b:a", "128k", str(pista),
    ], check=True)
    print("¿Acepta audio solo como plano de vídeo?", verify_mp4(pista))
PY
```

### Recorridos completos para la siguiente IA

| Ensayo | Entrada y perturbación | Evidencia que debe quedar |
|---|---|---|
| Serie educativa de Karlo | Dos estudios pertinentes con pasajes identificables, saludo revisado y título de varias líneas. | Expediente y guion aprobados, locución identificable, palabras completas y alineadas, acción y escenario revisados por plano, portada legible en ambos formatos. |
| Noticia RSS | Primer candidato lleva a una suscripción. El segundo contiene un artículo válido. La primera redacción introduce una causa ajena. | Se registra el descarte del primer artículo y la observación al primer guion. Sólo el segundo texto corregido llega a voz. El informe visual y el texto de publicación coinciden con la noticia. |
| Rechazo de originalidad o QC | Inyectar una escena repetida. En otra ejecución, inyectar subtítulos vacíos con un máster técnicamente decodificable. | El episodio repetido obtiene una instrucción de rediseño. El fallo técnico conserva un informe legible. Cada intento queda identificable y el paquete rechazado produce cero envíos. |
| Revisión local y entrega autorizada | Observar el mismo paquete con orquestador, monitor y recuperador. Probar por separado envío omitido y envío autorizado. Simular pérdida de la respuesta del transporte. | En el primero, cero adjuntos y cero recibos nuevos. En el segundo, un MP4 y una portada con acuses y huellas concordantes, incluso después del reintento. |
| Reinicio de un pedido | Interrumpir después de reclamar, después de montar y después del primer acuse. Repetir con un lote y una orden cancelada. | Se recuperan el pedido y la etapa correcta. Los elementos acreditados conservan sus recibos. El estado final distingue entrega, cancelación y fallo. |

**Cómo cerrar una ficha.** Registrar su identificador, el ensayo que exponía el defecto, el cambio realizado, el comportamiento observado en el caso negativo y en el positivo, y el resultado de ambas suites. En los fallos de montaje y entrega, añadir qué archivo, estado o contador prueba el resultado. Distinguir «verificado localmente», «desplegado» y «comprobado en un turno real». Para estas últimas dos afirmaciones hace falta evidencia de ese entorno. Si queda una decisión editorial pendiente, indicar su efecto y qué fichas se han podido cerrar de forma independiente.

