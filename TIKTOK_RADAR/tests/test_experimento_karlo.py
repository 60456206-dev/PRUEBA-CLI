"""Pruebas del recorrido de la palabra a la acción en la maqueta de Karlo."""
import copy
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from karlo_experiment import _event_frame, apply_discovery, validate_experiment
from karlo_performance import _face_parts, direct_episode
from miga import author_scene, block, place_host
from original_scene_renderer import value_at
from original_episode import timed_beats
from revision_miga import approved, review_frames
from scholar_researcher import ScriptReviewError
from visual_originality import validate_scene, design_scenes


def raw_scene(mode="contact", anchor="toca"):
    ball = dict(shape="sphere", pos=[0,1.3,0], size=[.4]*3, color="#ff5544", curve="fall")
    base = block([0,0,0],[2,.2,1],"#446655")
    end = [0,-.4,0]
    if mode == "roll":
        ball.update(curve="linear",pos=[-.6,.3,0])
        end = [.6,.3,0]
    if mode == "response":
        end = [0,.3,0]
        base.update(endPos=[0,-.25,0])
    return dict(sky=["#ddeeff","#eeccbb"],camera=dict(pos=[0,1,6],at=[0,.72,0],fov=36,move="arc"),
                sound=dict(cue="click",at=.1),subjectIndex=0,
                motion=dict(nodeIndex=0,field="pos",end=end),
                nodes=[ball,base,block([0,-.5,-1],[2,.1,1],"#553322")],
                demonstration=dict(mode=mode,anchor=anchor,referenceIndex=1,
                                   cause="bola roja",effect="plataforma de madera"))


class ExperimentTest(unittest.TestCase):
    def test_italian_greeting_cannot_trigger_the_experiment(self):
        text = "Ciao, amici! Soy Karlo. ¡Mira esto! La bola toca la caja."
        beat = dict(text=text, word_start_idx=0, start_sec=0)
        marks = [dict(text=w, start=i*.4, end=i*.4+.32) for i, w in enumerate(text.split())]
        for anchor in ("Ciao", "amici", "soy", "Karlo"):
            with self.subTest(anchor=anchor), self.assertRaisesRegex(ValueError, "saludo"):
                _event_frame(anchor, beat, marks, 120, False)
        frame, word = _event_frame("toca", beat, marks, 120, False)
        self.assertEqual(word, 8)
        self.assertEqual(frame, round((8*.4+.16)*24))

    def setUp(self):
        self.beat = dict(discovery_stage="resultado",word_start_idx=2,word_end_idx=6,
                         text="La bola toca la caja.",start_sec=2,music_drop=True,shot_id="SH02")
        self.words = [dict(text=w,start=2+i*.4,end=2+i*.4+.32) for i,w in enumerate(self.beat["text"].split())]
        self.all_words = [dict(text="Soy",start=0,end=.4),dict(text="Karlo.",start=.5,end=1.2),*self.words]

    def build(self, raw, frames=48):
        with patch("editorial_director._call_gemini_json",return_value=raw):
            scene=author_scene("Caída",beat=self.beat,marks=self.words,frames=frames)
        scene.update(strategy="La esfera llega al apoyo")
        place_host(scene,"chaleco")
        validate_scene(scene)
        validate_experiment(scene,self.beat,self.all_words,frames)
        return scene

    def test_gravity_stops_at_surface_on_the_spoken_word(self):
        scene=self.build(raw_scene())
        demo=scene["experiment"]
        hit=demo["action_frame"]
        self.assertEqual(hit,round(.96*24))
        self.assertEqual(demo["word_index"],4)
        self.assertAlmostEqual(scene["reactionAt"],hit/47)
        self.assertEqual(scene["sound"]["at"],hit/47)
        self.assertEqual(review_frames(scene,48),(0,hit,hit+6))
        ball=scene["nodes"][0]
        def height(f):
            return value_at(ball,"pos",f/47,[0,0,0])[1]
        self.assertAlmostEqual(height(hit/2),1.05)
        self.assertGreater(height(hit-1),.3)
        self.assertAlmostEqual(height(hit),.3)
        self.assertAlmostEqual(height(47),.3)
        with patch("karlo_performance.voice_energy",return_value=[0.]*96):
            cues=direct_episode([dict(nodes=[]),scene],[dict(start_sec=0),self.beat],self.all_words,4,None)
        self.assertAlmostEqual(cues["sfx_events"][0]["time_sec"],(48+hit)/24,places=3)
        self.assertLess(cues["music_drop_window"][0],(48+hit)/24)
        self.assertGreater(cues["music_drop_window"][1],(48+hit)/24)

    def test_response_waits_and_reaction_follows_the_result(self):
        scene=self.build(raw_scene("response"))
        d=scene["experiment"]
        hit,result=d["action_frame"],d["result_frame"]
        base=scene["nodes"][1]
        self.assertGreater(result,hit)
        self.assertEqual(scene["reactionAt"],result/47)
        self.assertEqual(value_at(base,"pos",hit/47,[])[1],0)
        self.assertLess(value_at(base,"pos",(hit+1)/47,[])[1],0)
        self.assertEqual(value_at(base,"pos",result/47,[])[1],-.25)
        samples=review_frames(scene,48)
        self.assertEqual(samples[:3],(0,hit,result))
        self.assertGreater(samples[-1],result)
        base["keys"][0]["pos"]=[0,-.1,0]
        with self.assertRaisesRegex(ValueError,"consecuencia"):
            validate_experiment(scene,self.beat,self.all_words,48)

    def test_roll_without_slip_and_locked_comparison(self):
        scene=self.build(raw_scene("roll"))
        ball=scene["nodes"][0]
        for t in [.15,.32,.6,1]:
            x=value_at(ball,"pos",t,[])[0]
            angle=value_at(ball,"rot",t,[0.,0.,0.])[2]
            self.assertAlmostEqual(x+.6,-.2*math.radians(angle))
        self.assertEqual(self.build(raw_scene("compare"))["camera"]["move"],"locked")

    def test_flat_support_excludes_the_bevel_during_contact_and_roll(self):
        for mode in ("contact","roll"):
            raw=raw_scene(mode)
            raw["nodes"][0]["pos"][2]=.49
            raw["motion"]["end"][2]=.49
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError,"cara de apoyo"):
                self.build(raw)

    def test_saved_camera_or_teleport_cannot_change_the_demonstration(self):
        raw=raw_scene("compare")
        raw["camera"]["keys"]=[dict(t=1,pos=[1,2,6])]
        scene=self.build(raw)
        self.assertNotIn("keys",scene["camera"])
        for changes in (dict(move="arc"),dict(move="locked",keys=[dict(t=1,pos=[1,2,6])])):
            scene["camera"].update(changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError,"cámara"):
                validate_experiment(scene,self.beat,self.all_words,48)
        for changes in (dict(ease="hold"),dict(size=[.8]*3)):
            scene=self.build(raw_scene("roll"))
            scene["nodes"][0]["keys"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaisesRegex(ValueError,"causa"):
                validate_experiment(scene,self.beat,self.all_words,48)

    def test_reaction_never_precedes_a_late_response_or_blocks_an_early_contact(self):
        self.words[0].update(end=2.15)
        self.words[1].update(start=2.17,end=2.4)
        self.words[-1].update(start=7.4,end=7.68)
        early=self.build(raw_scene("contact","La bola"),144)
        self.assertEqual(early["reactionAt"],.05)
        scene=self.build(raw_scene("response","caja"),144)
        result=scene["experiment"]["result_frame"]
        self.assertGreater(result/143,.96)
        with patch("karlo_performance.voice_energy",return_value=[0.]*192):
            direct_episode([dict(nodes=[]),scene],[dict(start_sec=0),self.beat],self.all_words,8,None)
        validate_scene(scene)
        brow=next(p for p in _face_parts(scene["nodes"][-1]) if p["facial"]=="brow")
        self.assertEqual(value_at(brow,"pos",result/143,[])[1],brow["pos"][1])
        self.assertGreater(value_at(brow,"pos",(result+1)/143,[])[1],brow["pos"][1])

    def test_attached_pieces_share_the_rotating_pivot_even_after_reindexing(self):
        raw=raw_scene("compare")
        raw["nodes"]=[block([-.5,1.2,0],[.2]*3,"#dd1133"),block([0,1,0],[1.5,.1,.2],"#aa9900"),
                      block([0,.5,0],[.1,1,.2],"#557766"),block([.25,1.2,0],[.2]*3,"#dd1133")]
        raw["motion"]=dict(nodeIndex=1,field="rot",end=[0,0,15])
        raw["demonstration"].update(attached=[3,0],referenceIndex=2)
        raw.update(subjectIndex=1)
        sample=copy.deepcopy(raw)
        scene=self.build(raw)
        d=scene["experiment"]
        self.assertEqual((d["primary"],d["referenceIndex"]),(0,1))
        pivot=scene["nodes"][0]
        self.assertEqual(pivot["pos"],[0,1,0])
        self.assertEqual(pivot["children"][2]["pos"][0],-.5)
        self.assertEqual(value_at(pivot,"rot",1,[0,0,0])[2],15)
        sample["demonstration"]["attached"].append(2)
        with self.assertRaisesRegex(ValueError,"attached"):
            self.build(sample)

    def test_no_fake_or_ambiguous_proof(self):
        for phrase in ("golpea","la","", "la bola toca la caja"):
            with self.subTest(anchor=phrase), self.assertRaisesRegex(ValueError,"anchor"):
                self.build(raw_scene(anchor=phrase))
        raw=raw_scene()
        raw["nodes"][1]["pos"][2]=1
        with self.assertRaisesRegex(ValueError,"cara de apoyo"):
            self.build(raw)
        raw=raw_scene()
        raw["demonstration"]["referenceIndex"]=0
        with self.assertRaisesRegex(ValueError,"dos piezas"):
            self.build(raw)
        raw=raw_scene()
        raw["motion"]["end"]=[0,1.3,0]
        with self.assertRaises(ValueError):
            self.build(raw)
        raw=raw_scene("roll")
        raw["nodes"][0]["size"]=[0,0,0]
        with self.assertRaisesRegex(ValueError, "positivas"):
            self.build(raw)

    def test_open_question_does_not_trigger_a_reaction_or_reveal(self):
        self.beat.update(discovery_stage="prediccion",music_drop=False)
        raw=raw_scene("compare")
        raw.update(gesture="react",reactionAt=.6)
        raw["motion"]["end"]=[0,.75,0]
        self.assertNotIn("reactionAt",self.build(raw))

    def test_stale_voice_or_changed_key_invalidates_experiment(self):
        scene=self.build(raw_scene())
        for frames in [47,49]:
            with self.assertRaises(ValueError):
                validate_experiment(scene,self.beat,self.all_words,frames)
        changed=copy.deepcopy(self.all_words)
        changed[4]["start"]+=.16
        with self.assertRaises(ValueError):
            validate_experiment(scene,self.beat,changed,48)
        key=scene["nodes"][0]["keys"][0]
        key["ease"]="foo"
        with self.assertRaisesRegex(ValueError,"Curva"):
            validate_scene(scene)
        key.update(ease="gravity",pos=[0,2,0])
        with self.assertRaisesRegex(ValueError,"gravedad"):
            validate_scene(scene)

    def test_review_cannot_ignore_a_failed_demonstration(self):
        review=dict(planos=[dict(visible=True,demostracion_clara=False)],
                    portada_legible=True,repeticiones=[],recomendacion="conservar")
        self.assertFalse(approved(review))
        review["planos"][0]["demostracion_clara"]=True
        self.assertTrue(approved(review))

    def test_voice_clock_and_corrected_design_survive_resume(self):
        meta=dict(serie="ingenieria",title="Un apoyo elástico",npc_suit="chaleco",discovery={"resultado":self.beat["text"]},
                  beats=[self.beat])
        outline=dict(treatment="Seguimos la trayectoria de una semilla",setting="Invernadero",
                     locations=["Mesa de selección"],strategies=["La esfera llega al apoyo"])
        with tempfile.TemporaryDirectory() as directory, patch("visual_originality.strategy_conflicts",return_value=[]), \
             patch("miga.location_geometry",return_value=block([0,-1,-1],[1,.1,1],"#665533")), \
             patch("editorial_director._call_gemini_json", side_effect=[
                 outline, raw_scene(anchor="incorrecto"), raw_scene(),outline,raw_scene()]) as provider:
            progress=Path(directory)/"progreso.json"
            def run():
                return design_scenes(meta,[],progress,[48],marks=self.all_words)
            plan=run()
            self.assertEqual(provider.call_count,3)
            self.assertIn("fragmento literal",provider.call_args.args[0])
            self.assertEqual(run(),plan)
            self.assertEqual(provider.call_count,3)
            self.all_words[4]["start"]+=.16
            self.assertNotEqual(run()[0]["experiment"]["action_frame"],plan[0]["experiment"]["action_frame"])
            self.assertEqual(provider.call_count,5)

    def test_fragment_cannot_move_across_learning_stages(self):
        from serie_educativa import DISCOVERY_STAGES
        plan=dict(zip(DISCOVERY_STAGES,["¿Cae?","Suelto.","Cae.","Pesa.","¿Otra?"]))
        script="Soy Karlo. " + " ".join(plan.values())
        with self.assertRaises(ScriptReviewError):
            apply_discovery([dict(text=script,word_start_idx=0,word_end_idx=6)],plan,script)
        beats=[dict(text=txt, word_start_idx=(i+2 if i else 0),word_end_idx=i+2)
               for i,txt in enumerate(["Soy Karlo. ¿Cae?",*list(plan.values())[1:]])]
        marks=[dict(text=w,start=i*.4+(1 if i>=3 else 0),end=i*.4+.35+(1 if i>=3 else 0))
               for i,w in enumerate(script.split())]
        meta=dict(beats=beats,discovery=plan,script=script)
        timed=timed_beats(meta,marks,4)
        self.assertEqual(timed[1]["start_sec"],2.2)
        self.assertTrue(timed[2]["music_drop"])
        meta["script"]+=" Sí."
        with self.assertRaises(ScriptReviewError):
            timed_beats(meta,marks,4)
