"""CPU unit tests; native ComfyUI hook calls are simulated, not GPU tests."""
import itertools
import json
import sys
import types
import unittest
from unittest.mock import patch
import torch
from RPG_Illustration_Nodes.scene import RPGSceneInputs, SLOTS
from RPG_Illustration_Nodes.prompts import RPGPromptValidator, RPGPromptBuilder, KEYS
from RPG_Illustration_Nodes.conditioning import RPGRegionalConditioning, RPGCharacterConditioning, RPGControlNetSwitch


def scene(active):
    return {'active': tuple(active), 'triggers': {s: f'id_{s}' for s in SLOTS},
            'interaction_triggers': '', 'style_triggers': ''}


class SceneTests(unittest.TestCase):
    def test_all_128_combinations(self):
        n = RPGSceneInputs()
        for flags in itertools.product((False, True), repeat=7):
            slots = (*SLOTS, 'sketch')
            kw = dict(zip(('enable_'+s for s in slots), flags))
            kw.update(narrative='A fantasy illustration', art_direction='Digital art', image_size=32)
            kw.update({f'trigger_{s}': f'id_{s}' for s in SLOTS})
            kw.update({f'image_{s}': None for s in slots})
            needed = n.check_lazy_status(**kw)
            self.assertEqual(needed, [f'image_{s}' for s,flag in zip(slots,flags) if flag])
            for i,s in enumerate(slots):
                if kw['enable_'+s]:
                    kw['image_'+s] = torch.full((1,10,16,3), i / 10)
            batch, prompt, count, roles, config = n.assemble(**kw)
            self.assertEqual(count, sum(flags[:6]))
            self.assertEqual(config['active'], tuple(s for s in SLOTS if kw['enable_'+s]))
            if any(flags):
                self.assertEqual(tuple(batch.shape),(sum(flags),32,32,3))
                for i,s in enumerate([s for s in slots if kw['enable_'+s]]):
                    self.assertAlmostEqual(batch[i,16,16,0].item(), slots.index(s)/10, places=5)
                    self.assertIn(f'Image {i+1}: '+('Composition Sketch' if s=='sketch' else f'Character {s.upper()}'), roles)
            else:
                self.assertIsNone(batch)
                self.assertEqual(roles,'No images supplied.')
            for s in SLOTS:
                self.assertEqual(f'id_{s}' in prompt, kw['enable_'+s])

    def test_active_without_ref(self):
        n=RPGSceneInputs(); kw={f'enable_{s}': s=='c' for s in SLOTS};kw.update(enable_sketch=False,narrative='Portrait',art_direction='',image_size=32,description_c='red cloak')
        self.assertEqual(n.check_lazy_status(**kw), [])
        batch,prompt,count,roles,config=n.assemble(**kw)
        self.assertIsNone(batch);self.assertEqual(count,1);self.assertIn('red cloak',prompt)

    def test_missing_sketch_fails(self):
        kw={f'enable_{s}':False for s in SLOTS};kw.update(enable_sketch=True,narrative='',art_direction='',image_size=32)
        with self.assertRaisesRegex(ValueError,'no sketch'):
            RPGSceneInputs().assemble(**kw)


class PromptTests(unittest.TestCase):
    def test_all_64_active_combinations(self):
        for flags in itertools.product((False,True),repeat=6):
            active=[s for s,flag in zip(SLOTS,flags) if flag]
            conf=scene(active)
            raw=json.dumps({**{f'character_{s}':f'LoRA: ID_{s.upper()}, blue coat, blue coat' for s in SLOTS},'style':'digital art','environment':'library','unknown':'ignore'})
            valid,report=RPGPromptValidator().validate(raw,conf);data=json.loads(valid)
            self.assertEqual(tuple(data),KEYS)
            for s in SLOTS:
                self.assertEqual(data[f'character_{s}'],f'id_{s}, blue coat' if s in active else '')
            out=RPGPromptBuilder().build(valid,conf,'bad hands, bad hands')
            self.assertEqual(len(out),8)
            self.assertEqual(out[1].count('bad hands'),1)
            self.assertEqual('no people' in out[0],not active)
            for i,s in enumerate(SLOTS):
                self.assertEqual(bool(out[i+2]),s in active)
                if s in active:
                    self.assertIn('digital art',out[i+2])
                    self.assertTrue(out[i+2].startswith('id_'+s))

    def test_exact_unicode_and_prefix(self):
        conf=scene('abc');conf['triggers'].update(a='elodie',b='hugo',c='nora')
        raw=json.dumps({'character_a':'Élodie, short black hair, LoRA: hugo, elodie','character_b':'Hugo, short brown hair','character_c':'Nora, freckles','character_d':'unwanted','environment':'library','interaction':'walking','style':'digital illustration','negative_style':'paper texture'})
        valid,report=RPGPromptValidator().validate(raw,conf);d=json.loads(valid)
        self.assertEqual(d['character_a'],'elodie, short black hair')
        self.assertEqual(d['character_b'],'hugo, short brown hair');self.assertEqual(d['character_c'],'nora, freckles')
        self.assertEqual(d['character_d'],'');self.assertEqual(d['character_f'],'')
        self.assertIn('Added missing key: character_f',report)
        self.assertIn('inserted exact trigger',report)
        self.assertIn('paper texture',RPGPromptBuilder().build(valid,conf,'bad hands')[1])

    def test_bad_json_rejected(self):
        for raw in ('{bad', '[]','{"style":"a","style":"b"}'):
            with self.assertRaises(ValueError):RPGPromptValidator().validate(raw,scene(''))

    def test_fenced_json_and_nonstring(self):
        raw='```json\n{"style":null,"character_a":45}\n```'
        valid,report=RPGPromptValidator().validate(raw,scene('a'))
        self.assertEqual(json.loads(valid)['character_a'],'id_a');self.assertIn('non-string',report)


class NamingTests(unittest.TestCase):
    def config(self):
        conf=scene('abc')
        conf['names']={'a':'Élodie','b':'Hugo','c':'Nora','d':'Lucie'}
        conf['triggers'].update(a='Elodie_V1',b='HUGO_id',c='nóra',d='lucie_id')
        conf['style_triggers']='ArtÉ_V2'
        conf['interaction_triggers']='Pose_X'
        return conf

    def test_names_separate_from_triggers(self):
        conf=self.config()
        raw=json.dumps({
            'character_a':"Élodie, Élodie's blue eyes, café-colored cloak, Nora's hair, LoRA: HUGO_id",
            'character_b':'HUGO, brown hair, Elodie_V1 next to a tree',
            'character_c':'Nora, freckles, NORA, nóra, curled hair',
            'character_d':'Lucie',
            'interaction':'Élodie on the left, Hugo in center, Nora on right, Nora greets Hugo, Lucie enters, Pose_X',
            'composition':'Elodie_V1 on left, HUGO_id in center, Nora on right',
            'environment':'café, garden, lucie_id near doorway',
            'style':'ArtÉ_V2, digital illustration, Hugo portrait',
            'negative_style':'paper texture, Nora face'})
        valid,report=RPGPromptValidator().validate(raw,conf)
        data=json.loads(valid)
        self.assertEqual(data['character_a'],'Elodie_V1, blue eyes, cafe-colored cloak')
        self.assertEqual(data['character_b'],'HUGO_id, brown hair')
        self.assertEqual(data['character_c'],'nóra, freckles, curled hair')
        self.assertEqual(data['character_d'],'')
        self.assertEqual(data['style'],'ArtÉ_V2, digital illustration')
        self.assertEqual(data['environment'],'cafe, garden')
        self.assertIn('figure on the left',data['interaction'])
        self.assertIn('character C greets character B',data['interaction'])
        self.assertNotIn('Lucie',data['interaction'])
        self.assertIn('dropped mixed-identity',report)
        self.assertIn('review spatial meaning',report)
        self.assertEqual(RPGPromptValidator().validate(valid,conf)[0],valid)
        gp,gn,pa,pb,pc,*_=RPGPromptBuilder().build(valid,conf,'bad hands, Élodie face, papier mâché')
        self.assertIn('ArtÉ_V2',gp)
        self.assertIn('Pose_X',gp)
        self.assertIn('papier mache',gn)
        self.assertNotIn('Elodie_V1',gp)
        self.assertNotIn('HUGO_id',pa)
        self.assertNotIn('nóra',pb)
        self.assertTrue(pc.startswith('nóra, '))

    def test_no_trigger_and_word_boundaries(self):
        conf=scene('a')
        conf['names']={'a':'Ann'}
        conf['triggers']['a']=''
        valid,_=RPGPromptValidator().validate(json.dumps({'character_a':'Ann, anniversary dress, Anne, blue eyes','composition':'Ann on right, banner'}),conf)
        d=json.loads(valid)
        self.assertEqual(d['character_a'],'anniversary dress, Anne, blue eyes')
        self.assertEqual(d['composition'],'figure on right, banner')

    def test_ambiguous_names_rejected(self):
        conf=self.config();conf['names']['b']='Elodie'
        with self.assertRaisesRegex(ValueError,'ambiguous name/trigger'):
            RPGPromptValidator().validate('{}',conf)

    def test_exact_accented_and_case_variants(self):
        conf=scene('a');conf['triggers']['a']='ÉLF, elf'
        valid,_=RPGPromptValidator().validate('{"character_a":"Elf, blue cloak"}',conf)
        self.assertEqual(json.loads(valid)['character_a'],'ÉLF, elf, blue cloak')
        self.assertTrue(RPGPromptBuilder().build(valid,conf,'')[2].startswith('ÉLF, elf, blue cloak'))

    def test_scene_names_and_mapping(self):
        n=RPGSceneInputs()
        kw={f'enable_{s}':s in 'ac' for s in SLOTS}
        kw.update(enable_sketch=False,narrative='A portrait',art_direction='',image_size=32,
                  character_name_a='Élodie',character_name_b='Hugo',character_name_c='Nora',
                  image_a=torch.zeros(1,8,8,3),image_c=torch.zeros(1,8,8,3))
        _,prompt,count,roles,config=n.assemble(**kw)
        self.assertEqual(count,2)
        self.assertEqual(roles,'Image 1: Character A (Élodie)\nImage 2: Character C (Nora)')
        self.assertIn('Character A Name:\nÉlodie',prompt)
        self.assertNotIn('Hugo',prompt)
        self.assertEqual(config['names']['b'],'Hugo')


class ConditioningTests(unittest.TestCase):
    def test_region_routing_all_64(self):
        n=RPGRegionalConditioning()
        for flags in itertools.product((False,True),repeat=6):
            active=[s for s,f in zip(SLOTS,flags) if f];conf=scene(active)
            for solo_mask in (False,True):
                kw={f'{k}_{s}':None for s in SLOTS for k in ('positive','negative','mask')}
                kw.update(global_positive=None,global_negative=None)
                needed=n.check_lazy_status(conf,solo_mask,**kw)
                expected={f'{k}_{s}' for s in active for k in ('positive','negative')}
                masked=len(active)>1 or (len(active)==1 and solo_mask)
                if masked:expected.update('mask_'+s for s in active)
                if not active or masked:expected.update(('global_positive','global_negative'))
                self.assertEqual(set(needed),expected)

    def test_native_call_routing_mocked(self):
        calls=[]
        class Props:
            def set_properties(self,**kw):calls.append(('mask',kw['positive_NEW']));return ([kw['positive_NEW']],[kw['negative_NEW']])
        class Combine:
            def combine(self,a,b,c,d):return a+c,b+d
        class Default:
            def set_default_and_combine(self,a,b,c,d):calls.append(('default',c));return a+[c],b+[d]
        module=types.ModuleType('comfy_extras.nodes_hooks');module.PairConditioningSetProperties=Props;module.PairConditioningCombine=Combine;module.PairConditioningSetDefaultAndCombine=Default
        with patch.dict(sys.modules,{'comfy_extras':types.ModuleType('comfy_extras'),'comfy_extras.nodes_hooks':module}):
            n=RPGRegionalConditioning();kw={'global_positive':'GP','global_negative':'GN'}
            for s in 'bdf':kw.update({f'positive_{s}':'P'+s,f'negative_{s}':'N'+s,f'mask_{s}':torch.ones(1,8,8)})
            self.assertEqual(n.combine(scene('bdf'),1,False,**kw),(['Pb','Pd','Pf','GP'],['Nb','Nd','Nf','GN']))
            self.assertEqual(calls,[('mask','Pb'),('mask','Pd'),('mask','Pf'),('default','GP')])
            self.assertEqual(n.combine(scene('d'),1,False,**kw),('Pd','Nd'))
            self.assertEqual(n.combine(scene(''),1,False,**kw),('GP','GN'))
            kw['mask_b']=torch.zeros(1,8,8)
            with self.assertRaisesRegex(ValueError,'empty or invalid mask'):n.combine(scene('bdf'),1,False,**kw)

    def test_character_hook_mocked(self):
        calls=[]
        class Hook:
            def create_hook(self,**kw):calls.append(kw);return ('hook',)
        class ClipHook:
            def apply_hooks(self,**kw):calls.append(kw);return ('hooked clip',)
        class Encode:
            def encode(self,clip,text):return ((clip,text),)
        h=types.ModuleType('comfy_extras.nodes_hooks');h.CreateHookLora=Hook;h.SetClipHooks=ClipHook
        nd=types.ModuleType('nodes');nd.CLIPTextEncode=Encode
        with patch.dict(sys.modules,{'comfy_extras':types.ModuleType('comfy_extras'),'comfy_extras.nodes_hooks':h,'nodes':nd}):
            n=RPGCharacterConditioning()
            self.assertEqual(n.encode('base','portrait','bad anatomy','(None)',.85,.85,''),(('base','portrait'),('base','bad anatomy')))
            self.assertEqual(calls,[])
            self.assertEqual(n.encode('base','portrait','bad anatomy','example.safetensors',.85,.85,'blurry'),(('hooked clip','portrait'),('hooked clip','bad anatomy, blurry')))
            self.assertTrue(calls[1]['apply_to_conds']);self.assertFalse(calls[1]['schedule_clip'])

    def test_controlnet_switch(self):
        n=RPGControlNetSwitch();kw={f'{b}_{s}':None for b in ('base','controlled') for s in ('positive','negative')}
        self.assertEqual(n.check_lazy_status(False,**kw),['base_positive','base_negative'])
        self.assertEqual(n.check_lazy_status(True,**kw),['controlled_positive','controlled_negative'])
        self.assertEqual(n.select(False,base_positive='p',base_negative='n'),('p','n'))

if __name__=='__main__':unittest.main()
