"""CPU tests: simulate Ollama replies and native ComfyUI operations; never contact a remote service."""
import itertools
import json
import sys
import types
import unittest
from unittest.mock import patch
import torch
from RPG_Illustration_Nodes.scene import SLOTS
from RPG_Illustration_Nodes.prompts import KEYS, RPGPromptValidator
from RPG_Illustration_Nodes.ollama_local import generate, endpoint, schema_for, RPGOllamaSettings
from RPG_Illustration_Nodes.staged import (RPGSplitSceneInputs, RPGCharacterProfile, RPGIdentityAnalyzer,
    RPGSketchAnalyzer, RPGPromptSynthesis, RPGPromptBuilderV4, IDENTITY_KEYS, SCENE_FIELDS, _CACHE)
from RPG_Illustration_Nodes.conditioning import RPGOptionalControlNet


def cfg():
    return RPGOllamaSettings().settings(url='http://127.0.0.1:11434',model='qwen3-vl:8b-instruct',num_ctx=16384,
      num_predict=4096,temperature=.1,top_p=.9,vlm_seed=42,max_retries=2,timeout_seconds=300)[0]


def params(active='abc', sketch=True):
    kw={f'enable_{s}':s in active for s in SLOTS}
    kw.update(enable_sketch=sketch,narrative='Three adult adventurers resting after a journey.',art_direction='Fantasy digital illustration',image_size=32,sketch_image_size=64)
    for i,s in enumerate(SLOTS):
        kw[f'character_name_{s}']='Name'+s
        kw[f'trigger_{s}']='id_'+s
        kw[f'image_{s}']=torch.full((1,10,16,3),i/10)
        kw[f'profile_{s}']=RPGCharacterProfile().profile('automatic')[0]
    kw['image_sketch']=torch.ones(1,16,10,3)
    return kw


class SplitTests(unittest.TestCase):
    def test_all_128_combinations(self):
        for flags in itertools.product((False,True),repeat=7):
            active=''.join(s for s,b in zip(SLOTS,flags) if b)
            visual,debug,count,roles,scene=RPGSplitSceneInputs().assemble(**params(active,flags[-1]))
            self.assertEqual(count,len(active));self.assertEqual(tuple(visual['portraits']),tuple(active))
            self.assertEqual(scene['active'],tuple(active))
            self.assertEqual(set(scene['profiles']),set(active))
            self.assertEqual(visual['sketch'] is not None,flags[-1])
            for i,s in enumerate(SLOTS):
                if s in active:
                    img=visual['portraits'][s]
                    self.assertEqual(tuple(img.shape),(1,32,32,3))
                    self.assertAlmostEqual(img[0,16,16,0].item(),i/10,places=5)
            if flags[-1]:self.assertEqual(tuple(visual['sketch'].shape),(1,64,64,3))
    def test_lazy_manual(self):
        p=params('bc',False)
        for s in SLOTS:p[f'image_{s}']=None
        p['profile_b']=None
        p['profile_c']=RPGCharacterProfile().profile('manual',identity='grey eyes')[0]
        n=RPGSplitSceneInputs();self.assertEqual(n.check_lazy_status(**p),['profile_b'])
        p['profile_b']=RPGCharacterProfile().profile('automatic')[0]
        self.assertEqual(n.check_lazy_status(**p),['image_b'])
    def test_missing_sketch_and_manual(self):
        p=params('',True);del p['image_sketch']
        with self.assertRaisesRegex(ValueError,'no sketch'):RPGSplitSceneInputs().assemble(**p)
        p=params('a',False);p['profile_a']=RPGCharacterProfile().profile('manual')[0]
        with self.assertRaisesRegex(ValueError,'manual profile'):RPGSplitSceneInputs().assemble(**p)
    def test_no_images_text_only(self):
        p=params('a',False);del p['image_a']
        visual,_,_,_,scene=RPGSplitSceneInputs().assemble(**p)
        self.assertEqual(visual,{'portraits':{},'sketch':None})
        with patch('RPG_Illustration_Nodes.staged.generate') as call:
            out,_=RPGIdentityAnalyzer().analyze(visual,scene,cfg(),False,0)
            self.assertEqual(json.loads(out)['a']['source'],'unknown');call.assert_not_called()


class ClientTests(unittest.TestCase):
    def test_loopback_only(self):
        for url in ('https://127.0.0.1:11434','http://example.org','http://127.0.0.1@evil.com','http://127.0.0.1/path','http://127.0.0.1?x=y'):
            with self.assertRaises(ValueError):endpoint(url)
        self.assertEqual(endpoint('http://127.0.0.1:11434/'),'http://127.0.0.1:11434/api/generate')
    def test_retry_and_strict_schema(self):
        responses=[{'done':True,'done_reason':'length','response':'{"x":"cut', 'prompt_eval_count':100,'eval_count':4096},
                   {'done':True,'done_reason':'stop','response':'{"y":"wrong"}'},
                   {'done':True,'done_reason':'stop','response':'{"x":"correct"}','prompt_eval_count':100,'eval_count':8}]
        with patch('RPG_Illustration_Nodes.ollama_local.post',side_effect=responses) as post:
            result,report=generate(cfg(),'system','prompt',['x'],[b'png'])
            self.assertEqual(result,{'x':'correct'});self.assertEqual(post.call_count,3)
            payloads=[x.args[1] for x in post.call_args_list]
            self.assertEqual(payloads[0]['format'],schema_for(['x']))
            self.assertEqual(payloads[0]['options']['num_predict'],4096)
            self.assertEqual(payloads[1]['options']['num_predict'],8192)
            self.assertEqual(payloads[0]['keep_alive'],0);self.assertFalse(payloads[0]['stream'])
            self.assertEqual(payloads[0]['images'],['cG5n']);self.assertIn('input_tokens=100',report)
    def test_failure_after_bounded_attempts(self):
        with patch('RPG_Illustration_Nodes.ollama_local.post',return_value={'done':True,'done_reason':'stop','response':'{}'}) as post:
            with self.assertRaisesRegex(ValueError,'no valid response'):generate(cfg(),'','',['x'])
            self.assertEqual(post.call_count,3)
    def test_no_image_field_for_text(self):
        with patch('RPG_Illustration_Nodes.ollama_local.post',return_value={'done':True,'done_reason':'stop','response':'{"x":"ok"}'}) as post:
            generate(cfg(),'','',['x']);self.assertNotIn('images',post.call_args.args[1])
    def test_cloud_model_rejected(self):
        with patch('RPG_Illustration_Nodes.ollama_local.post') as post:
            with self.assertRaisesRegex(ValueError,'local model'):generate({**cfg(),'model':'foo:cloud'},'','',['x'])
            post.assert_not_called()


class PipelineTests(unittest.TestCase):
    def setUp(self):_CACHE.clear()
    def fake_generate(self,config,system,prompt,keys,images=(),stage=''):
        data={k:'' for k in keys}
        if stage.startswith('Identity'):
            data['hair']='brown hair';data['eyes']='grey eyes'
        elif stage=='Sketch':
            data['role_a']='woman on left';data['clothing_a']='linen shirt';data['expression_a']='closed eyes'
        else:
            for s in SLOTS:
                if 'identity_'+s in data:
                    data['identity_'+s]='grey eyes, short brown hair'
                    data['clothing_'+s]='linen shirt'
                    data['role_'+s]={'a':'woman on left','b':'central man','c':'woman on right'}.get(s,'figure in background')
                    data['expression_'+s]='closed eyes'
            data.update(interaction='Namea near Nameb, character C smiling',environment='library',composition='three figures',style='digital illustration',negative_style='graphite')
        return data,'mock '+stage
    def test_separation_cache_and_manual_overrides(self):
        p=params();p['profile_a']=RPGCharacterProfile().profile('manual',identity='black hair, blue eyes',clothing_override='plain linen dress',expression_override='eyes closed')[0]
        visual,_,_,_,scene=RPGSplitSceneInputs().assemble(**p)
        self.assertNotIn('a',visual['portraits'])
        with patch('RPG_Illustration_Nodes.staged.generate',side_effect=self.fake_generate) as call:
            ident,report=RPGIdentityAnalyzer().analyze(visual,scene,cfg(),True,0)
            self.assertEqual(call.call_count,2)
            self.assertTrue(all(len(c.args[4])==1 for c in call.call_args_list))
            self.assertTrue(all('narrative' not in c.args[2].lower() for c in call.call_args_list))
            p2={**scene,'narrative':'Changed scene'}
            _,cache_report=RPGIdentityAnalyzer().analyze(visual,p2,cfg(),True,0)
            self.assertEqual(call.call_count,2);self.assertIn('cache hit',cache_report)
            sk,rep=RPGSketchAnalyzer().analyze(visual,scene,cfg())
            self.assertEqual(call.call_count,3);self.assertEqual(len(call.call_args.args[4]),1)
            self.assertNotIn('id_a',call.call_args.args[2]);self.assertNotIn('black hair',call.call_args.args[2])
            raw,resolved,_,_=RPGPromptSynthesis().synthesize(scene,ident,sk,cfg())
            self.assertEqual(call.call_count,4);self.assertEqual(len(call.call_args.args),4)
            obj=json.loads(raw);self.assertEqual(tuple(obj),KEYS)
            self.assertEqual(obj['character_a'],'black hair, blue eyes, plain linen dress')
            self.assertEqual(obj['character_d'],'')
            valid,report=RPGPromptValidator().validate(raw,resolved)
            self.assertIn('id_a, black hair',json.loads(valid)['character_a'])
            prompts=RPGPromptBuilderV4().build(valid,resolved,'bad anatomy')
            self.assertEqual(len(prompts),9);self.assertIn('eyes closed',prompts[2]);self.assertNotIn('id_b',prompts[2])
            self.assertNotIn('Namea',prompts[0]);self.assertNotIn('character C',prompts[0]);self.assertIn('central man',prompts[0]);self.assertIn('woman on right',prompts[0]);self.assertIn('Character A positive',prompts[-1])
    def test_zero_slots_and_sketch_disabled(self):
        visual,_,_,_,scene=RPGSplitSceneInputs().assemble(**params('',False))
        with patch('RPG_Illustration_Nodes.staged.generate',side_effect=self.fake_generate) as call:
            ids,_=RPGIdentityAnalyzer().analyze(visual,scene,cfg(),True,0)
            sk,_=RPGSketchAnalyzer().analyze(visual,scene,cfg())
            self.assertEqual(call.call_count,0)
            raw,resolved,_,_=RPGPromptSynthesis().synthesize(scene,ids,sk,cfg())
            self.assertEqual(call.call_count,1)
            self.assertTrue(all(json.loads(raw)['character_'+s]=='' for s in SLOTS))
    def test_cache_revision_and_disable(self):
        visual,_,_,_,scene=RPGSplitSceneInputs().assemble(**params('a',False))
        with patch('RPG_Illustration_Nodes.staged.generate',side_effect=self.fake_generate) as call:
            for cache,rev in ((True,0),(True,0),(True,1),(False,1)):
                RPGIdentityAnalyzer().analyze(visual,scene,cfg(),cache,rev)
            self.assertEqual(call.call_count,3)


class ExtraControlTests(unittest.TestCase):
    def test_disabled_no_native_load(self):
        n=RPGOptionalControlNet()
        self.assertEqual(n.check_lazy_status(False,.5,image=None,vae=None),[])
        self.assertEqual(n.apply('p','n',False,'(None)',.5,0,.65),('p','n'))
    def test_native_call(self):
        calls=[]
        class Loader:
            def load_controlnet(self,name):calls.append(name);return ('control',)
        class Apply:
            def apply_controlnet(self,**kw):calls.append(kw);return 'p2','n2'
        m=types.ModuleType('nodes');m.ControlNetLoader=Loader;m.ControlNetApplyAdvanced=Apply
        with patch.dict(sys.modules,{'nodes':m}):
            n=RPGOptionalControlNet()
            self.assertEqual(n.check_lazy_status(True,.5,image=None,vae=None),['image','vae'])
            self.assertEqual(n.apply('p','n',True,'model',.5,0,.65,image='map',vae='vae'),('p2','n2'))
            self.assertEqual(calls[0],'model');self.assertEqual(calls[1]['image'],'map')
            with self.assertRaisesRegex(ValueError,'prepared control image'):n.apply('p','n',True,'model',.5,0,.65)

if __name__=='__main__':unittest.main()
