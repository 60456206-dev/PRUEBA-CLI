from pathlib import Path
from visual_originality import digest,read_json,save_json
from ensamblador_final import _render_two_pass_loudnorm,_build_music_drop_expression,format_ass_time
import subprocess,os,sys,re
W=Path(__file__).parent
SONG=W/'Monkeys_Spinning_Monkeys.mp3'
assert digest(SONG)=='a5bb345c23849ad0786aa0bc5157a9f2d4039660fe00282e55754d475f36dc14'
ROOT=Path(os.environ['T'])
def mix(voice,duration,transition_times,master,genre=None,sfx_events=None,music_drop_window=None,analyze=False):
    assert genre=='E3_INGENIERIA_MENTE'
    dur=duration
    inputs=['-i',str(voice),'-i',str(SONG)]
    fc=['[0:a]aresample=48000,aformat=channel_layouts=stereo,highpass=f=76,equalizer=f=335:width_type=q:w=1.2:g=-1.4,equalizer=f=3200:width_type=q:w=1.1:g=1.6,acompressor=threshold=-23dB:ratio=2.5:attack=9:release=138:makeup=2.15,asplit=2[voc][sc]',
       f'[1:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{dur:.6f},asetpts=PTS-STARTPTS,highpass=f=62,equalizer=f=1010:width_type=q:w=1:g=-1.1,equalizer=f=2480:width_type=q:w=.9:g=-3,volume=-10.0dB,afade=t=in:st=0:d=0.045,afade=t=out:st={dur-1.56:.6f}:d=1.55:curve=hsin[bed]']
    drop=_build_music_drop_expression(music_drop_window,duration)
    assert drop
    fc += [f"[bed]volume='{drop}':eval=frame[pre]","[pre][sc]sidechaincompress=threshold=0.034:ratio=2.7:attack=12:release=310:knee=4[bg]"]
    def levels():
        stats={}
        for solo,other in [('voc','bg'),('bg','voc')]:
            chain=';'.join(fc+[f'[{other}]anullsink',f'[{solo}]ebur128=peak=true[out]'])
            cmd=['ffmpeg','-nostdin','-nostats','-hide_banner',*inputs,'-filter_complex',chain,'-map','[out]','-f','null','-']
            out=subprocess.check_output(cmd,stderr=subprocess.STDOUT,text=True).split('Summary:')[-1]
            stats[solo]=float(re.search(r'I:\s*(-?[\d.]+) LUFS',out)[1])
        stats['dif_LU']=round(stats['voc']-stats['bg'],2)
        stats['revelacion_s']=music_drop_window
        print(stats,flush=True)
        save_json(W/'niveles.json',stats)
    if analyze:levels()
    clips=[]
    for i,ev in enumerate(sfx_events or [],2):
        assert ev['cue']=='click'
        inputs.extend(['-i',str(ROOT/'audio_assets/SFX_TECH_CLICK.wav')])
        delay=round(ev['time_sec']*1000)
        fc.append(f'[{i}:a]aresample=48000,aformat=channel_layouts=stereo,volume=-24dB,adelay={delay}|{delay}[fx{i}]')
        clips.append(f'[fx{i}]')
    for j,instant in enumerate([19.12,32.69,33.02,33.32]):
        pitch=760 if not j else 910+126*j
        fx=f"aevalsrc=0.025*sin(2*PI*({pitch}*t-1260*t*t))*exp(-32*t)*(1-exp(-t*770)):s=48000:d=.18,aformat=channel_layouts=stereo,adelay={int(instant*1000)}:all=1[agua{j}]"
        fc.append(fx.replace('d=.18','d=0.18'))
        clips.append(f'[agua{j}]')
    fc += [f"[voc][bg]{''.join(clips)}amix=inputs={len(clips)+2}:normalize=0:duration=first[mixed]"]
    _render_two_pass_loudnorm(inputs,fc,'[mixed]',dur,master)
    print('Música original de Kevin MacLeod, fragmento mezclado',digest(master),flush=True)

def add_credit(path):
    with path.open('a',encoding='utf-8') as f:
        credit=r'{\an8\pos(511,164)\fnDejaVu Sans\fs32\b1\bord3\shad0\fsp0\fad(250,280)}Monkeys Spinning Monkeys · Kevin MacLeod\Nincompetech.com · Edición y mezcla\N{\fs29}CC BY 4.0 · creativecommons.org/licenses/by/4.0/'
        f.write(f'\nDialogue: 0,{format_ass_time(58.08)},{format_ass_time(63.22)},CapCutBouncing,,0,0,0,,{credit}\n')
if __name__=='__main__':
    folder=W/'paquete'
    meta=read_json(folder/'metadata.json')
    from original_episode import timed_beats
    from karlo_performance import direct_episode
    from visual_originality import PLAN
    words=read_json(folder/'WORD_BOUNDARIES.json')
    dur=meta['duration_seconds']
    voice=folder/meta['audio_file']
    score=direct_episode(read_json(folder/PLAN),timed_beats(meta,words,dur),words,dur,voice)
    mix(voice,dur,[],W/'mezcla.m4a',meta['genre'],score['sfx_events'],score['music_drop_window'],True)
