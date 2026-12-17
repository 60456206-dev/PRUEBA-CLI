"""Dirección de Karlo y acentos de sonido en el mismo reloj que el montaje."""
import hashlib
import math
import subprocess

import numpy as np

FPS = 24


def voice_energy(voice, frames):
    """Medir la toma final sin música. Cada bloque cubre un fotograma exacto."""
    block = 500
    pcm = subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-i", str(voice),
        "-map", "0:a:0", "-ac", "1", "-ar", str(FPS * block), "-f", "f32le", "-",
    ], check=True, stdout=subprocess.PIPE, timeout=90).stdout
    wave = np.frombuffer(pcm, dtype="<f4")
    if abs(wave.size - frames*block) > block*2 or not np.isfinite(wave).all():
        raise ValueError("La toma de voz no cubre el reloj del montaje.")
    aligned = np.zeros(frames*block, dtype=np.float32)
    n = min(wave.size, aligned.size)
    aligned[:n] = wave[:n]
    rms = np.sqrt(np.mean(aligned.reshape(frames, block)**2, axis=1))
    active = rms[rms > .003]
    if not active.size:
        raise ValueError("La toma de Karlo no contiene voz audible.")
    reference = max(.015, float(np.percentile(active, 90)))
    level = np.clip((rms/reference - .035) / .965, 0., 1.)
    smooth = np.convolve(np.pad(level, 1), [.18,.64,.18], mode="valid")
    return np.where(level > 0, smooth**.66, 0.)


def articulation(words, energy):
    """La energía abre la boca. La grafía aproxima redondeo y cierre bilabial."""
    if not words:
        raise ValueError("Faltan las marcas de voz para animar a Karlo.")
    track = [[.132,.018,.025] for _ in energy]
    last = 0.
    for word in words:
        start, end = float(word["start"]), float(word["end"])
        if not math.isfinite(start + end) or start < 0 or start < last-.001 or start >= end:
            raise ValueError("Marcas de voz inválidas para la animación facial.")
        last = end
        letters = "".join(c for c in word["text"].casefold() if c.isalpha()) or "a"
        first = max(0, math.ceil(start*FPS - .5))
        stop = min(len(track), math.ceil(end*FPS - .5))
        for frame in range(first, stop):
            phase = ((frame + .5)/FPS - start) / (end - start)
            sound = letters[min(len(letters)-1, max(0, int(phase*len(letters))))]
            opening = float(energy[frame])
            if sound in "mbp":
                opening *= .08
            rounding = sound in "oóuúü"
            width = .132 + (-.04 if rounding else .02)*opening
            height = .018 + (.049 if sound in "aáoó" else .037)*opening
            track[frame] = [round(width,4),round(height,4),.025]
    return track


def _face_parts(node):
    if node.get("facial"):
        yield node
    for child in node.get("children", []):
        yield from _face_parts(child)


def _direct_face(parts, sizes, cue, seed, direction):
    # Los dos ojos comparten el mismo parpadeo. Evitarlo durante una reacción.
    span = len(sizes)-1
    blinks = []
    if span >= 32:
        centre = round(min(span*.72, 35+seed*28))
        while centre < span-3 and len(blinks) < 24:
            if abs(centre - cue*span) > 6:
                blinks.extend(dict(t=(centre+delta)/span, size=[1,y,1])
                              for delta,y in ((-2,1),(0,.09),(2,1)))
            centre += round((2.8+seed)*FPS)
    for part in parts:
        role = part["facial"]
        x,y,z = part["pos"]
        if role == "mouth":
            part["speech"] = sizes
        elif role == "eye":
            part["keys"] = blinks
            if span >= 16:
                # Mirada previa a la acción y regreso al espectador.
                gaze = [dict(t=max(.03,cue-.12),pos=[x+direction*.011,y-.004,z]),
                        dict(t=max(cue,min(.94,cue+.13)),pos=[x+direction*.011,y-.004,z]),
                        dict(t=1,pos=[x,y,z])]
                by_time = {}
                for key in blinks + gaze:
                    by_time.setdefault(key["t"],{}).update(key)
                part["keys"] = [by_time[t] for t in sorted(by_time)]
        elif role == "brow" and span >= 8:
            # Si el resultado se ve al final, acortar el gesto sin anticipar la respuesta.
            if round(cue*span) >= span-1:
                part.pop("keys", None)
                continue
            peak = min(cue+.10, max(.96, (1+cue)/2))
            part["keys"] = [dict(t=cue,pos=[x,y,z]),
                            dict(t=peak,pos=[x,y+.017,z]),
                            dict(t=1,pos=[x,y,z])]


def _sound_design(scenes, beats, cuts):
    """Dar prioridad al descubrimiento y espaciar los efectos para no tapar la voz."""
    candidates = []
    drop = None
    reaction_drop = None
    for scene, beat, start, stop in zip(scenes, beats, cuts, cuts[1:]):
        cue = beat.get("sfx_cue")
        demo = scene.get("experiment")
        reaction = (demo["result_frame"]/(demo["frames"]-1) if demo
                    else scene.get("reactionAt"))
        reveal = bool(beat.get("music_drop"))
        def instant_at(fraction):
            return round((start + round(fraction*(stop-start-1)))/FPS, 3)
        if reveal or reaction is not None:
            hit = instant_at(reaction if reaction is not None else .48)
            if 1.8 <= hit <= cuts[-1]/FPS - .6:
                window = [round(hit-.54,3),round(hit+.23,3)]
                if reveal and drop is None:
                    drop = window
                if reaction is not None and reaction_drop is None:
                    reaction_drop = window
        sound = scene.get("sound")
        if sound:
            instant, cue = instant_at(sound["at"]), sound["cue"]
        else:
            instant = instant_at(reaction if reaction is not None else .48 if reveal else 0.)
        # Un ascenso musical termina en la marca y comienza 1,35 s antes.
        onset = instant - 1.35 if cue == "riser" else instant
        if onset < 1.2 or instant > cuts[-1]/FPS - .28:
            continue
        if cue in ("paper","click","highlighter","riser","boom"):
            candidates.append((0 if reveal else 1, instant, cue))
    events = []
    for _, instant, cue in sorted(candidates):
        if all(abs(instant-event["time_sec"]) >= 2.5 for event in events):
            events.append(dict(cue=cue, time_sec=instant))
    return sorted(events,key=lambda e:e["time_sec"]), drop or reaction_drop


def direct_episode(scenes, beats, words, duration, voice):
    """Recalcular desde las marcas originales, incluso cuando se retoma un plano."""
    cuts = [round(b["start_sec"]*FPS) for b in beats] + [round(duration*FPS)]
    if (not scenes or len(scenes) != len(beats) or cuts[0] != 0
            or any(b <= a for a,b in zip(cuts,cuts[1:]))):
        raise ValueError("La dirección necesita un intervalo de fotogramas por plano.")
    track = None
    animated = []
    for i,(scene,start,stop) in enumerate(zip(scenes,cuts,cuts[1:]),1):
        for host in scene.get("nodes",[]):
            if host.get("character") != "Karlo":
                continue
            parts = list(_face_parts(host))
            if not any(part["facial"] == "mouth" for part in parts):
                continue  # Fuentes anteriores sin articulaciones etiquetadas.
            if track is None:
                track = articulation(words, voice_energy(voice,cuts[-1]))
            seed = hashlib.sha256(scene["strategy"].encode()).digest()[0]/255
            demo = scene.get("experiment")
            cue = (demo["result_frame"]/(demo["frames"]-1) if demo
                   else scene.get("reactionAt",.32 + .25*seed))
            subject = (scene["nodes"][demo["primary"]] if demo else next(
                (n for n in scene["nodes"] if n.get("focus") and not n.get("character")),None))
            direction = 0
            if subject and "pos" in subject and "pos" in host:
                dx,_,dz = np.subtract(subject["pos"],host["pos"])
                angle = math.radians(host.get("rot",[0,0,0])[1])
                direction = int(np.sign(dx*math.cos(angle)-dz*math.sin(angle)))
            _direct_face(parts,track[start:stop],cue,seed,direction)
            animated.append(f"SH{i:02d}")
    events, drop = _sound_design(scenes,beats,cuts)
    return dict(fps=FPS, facial_shots=animated, sfx_events=events, music_drop_window=drop)
