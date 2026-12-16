import copy
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import karlo_performance as performance
import miga
from audio_generator import _match_narration_gain
from caption_timing import rendered_captions
from ensamblador_final import generate_kinetic_ass
from original_scene_renderer import value_at
from revision_local_miga import inspect_layout, shot_jobs
from visual_originality import validate_scene


def model():
    scene = dict(strategy="Señalar una caída", camera=dict(pos=[0,1,6],at=[0,1,0]),
                 sky=["#bbccee","#dddddd"],gesture="point",nodes=[
                     dict(miga.block([0,1,0],[.42]*3,"#776644"),focus=True,curve="fall",
                          keys=[dict(t=1,pos=[.5,.25,0])])])
    miga.place_host(scene)
    return scene


def tone(path, source="sine=440:r=48000:d=1"):
    subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",source,str(path)],check=True)
    return path


class Acting(unittest.TestCase):
    def test_mouth_pauses_and_rounds_without_moving_the_timeline(self):
        words = [dict(text="Pa",start=0,end=.5),dict(text="u",start=.75,end=1)]
        sizes = performance.articulation(words,np.ones(24))
        self.assertEqual(len(sizes),24)
        self.assertLess(sizes[0][1],sizes[9][1])
        self.assertLess(sizes[23][0],sizes[9][0])
        self.assertEqual(sizes[12:18],[[.132,.018,.025]]*6)
        self.assertEqual(performance.articulation(words,np.zeros(24)),[[.132,.018,.025]]*24)
        with self.assertRaises(ValueError):
            performance.articulation(words[::-1],np.ones(24))

    def test_frame_clock_rebuilds_only_the_facial_performance(self):
        scenes = [model(),model()]
        words = [dict(text="Karlo",start=0,end=4)]
        beats = [dict(start_sec=0),dict(start_sec=3.95)]
        voice = np.sin(np.linspace(0,np.pi,96))
        with patch.object(performance,"voice_energy",return_value=voice) as energy:
            def run():
                return performance.direct_episode(scenes,beats,words,4,"test.wav")
            self.assertEqual(run()["facial_shots"],["SH01","SH02"])
            saved = copy.deepcopy(scenes)
            run()
            self.assertEqual(scenes,saved)
            self.assertEqual(energy.call_count,2)
            for scene,n in zip(scenes,(95,1)):
                validate_scene(scene)
                parts = list(performance._face_parts(scene["nodes"][-1]))
                mouth = next(p for p in parts if p["facial"]=="mouth")
                self.assertEqual(len(mouth["speech"]),n)
                if n > 1:
                    eyes = [p for p in parts if p["facial"]=="eye"]
                    self.assertTrue(any("size" in k for k in eyes[0]["keys"]))
                    self.assertEqual([k["t"] for k in eyes[0]["keys"]],[k["t"] for k in eyes[1]["keys"]])
                mouth["speech"][0] = [0,1,1]
                with self.assertRaisesRegex(ValueError,"facial"):
                    validate_scene(scene)

    def test_sound_follows_contact_and_leaves_the_greeting_clear(self):
        scenes = [dict(nodes=[],sound={"cue":"click","at":.5}) for _ in range(4)]
        scenes[1]["sound"]["at"] = 1.
        scenes[2]["reactionAt"] = .4
        scenes[2]["sound"]["at"] = .4
        beats = [dict(start_sec=t,music_drop=(i==2)) for i,t in enumerate([0,2,3,8])]
        data = performance.direct_episode(scenes,beats,[],10,None)
        self.assertEqual(len(data["sfx_events"]),2)
        self.assertAlmostEqual(data["sfx_events"][0]["time_sec"],(72+48)/24,places=3)
        self.assertLess(data["music_drop_window"][0],5)
        self.assertGreater(data["music_drop_window"][1],5)
        self.assertEqual(data["facial_shots"],[])
        with self.assertRaisesRegex(ValueError,"intervalo"):
            performance.direct_episode(scenes,beats[::-1],[],10,None)

    def test_no_effect_begins_over_the_greeting(self):
        data = performance.direct_episode([dict(nodes=[]),dict(nodes=[])],
            [dict(start_sec=0),dict(start_sec=1.5,sfx_cue="riser")],[],5,None)
        self.assertEqual(data["sfx_events"],[])

    def test_missing_or_overlapping_mouth_tracks_fail(self):
        for marks in ([],[dict(text="Una",start=0,end=.4),dict(text="vez",start=.3,end=.7)]):
            with self.assertRaises(ValueError):
                performance.articulation(marks,np.ones(24))

    def test_audio_gain_and_silent_or_truncated_voice(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            sample = tone(folder/"take.wav")
            quiet = tone(folder/"quiet.wav","sine=440:r=48000:d=1,volume=.15")
            muted = tone(folder/"silent.wav","anullsrc=r=48000:d=1")
            self.assertAlmostEqual(_match_narration_gain(sample,sample),.92,places=3)
            self.assertAlmostEqual(_match_narration_gain(sample,quiet),1.41)
            self.assertEqual(len(performance.voice_energy(sample,24)),24)
            with self.assertRaisesRegex(ValueError,"audible"):
                performance.voice_energy(muted,24)
            with self.assertRaisesRegex(ValueError,"reloj"):
                performance.voice_energy(sample,48)
            with self.assertRaisesRegex(ValueError,"audible"):
                _match_narration_gain(sample,muted)

    def test_subtitles_follow_words_split_pauses_and_fit_long_terms(self):
        words = ["Soy","Karlo.","Electromagnetismo","tridimensional."]
        rows = [dict(text=w,start=t,end=t+.4) for w,t in zip(words,[0,.4,1.5,2.4])]
        with tempfile.TemporaryDirectory() as tmp:
            marks = Path(tmp)/"words.json"
            marks.write_text(json.dumps(rows))
            target = Path(tmp)/"subtitles.ass"
            script = " ".join(words)
            generate_kinetic_ass(script,3,target,"",word_boundaries_file=marks)
            self.assertEqual(rendered_captions(target,dict(script=script),3),3)
            text = target.read_text()
            self.assertIn(r"\t(400,445,",text)
            self.assertLess(min(map(int,re.findall(r"\\fs(\d+)",text))),78)
            self.assertIn("0:00:02.40",text)


class Motion(unittest.TestCase):
    def test_egl_and_three_follow_the_same_curves(self):
        nodes = [dict(pos=[0,2,0],keys=[dict(t=1,pos=[4,-2,2])],curve=mode)
                 for mode in ("linear","fall","smooth")]
        nodes.append(dict(speech=[[.12,.02,.025],[.1,.07,.025],[.12,.02,.025]]))
        js = """
            import {vector} from './MigaCamera.mjs';
            const out=JSON.parse(process.argv[1]).map(n=>vector(n,n.speech?'size':'pos',.25,[0,0,0]));
            console.log(JSON.stringify(out));
        """
        actual = json.loads(subprocess.check_output(["node","--input-type=module","-e",js,json.dumps(nodes)],
                                                   cwd=ROOT/"motion_engine"))
        expected = [value_at(n,"size" if "speech" in n else "pos",.25,[0,0,0]) for n in nodes]
        np.testing.assert_allclose(actual,expected)
        self.assertEqual(actual[1],[1,1.75,.5])
        self.assertEqual(actual[-1],nodes[-1]["speech"][1])

    def test_invalid_motion_and_sound_are_rejected_pre_render(self):
        scene = model()
        for material in ("water","stone","skin"):
            scene["nodes"][0]["material"] = material
            validate_scene(scene)
        with self.assertRaisesRegex(ValueError,"sonido"):
            validate_scene(dict(scene,sound=dict(cue="click",at=2)))
        scene["nodes"][0]["curve"]="unknown"
        with self.assertRaisesRegex(ValueError,"trayectoria"):
            validate_scene(scene)

    def test_invalid_saved_reaction_and_reversed_fall_are_rejected(self):
        scene = model()
        with self.assertRaisesRegex(ValueError,"reacción"):
            validate_scene(dict(scene,reactionAt=float("nan")))
        scene["nodes"][0]["keys"][0]["pos"][1] = 3
        with self.assertRaisesRegex(ValueError,"caída"):
            validate_scene(scene)

    def test_incomplete_or_mismatched_inspector_report_blocks_render(self):
        jobs = shot_jobs([model()],[0],24)
        for report in ([],[dict(id="SH02",fotogramas=24,incidencias=[])],
                       [dict(id="SH01",fotogramas=23,incidencias=[])]):
            with patch("revision_local_miga.subprocess.run") as call:
                call.return_value.stdout=json.dumps(report)
                with self.assertRaisesRegex(ValueError,"dictamen"):
                    inspect_layout(jobs)

    def test_proof_must_be_visible_for_at_least_one_frame(self):
        scene = model()
        scene["nodes"][0].update(proof="objeto",visibleDuring=[.45,.46])
        report = inspect_layout(shot_jobs([scene],[0],2))
        self.assertTrue(any("no tiene fotogramas" in issue for issue in report[0]["incidencias"]))

    def test_clip_retries_bad_media_once_and_aborts_on_second_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"test.mp4"
            def draw(jobs,**kwargs):
                dest.write_bytes(b"clip")
                return {str(dest):True}
            with (patch("remotion_renderer.render_remotion_batch",side_effect=draw) as renderer,
                  patch.object(miga,"verify_frames",side_effect=[RuntimeError("corto"),None])):
                miga.render_segment({},dest,12,"prueba")
                self.assertEqual(renderer.call_count,2)
                self.assertTrue(miga.signed_clip(dest))
            with (patch("remotion_renderer.render_remotion_batch",side_effect=draw) as renderer,
                  patch.object(miga,"verify_frames",side_effect=RuntimeError("corto"))):
                with self.assertRaisesRegex(RuntimeError,"corto"):
                    miga.render_segment({},dest,12,"prueba")
                self.assertFalse(miga.signed_clip(dest))
                self.assertEqual(renderer.call_count,2)

    def test_bad_resolution_and_bad_clock_are_never_signed(self):
        with tempfile.TemporaryDirectory() as tmp:
            clip=Path(tmp)/"bad.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","testsrc2=size=96x160:rate=25",
                            "-frames:v","12","-c:v","libx264",str(clip)],check=True)
            with self.assertRaisesRegex(RuntimeError,"24 fps"):
                miga.sign_clip(clip,12,"prueba")
            with patch.object(miga,"FRAME_SIZE",(96,160)), self.assertRaisesRegex(RuntimeError,"24 fps"):
                miga.sign_clip(clip,12,"prueba")
            self.assertFalse(miga.signed_clip(clip))
