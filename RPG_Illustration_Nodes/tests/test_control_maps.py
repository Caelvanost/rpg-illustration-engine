"""CPU regression tests for v0.6; optional preprocessors are mocked."""
import sys
import types
import unittest
from unittest.mock import patch
import torch
from RPG_Illustration_Nodes.control_maps import (
    RPGControlMap, RPGControlPreset, preset_config, effective_config, isolate, merge_pose_maps)
from RPG_Illustration_Nodes.conditioning import RPGOptionalControlNet
from RPG_Illustration_Nodes.graphics_debug import snapshot_graph


class ControlMapsTests(unittest.TestCase):
    def options(self, **kw):
        return dict(kind='openpose', mode='regional', resolution=1024, lineart_method='realistic',
                    depth_model='depth_anything_v2_vitb.pth', bbox_detector='yolo_nas_m_fp16.onnx',
                    pose_estimator='dw-ll_ucoco_384.onnx', detect_body=True, detect_hand=True,
                    detect_face=True, xinsir_scaling=True) | kw

    def test_presets(self):
        for kind in ('scribble', 'lineart', 'openpose', 'depth'):
            self.assertEqual(effective_config(True, .8, 0, .6, preset_config('Custom', kind)), (True, .8, 0, .6))
        s, l, p, d = RPGControlPreset().select('Depth + Lineart')
        self.assertEqual(effective_config(True, .8, 0, .6, s), (False, 0., 0., 1.))
        self.assertEqual(effective_config(False, .8, 0, .6, l), (True, .3, 0., .85))
        self.assertFalse(p['enabled'])
        self.assertEqual(d['strength'], 1.)

    def test_disabled_preset_bypasses_map(self):
        n = RPGOptionalControlNet()
        p = preset_config('Depth Only', 'lineart')
        self.assertEqual(n.check_lazy_status(True, .8, preset=p, image=None, vae=None), [])
        self.assertEqual(n.apply('p','n',True,'(None)',.8,0,.65,preset=p), ('p','n'))

    def test_manual_lazy(self):
        n = RPGControlMap()
        self.assertEqual(n.check_lazy_status('openpose','manual',manual_map=None,sketch=None,scene=None), ['manual_map'])
        x = torch.rand(1,8,8,3)
        self.assertIs(n.prepare(**self.options(mode='manual'), manual_map=x)[0], x)

    def test_mask_alignment_and_white_background(self):
        x = torch.zeros(1,8,8,3)
        mask = torch.zeros(1,8,8)
        mask[:,:,:4] = 1
        y = isolate(x, mask)
        self.assertTrue(torch.equal(y[:,:,:4], x[:,:,:4]))
        self.assertTrue(torch.all(y[:,:,4:] == 1))
        with self.assertRaises(ValueError):
            isolate(x, torch.ones(1,8,4))

    def test_regional_only_active(self):
        x = torch.zeros(1,8,8,3)
        masks = {'mask_a': torch.ones(1,8,8), 'mask_c': torch.ones(1,8,8)}
        n = RPGControlMap()
        self.assertEqual(n.check_lazy_status('openpose','regional', scene={'active':['a','c']},
            sketch=x, mask_a=None, mask_b=None, mask_c=None), ['mask_a','mask_c'])
        with patch('RPG_Illustration_Nodes.control_maps._aux', side_effect=[x+.2,x+.5]) as call:
            out, = n.prepare(**self.options(), sketch=x, scene={'active':['a','c']}, **masks)
        self.assertEqual(call.call_count, 2)
        self.assertTrue(torch.allclose(out, x+.6))

    def test_scribble_and_missing_aux(self):
        x = torch.rand(1,8,8,3)
        n = RPGControlMap()
        self.assertTrue(torch.equal(n.prepare(**self.options(kind='scribble', mode='automatic'),sketch=x)[0],1-x))
        with patch.dict(sys.modules, {'nodes':types.SimpleNamespace(NODE_CLASS_MAPPINGS={})}):
            with self.assertRaisesRegex(RuntimeError,'comfyui_controlnet_aux'):
                n.prepare(**self.options(kind='depth', mode='automatic'),sketch=x)

    def test_debug_effective_preset_and_no_prompt_leak(self):
        prompt = {'1':{'class_type':'RPGControlPreset','inputs':{'preset':'Depth Only'}},
                  '2':{'class_type':'RPGOptionalControlNet','inputs':{'enabled':False,'strength':.3,'start_percent':0,'end_percent':.65,'preset':['1',3]}},
                  '3':{'class_type':'CLIPTextEncode','inputs':{'text':'secret'}}}
        report = snapshot_graph(prompt)
        self.assertEqual(report['nodes'][1]['effective_submitted']['strength'],1.)
        self.assertNotIn('secret',str(report))

    def test_native_call_with_preset(self):
        class Loader:
            def load_controlnet(self, name):
                return (name,)
        class Apply:
            def apply_controlnet(self, **kw):
                self_check.assertEqual(kw['strength'], .3)
                self_check.assertEqual(kw['end_percent'], .85)
                return ('p2', 'n2')
        self_check = self
        module = types.SimpleNamespace(ControlNetLoader=Loader, ControlNetApplyAdvanced=Apply)
        with patch.dict(sys.modules, {'nodes': module}):
            n = RPGOptionalControlNet()
            config = preset_config('Depth + Lineart', 'lineart')
            self.assertEqual(n.check_lazy_status(False, .0, preset=config, image=None), ['image'])
            self.assertEqual(n.apply('p','n',False,'model',.0,0,.65,image='map',preset=config), ('p2','n2'))

    def test_map_dispatch(self):
        n = RPGControlMap()
        x = torch.zeros(1,8,8,3)
        for method, name in [('realistic','LineArtPreprocessor'), ('coarse','LineArtPreprocessor'),
                             ('anime','AnimeLineArtPreprocessor'), ('anyline','AnyLineArtPreprocessor_aux')]:
            with patch('RPG_Illustration_Nodes.control_maps._aux', return_value=x) as call:
                n.prepare(**self.options(kind='lineart', mode='automatic', lineart_method=method), sketch=x)
                self.assertEqual(call.call_args.args[0],name)
                if method in ('realistic','coarse'):
                    self.assertEqual(call.call_args.kwargs['coarse'], 'enable' if method=='coarse' else 'disable')
