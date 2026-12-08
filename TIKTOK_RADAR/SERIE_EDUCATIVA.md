# TikTok Radar · Paradojas e ingeniería

## Plan de trabajo del 8 de diciembre de 2026

1. Conectar AUTO, los dos turnos diarios y los pedidos temáticos al investigador y al auditor de guiones. Registrar la consulta, los artículos y su procedencia por episodio.
2. Conservar las miniaturas 3D, la voz y los subtítulos. Animar geometría original en Remotion y dar a la presentadora una identidad reconocible.
3. Instalar un calendario en el servidor de Perú (AWS usa UTC), con entrega del documento por WhatsApp y control de fallos.
4. Conservar las dos entregas recientes, sus fuentes y el historial visual. Retirar vídeos de distribución y cachés de montaje antiguos con una lista previa de afectados.
5. Probar las rutas, revisar el render, sincronizar y dejar anotados los resultados.

## Dirección editorial

Una paradoja por episodio. El espectador hace una predicción, ve el resultado inesperado y descubre el supuesto que explica la sorpresa. El guion sitúa la pregunta en su contexto histórico si las fuentes lo permiten. Cierra con una idea que el espectador pueda aplicar a otro ejemplo.

En ingeniería se construye una maqueta virtual por etapas. Cada intento cambia una cosa y muestra una consecuencia. Para un avión pueden entrar en juego el ala, el aire y la orientación. Para un cohete se visualizan el intercambio de movimiento y la diferencia entre empuje y dirección, al nivel de principios físicos.

La presentadora se llama **Miga**. Tiene pelo oscuro con un mechón escalonado, ojos cuadrados y un pasador turquesa de dos bloques. Dice «¡Mira esto!» ligado a la pregunta de apertura. Viste una prenda relacionada con el trabajo del día y la menciona en contexto. El personaje puede repetirse. La acción, la puesta en escena y el encuadre se diseñan por frase y se comparan con las entregas anteriores.

## Operación

El usuario autorizó índices académicos alternativos cuando Google Scholar esté inaccesible. El investigador debe identificar los proveedores reales y conservar el expediente antes de sintetizar la voz. El horario inicial usa Perú y dos entregas diarias, siguiendo la frecuencia anterior. Las 18:00 y las 20:30 son ventanas de publicación propuestas; la producción arranca antes. Se envía el documento al WhatsApp configurado para que el usuario publique. Son horas de prueba hasta disponer de las estadísticas de espectadores de la cuenta. [Datos agregados de Buffer](https://buffer.com/resources/best-time-to-post-on-tiktok/)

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
