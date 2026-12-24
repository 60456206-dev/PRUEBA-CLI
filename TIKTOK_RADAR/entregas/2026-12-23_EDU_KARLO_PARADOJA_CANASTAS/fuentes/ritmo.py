"""Cuatro y cuatro. Instrumental original para la cancha, a 106 pulsos por minuto."""
import os,re,wave,subprocess,math
import numpy as np
from pathlib import Path
from ensamblador_final import _render_two_pass_loudnorm,_build_music_drop_expression
from visual_originality import read_json,save_json
W=Path(__file__).parent
ROOT=Path(os.environ["T"])
F=48000
def base(dur,path):
    gen=np.random.default_rng(41615)
    mix=np.zeros((round((dur+2)*F),2),np.float32)
    def play(at,y,gain,pan=0,echo=False):
        pos=round(F*at)
        def layer(x,n):
            if 0<=n<len(mix):mix[n:n+len(x)]+=x[:len(mix)-n]
        x=np.array(y[:,None]*gain*np.array([1-pan,1+pan])[None,:],np.float32)
        layer(x,pos)
        if echo:
            layer(.17*x[:,::-1],pos+round(F*.18))
            layer(.085*x,pos+round(F*.375))
    def seq(length):return np.arange(round(F*length))/F
    def note(t0,pitch,d,gain,voice='key',pan=0):
        t=seq(d)
        hz=440*2**((pitch-69)/12)
        ph=2*np.pi*hz*t
        fade=np.minimum(1,(d-t)/.048)
        if voice=='bass':
            y=np.tanh(1.42*np.sin(ph)+.42*np.sin(2*ph)+.13*np.sin(3*ph))*np.exp(-t*3.8)
        elif voice=='bell':
            y=(np.sin(ph+.35*np.sin(3.02*ph)*np.exp(-t*17))+.14*np.sin(3.97*ph)*np.exp(-t*10))*np.exp(-t*7)
        else:
            y=(np.sin(ph+.75*np.sin(2*ph)*np.exp(-t*11))+.31*np.sin(ph*1.004))*np.exp(-t*5)
        play(t0,y*fade*np.minimum(1,t/.007),gain,pan,voice!='bass')
    def drum(t0,name,g):
        if name=='kick':
            t=seq(.38)
            y=np.sin(2*np.pi*(58*t+84*(1-np.exp(-38*t))/38))*np.exp(-13*t)
        elif name=='clap':
            t=seq(.212); white=gen.normal(size=len(t))
            y=(white-np.roll(white,1))*.31*sum(np.exp(-47*np.maximum(0,t-o))*(t>=o) for o in (0,.009,.019))
            y+=.32*np.sin(2*np.pi*176*t)*np.exp(-21*t)
        else:
            t=seq(.104);x=gen.normal(size=len(t))
            y=(x-np.roll(x,1))*np.exp(-58*t)*.39
        play(t0,y*np.minimum(1,t/.003),g,.2 if name=='hat' else -.04)
    sync=60/106
    chords=[(38,[53,57,60,64]),(43,[53,57,59,64]),(36,[52,55,59,62]),(41,[52,55,57,60]),
            (38,[53,57,60,64]),(43,[53,57,59,64]),(40,[55,59,62,66]),(45,[55,60,64,67])]
    for k in range(math.ceil(dur/(4*sync))):
        t=k*sync*4
        bass,chord=chords[k%8]
        soft=k in (6,7,12,13,35,36,37,38,39)
        for u,offset in [(0,0),(1.57,12),(2.54,7),(3.75,12)]:
            if (soft or k%3==1) and 0<u<2:continue
            note(t+u*sync,bass+offset,.42 if u==0 else .232,.195 if u==0 else .114,'bass')
        for u in ((0,.88,2.57) if k%2==0 else (.55,2.,3.58)):
            if soft and u>1: continue
            for j,x in enumerate(chord):
                note(t+u*sync+.009*j,x,.493,.043,'key',-.34+.19*j)
        if not soft:
            for u in ([0,2] if k%2==0 else [0,1.55,2.55]): drum(t+u*sync,'kick',.333)
            for u in (1,3): drum(t+u*sync,'clap',.085)
            for u in (.57,1.57,2.57,3.57):drum(t+u*sync,'hat',.064)
        else:drum(t,'kick',.205)
        if k%4==3 and not soft:
            for j,idx in enumerate((2,1,3)):
                note(t+(2.61+.43*j)*sync,chord[idx]+12,.333,.058,'bell',.34-.24*j)
    # Dos botes en contrapunto y un golpe de red sincronizados con el experimento.
    for ts in [3.67,4.04,9.11,38.86,51.65,54.71]:
        t=seq(.202)
        play(ts,(np.sin(2*np.pi*(107*t+2.8*(1-np.exp(-28*t))))+.21*np.sin(2*np.pi*314*t))*np.exp(-23*t)*np.minimum(t/.004,1),.29)
    for ts in (38.69,51.55):
        t=seq(.33)
        play(ts,gen.normal(size=len(t))*np.exp(-13*t)*np.minimum(1,t/.05),.047)
    for j,x in enumerate([64,67,72,74]):note(dur-1.67+j*.104,x,1.04,.081,'bell',-.21+.14*j)
    track=mix[:round(F*dur)]
    with wave.open(str(path),'wb') as f:
        f.setnchannels(2);f.setsampwidth(2);f.setframerate(F)
        f.writeframes((track*.89/np.max(np.abs(track))*32767).astype('<i2').tobytes())
def mix(v,dur,tt,out,genre,events,window):
    assert genre=='E4_ESPACIO_PARADOJAS'
    backing=W/'Cuatro_y_cuatro.wav'
    base(dur,backing)
    ins=['-i',str(v),'-i',str(backing)]
    drop=_build_music_drop_expression(window,dur)
    assert drop
    fc=['[0:a]aresample=48000,aformat=channel_layouts=stereo,highpass=f=77,equalizer=f=317:width_type=q:w=1.14:g=-1.1,equalizer=f=3000:width_type=q:w=1.15:g=1.32,acompressor=threshold=-23dB:ratio=2.5:attack=10:release=140:makeup=2.15,asplit=2[voc][sc]',
       f"[1:a]highpass=f=47,equalizer=f=2210:width_type=q:w=.92:g=-2.8,afade=t=in:d=0.103,afade=t=out:st={dur-1.4:.5f}:d=1.39:curve=hsin,volume='{drop}':eval=frame[bed]",
       '[bed][sc]sidechaincompress=threshold=0.031:ratio=2.7:attack=10:release=308:knee=4[bg]']
    stats={}
    for solo,other in [('voc','bg'),('bg','voc')]:
        f=';'.join(fc+[f'[{other}]anullsink',f'[{solo}]ebur128=peak=true[ana]'])
        report=subprocess.check_output(['ffmpeg','-nostdin','-hide_banner','-nostats',*ins,'-filter_complex',f,'-map','[ana]','-f','null','-'],stderr=subprocess.STDOUT,text=True).split('Summary:')[-1]
        stats[solo]=float(re.search(r'I:\s*(-?[\d.]+) LUFS', report)[1])
    db=round(stats['voc']-stats['bg']-12.4,2)
    stats.update(ajuste_db=db,fondo_final=round(stats['bg']+db,2),ventana=window)
    save_json(W/'niveles.json',stats);print(stats,flush=True)
    fc.append(f'[bg]volume={db}dB[mus]')
    clips=[]
    for i,ev in enumerate(events,2):
        fx={'click':'SFX_TECH_CLICK.wav','paper':'SFX_PAPER_FLIP.wav'}[ev['cue']]
        ins+=['-i',str(ROOT/'audio_assets'/fx)]
        fc+=[f'[{i}:a]aresample=48000,aformat=channel_layouts=stereo,volume=-24dB,adelay={round(ev["time_sec"]*1000)}:all=1[fx{i}]']
        clips.append(f'[fx{i}]')
    fc.append('[voc][mus]'+''.join(clips)+f'amix=inputs={2+len(clips)}:normalize=0:duration=first[mixed]')
    _render_two_pass_loudnorm(ins,fc,'[mixed]',dur,out)
if __name__=='__main__':
    from original_episode import timed_beats
    from karlo_performance import direct_episode
    from visual_originality import PLAN
    folder=W/'paquete'
    meta=read_json(folder/'metadata.json')
    v=folder/meta['audio_file']
    words=read_json(folder/'WORD_BOUNDARIES.json')
    dur=meta['duration_seconds']
    perf=direct_episode(read_json(folder/PLAN),timed_beats(meta,words,dur),words,dur,v)
    mix(v,dur,[],W/'mezcla.m4a',meta['genre'],perf['sfx_events'],perf['music_drop_window'])
