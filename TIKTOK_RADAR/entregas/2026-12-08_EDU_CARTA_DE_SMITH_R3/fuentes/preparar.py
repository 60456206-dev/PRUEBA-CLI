"""Preparar voz, cortes y ejemplo numérico en la carpeta del episodio."""
import asyncio
import json
import math
import sys
from pathlib import Path

folder = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(folder.parents[1] / 'tools'))
from pipeline_autonomo import synthesize_voiceover
from visual_originality import save_json, read_json

lines = (folder / 'fuentes/guion.txt').read_text().splitlines()
text = ' '.join(lines)
meta = read_json(folder / 'metadata.json')
voice = folder / meta['audio_file']
duration = asyncio.run(synthesize_voiceover(text, voice, compact=False))
words = read_json(folder / 'WORD_BOUNDARIES.json')
assert [w['text'] for w in words] == text.split()
offset = 0
beats = []
for i, line in enumerate(lines, 1):
    n = len(line.split())
    beats.append(dict(shot_id=f'SH{i:02}', text=line, word_start_idx=offset, word_end_idx=offset+n-1))
    offset += n
gamma = (100-50)/(100+50)
assert math.isclose(gamma, 1/3) and math.isclose(gamma**2, 1/9)
assert 1/(1/100+1/100) == 50
meta.update(script=text, beats=beats, word_count=offset, duration_seconds=duration,
    shots_count=len(beats), beats_count=len(beats), shots=[dict(id=b['shot_id'],render_mode='original_3d') for b in beats],
    visual_treatment='Miga investiga un eco en un banco de radiofrecuencia. Una medición, una comparación de potencia y dos cargas resistivas permiten distinguir el giro de fase de la adaptación.',
    reviewed_sources=['https://doi.org/10.1002/9781119598961.ch7','https://www.keysight.com/ci/en/assets/9018-40023/user-manuals/9018-40023.pdf',
    'https://eng.libretexts.org/Bookshelves/Electrical_Engineering/Electronics/Fundamentals_of_Microwave_and_RF_Design_(Steer)/08%3A_Graphical_Network_Analysis/8.03%3A_Smith_Chart'])
save_json(folder/'metadata.json',meta)
print('Locución revisada', offset, duration, len(beats), flush=True)
