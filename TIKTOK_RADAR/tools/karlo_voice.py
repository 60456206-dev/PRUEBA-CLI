"""Dirección de Puck y pausas de reflexión verificadas en la toma de la serie."""
import re
import subprocess
import wave
from dataclasses import dataclass

if __package__:
    from .caption_timing import script_spans
else:
    from caption_timing import script_spans


@dataclass(frozen=True)
class Greeting:
    filename: str
    marks: tuple[tuple[str, float, float], ...]

    @property
    def text(self):
        return " ".join(word for word, _, _ in self.marks)


LEGACY_GREETING = Greeting("Karlo_presentacion_Puck.wav", (
    ("Soy", 0., .36), ("Karlo.", .55, 1.0605),
))
SERIES_GREETING = Greeting("Karlo_presentacion_Puck_IT_B.wav", (
    ("Ciao,", .085, .495), ("amici!", .495, 1.30), ("Soy", 1.51, 1.81), ("Karlo.", 1.91, 2.42),
))
ITALIAN_OPENING = re.compile(r"^¡?Ciao,?\s+amici[!.]?\s+", re.I)


def greeting_for(script):
    """El guion guardado identifica la toma que se debe usar al reanudar un episodio."""
    for greeting in (SERIES_GREETING, LEGACY_GREETING):
        if script == greeting.text or script.startswith(greeting.text + " "):
            return greeting
    return None


TARGET_WPM = 155
SERIES_WPM = 150
SERIES_MODEL = "gemini-3.1-flash-tts-preview"
MAX_WPM = 180
REFLECTION_SECONDS = 1.1
SERIES_ACCENT = "Español latinoamericano con acento italiano · Karlo B"
ITALIAN_STYLE = (
    "Eres Karlo, un italiano joven que vive en Latinoamérica. Habla en español claro y fluido "
    "con un acento italiano musical que se mantiene al explicar y hasta la última pregunta. "
    "Eleva un poco la sílaba tónica, alárgala apenas y baja el tono con suavidad. "
    "Conserva las cinco vocales del español, en especial la e, y articula las eses finales. "
    "Pronuncia en italiano únicamente las expresiones italianas escritas. No traduzcas ni improvises. "
    f"Habla a unas {SERIES_WPM} palabras por minuto. Sonríe y conversa con un niño curioso. "
    "Deja un segundo para que elija su respuesta. Reacciona con sorpresa, sin exagerar. "
    "Explica la causa a unas 145 palabras por minuto, haciendo oír el contraste entre las dos opciones. "
    "Pronuncia juntas las cifras y sus unidades. Cierra con un reto amistoso y termina la última palabra. "
    "El saludo ya está grabado. Lee exactamente el texto que sigue sin volver a presentarte."
)
STYLE = (
    "Voz de un joven adulto limeño. Conversa con una persona, con acento peruano cercano. "
    f"Mantén un promedio de unas {TARGET_WPM} palabras por minuto y varía el ritmo con la acción. "
    "Estás jugando con un niño curioso de primaria. Habla con naturalidad, sin voz infantil. "
    "Invítalo a adivinar, baja a unas 140 palabras por minuto y dale un segundo para pensarlo. "
    "Durante la prueba recupera energía, unas 165 palabras por minuto. Destaca qué cambia. "
    "Al ver el resultado, deja oír la sorpresa sin gritar. Respira antes de explicar la causa. "
    "Explícala con calma, unas 145 palabras por minuto. Acentúa una palabra por idea, "
    "deja tiempo para seguir con la mirada y pronuncia juntas las cifras y sus unidades. "
    "Cierra con un reto amistoso y termina de pronunciar la última palabra. "
    "Lee solo el guion literal, sin repetir el saludo ni añadir muletillas o indicaciones."
)


def narration_style(text, previous_seconds=None, *, italian=False):
    """Mantener las instrucciones y la duración fuera del texto que se pronuncia."""
    target = round(len(text.split())*60/(SERIES_WPM if italian else TARGET_WPM))
    timing = f"Esta narración debe durar aproximadamente {target} segundos. "
    if previous_seconds is not None:
        timing = (
            f"La toma anterior duró {previous_seconds:.2f} segundos y sonó apresurada. "
            f"Graba de nuevo con mucha más calma. Dedica unos {target} segundos al mismo texto. "
            "Pronuncia cada sílaba, deja respirar las frases y espera la respuesta a la pregunta inicial. "
            "No prolongues el silencio al final. "
        )
    return timing + (ITALIAN_STYLE if italian else STYLE)


def pace_narration(path, text, duration, target_wpm=TARGET_WPM):
    """Moderar tomas rápidas antes de medir las palabras. El saludo se añade después."""
    if path.suffix.lower() != ".wav":
        raise ValueError("El ajuste de ritmo de Karlo requiere el cuerpo WAV antes de montar el saludo.")
    wpm = 60 * len(text.split()) / duration
    tempo = round(max(.96, min(1., (target_wpm + 10) / wpm)), 4)
    if tempo < 1:
        adjusted = path.with_suffix(".ritmo.wav")
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(path),
            "-af", f"atempo={tempo}", "-c:a", "pcm_s16le", str(adjusted),
        ], check=True, timeout=90)
        adjusted.replace(path)
    return dict(target_wpm=target_wpm, source_wpm=round(wpm, 1),
                source_seconds=duration, body_tempo=tempo)


def _quiet_intervals(samples, rate):
    """Buscar al menos 80 ms seguidos por debajo de −46 dBFS en todos los canales."""
    import numpy as np

    hop = rate // 100
    blocks = samples[:len(samples)//hop*hop].reshape(-1, hop*samples.shape[1])
    quiet = (blocks.max(axis=1) <= 164) & (blocks.min(axis=1) >= -164)
    edges = np.flatnonzero(np.diff(np.r_[False, quiet, False]))
    return [(int(a*hop), int(b*hop)) for a, b in edges.reshape(-1, 2) if b-a >= 8]


def reflection_pauses(path, text, marks, intro_seconds, intro_words):
    """Alargar huecos reales sin cortar sílabas ni duplicar una pausa del locutor."""
    import numpy as np

    with wave.open(str(path), "rb") as source:
        params = source.getparams()
        if params.sampwidth != 2 or params.framerate < 8000:
            raise ValueError("La edición de pausas requiere la toma PCM de 16 bits de Puck.")
        raw = source.readframes(params.nframes)
    rate = params.framerate
    pcm = np.frombuffer(raw, dtype="<i2").reshape(-1, params.nchannels)
    spans = script_spans(text, marks, len(pcm)/rate)
    if len(spans) != len(text.split()):
        raise ValueError("La predicción necesita marcas individuales de palabra.")
    intervals = _quiet_intervals(pcm, rate)
    words, events, cuts = [], [], []
    shift = 0
    last_question = -10.
    for i, (start, end, tokens) in enumerate(spans):
        word = tokens[0]
        words.append(dict(text=word, start=start+shift/rate, end=end+shift/rate))
        if (i+1 == len(spans) or len(events) == 2 or end-last_question < 10
                or not re.search(r'\?[!”»")]*$', word)):
            continue
        last_question = end
        following, following_end, following_tokens = spans[i+1]
        midpoint = round((end+following)*rate/2)
        # Una marca estimada puede caer dentro de una sílaba o respiración.
        # En ese caso preservar la toma y dejar constancia de la incertidumbre.
        gap = next(((a,b) for a,b in intervals if a <= midpoint <= b), None)
        added = 0
        status = "unverified"
        quiet_seconds = None
        # Whisper puede asignar parte del silencio a ambas palabras contiguas.
        # Mantener al menos 35 ms por palabra, como en su alineación original.
        if gap and start + .035 <= gap[0]/rate and gap[1]/rate <= following_end - .035:
            a, b = gap
            end = min(end, a/rate)
            following = max(following, b/rate)
            words[-1]["end"] = end + shift/rate
            spans[i+1] = (following, following_end, following_tokens)
            existing = round((following-end)*rate)
            added = max(0, round(REFLECTION_SECONDS*rate) - existing)
            quiet_seconds = round((b-a+added)/rate, 6)
            status = "extended" if added else "natural"
            if added:
                # El punto de unión más silencioso cerca de la marca evita chasquidos.
                lo, hi = max(a, midpoint-rate//100), min(b, midpoint+rate//100)
                cut = lo + int(np.argmin(np.max(np.abs(pcm[lo:hi]), axis=1)))
                cuts.append((cut, added))
        shift += added
        events.append(dict(word_index=i+intro_words, status=status,
                           start=round(intro_seconds+words[-1]["end"], 3),
                           end=round(intro_seconds+(following+shift/rate), 3),
                           added_seconds=round(added/rate, 6), quiet_seconds=quiet_seconds))
    if cuts:
        staged = path.with_suffix(".pausas.wav")
        with wave.open(str(staged), "wb") as target:
            target.setparams(params)
            cursor = 0
            for cut, count in cuts:
                target.writeframesraw(pcm[cursor:cut])
                target.writeframesraw(bytes(count*params.nchannels*params.sampwidth))
                cursor = cut
            target.writeframes(pcm[cursor:])
        staged.replace(path)
    return words, events
