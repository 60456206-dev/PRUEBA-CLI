# CORTOMETRAJE_CINEMATICO · Motor de Cortometrajes Musicales Sin Voz (9:16 · 1 a 2 min)

Carpeta **100 % independiente** de `TIKTOK_RADAR`. Construida sobre la base probada de **Blender 4.5 LTS + React/Remotion + Google Flow (Veo) + FFmpeg EBU R128**, transformada específicamente para producir **cortometrajes cinematográficos sin diálogos ni voz** que invitan a la libre interpretación del espectador.

## Reglas Fijas del Motor
- **Formato:** Vertical `1080x1920` (`9:16`) a `24 fps`, duración de **60 a 120 segundos** (1 a 2 minutos).
- **Cero voz / Cero subtítulos / Cero tarjetas educativas:** Ningún personaje habla; los clips externos de IA tienen su audio crudo silenciado.
- **Música continua de principio a fin a partir de SOLO el nombre:** Tú pasas únicamente el nombre de la música (ej. `"Interstellar Hans Zimmer"` o `"Corazón de melón"`). `tools/music_finder_adapter.py` busca la pista, analiza toda su estructura a 24 fps y **selecciona automáticamente el tramo continuo de 1 a 2 minutos con mayor impacto dramático y visual** (asegurando que el clímax real caiga en el Acto 3 y que los cortes coincidan con los pulsos musicales).
- **Foley contextual de 4 capas:** Solo suena lo que ocurre físicamente en escena sobre la música (`Room Tone` espacial + caminatas según superficie y emoción + respiraciones contextuales + micro-gestos/ojos en primer plano + sonidos metafóricos como un reloj que muta en pasos monstruosos), masterizado a `-14.8 LUFS`.
- **Estilo visual adaptativo según el cortometraje:**
  - `flow_hyperreal` / `tactile_fable`: Google Flow (Veo) con Hoja Ancla de consistencia + etalonaje en Remotion (estilo *DUST*, *ALTER*, *Interstellar*, *The Maker*, *Lights Out*).
  - `stylized_3d` / `hybrid_surreal`: Blender 4.5 LTS + React/Remotion Three.js con caminata articulada, respiración visible, miradas y soporte multi-personaje (ideal para romance como *Corazón de melón* o alegorías sociales como *El empleo*).

## Comandos Principales

### 1. Ver propuesta en 4 actos + recorte musical elegido (sin renderizar todavía)
```bash
python3 CORTOMETRAJE_CINEMATICO/tools/shortfilm_pipeline.py \
  --musica "Interstellar Hans Zimmer" \
  --tema "el tiempo como un monstruo y lo desconocido" \
  --solo-propuesta
```

### 2. Renderizar el cortometraje completo (`CORTOMETRAJE_FINAL.mp4` + `PORTADA_TIKTOK_916.jpg`)
```bash
# Suspenso cósmico / existencial (Interstellar)
python3 CORTOMETRAJE_CINEMATICO/tools/shortfilm_pipeline.py \
  --musica "Interstellar Hans Zimmer" \
  --tema "el tiempo como un monstruo"

# Romántico con interacción entre múltiples personajes (Corazón de melón)
python3 CORTOMETRAJE_CINEMATICO/tools/shortfilm_pipeline.py \
  --musica "Corazón de melón" \
  --tema "conexión romántica en silencio" \
  --estilo stylized_3d

# Crítica social / filosófica (La deshumanización del hombre)
python3 CORTOMETRAJE_CINEMATICO/tools/shortfilm_pipeline.py \
  --musica "Time Hans Zimmer" \
  --tema "la deshumanización del hombre"
```
