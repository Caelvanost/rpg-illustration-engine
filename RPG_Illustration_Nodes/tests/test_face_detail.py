import unittest
from unittest.mock import patch
import torch
from RPG_Illustration_Nodes.face_detail import (build_masks, composite, image_digest,
    RPGRegionalFaceMaskBuilder, RPGRegionalFaceDetailer)
from RPG_Illustration_Nodes.debug_export import RPGDebugMarkdown

class DetailTests(unittest.TestCase):
    def setUp(self):
        self.image=torch.zeros(1,32,32,3)
        a=torch.zeros(32,32); a[:,:18]=1
        b=torch.zeros(32,32); b[:,16:]=1
        self.masks={'a':a,'b':b}
        self.regions={'active':['a','b'],'regions':[
            {'slot':'a','box':[2,4,19,24],'reason':'mask_overlap'},
            {'slot':'b','box':[15,4,30,24],'reason':'mask_overlap'}]}
        self.plans,self.rows=build_masks(self.regions,self.masks,32,32,1,1,2,.1)

    def test_mask_protection(self):
        a,b=self.plans['a']['alpha'],self.plans['b']['alpha']
        self.assertGreater(float(a.max()),0)
        self.assertGreater(float(b.max()),0)
        self.assertFalse((a[:,15:]>0).any())
        self.assertFalse((b[:,:19]>0).any())
        self.assertFalse(((a>0)&(b>0)).any())

    def test_unknown_face_protection(self):
        self.regions['regions'].append({'slot':None,'box':[2,4,12,24]})
        p,_=build_masks(self.regions,self.masks,32,32,0,0,0,.05)
        self.assertFalse((p['a']['alpha'][4:24,2:12]>0).any())

    def test_composite_exact_outside_mask(self):
        original=torch.rand(1,32,32,3)
        a=self.plans['a']['alpha']
        out=composite(original,torch.ones_like(original),a)
        self.assertTrue(torch.equal(out[0][a==0],original[0][a==0]))

    def test_disabled_lazy(self):
        n=RPGRegionalFaceMaskBuilder()
        self.assertEqual(n.check_lazy_status(False,regions=None,image=None),[])
        d=RPGRegionalFaceDetailer()
        self.assertEqual(d.check_lazy_status(False,.25,plan=None,model=None,approve_a=True),[])
        opts=dict(enabled=False,detail_seed=1,steps=16,cfg=5.,denoise=.25,target_size=512,padding=.35)
        with patch('RPG_Illustration_Nodes.face_detail.sample_patch') as f:
            out,_=d.detail(self.image,**opts)
            self.assertIs(out,self.image)
            f.assert_not_called()

    def test_sequential_composite_and_slot_selection(self):
        d=RPGRegionalFaceDetailer()
        plan={'image_digest':image_digest(self.image),'slots':self.plans}
        opts=dict(enabled=True,detail_seed=1,steps=16,cfg=5.,denoise=.25,target_size=512,padding=.5,
                  plan=plan,model=object(),vae=object(),approve_a=True,approve_b=True,
                  positive_a='pa',negative_a='na',positive_b='pb',negative_b='nb')
        with patch('RPG_Illustration_Nodes.face_detail.sample_patch',
                   side_effect=lambda image,*args:torch.ones_like(image)) as f:
            out,_=d.detail(self.image,**opts)
            self.assertEqual(f.call_count,2)
            self.assertEqual([c.args[4] for c in f.call_args_list],['pa','pb'])
        support=(self.plans['a']['alpha']>0)|(self.plans['b']['alpha']>0)
        self.assertTrue(torch.equal(out[0][~support],self.image[0][~support]))
        self.assertTrue((out[0][support]>0).all())
        self.assertEqual(float(self.image.sum()),0)

    def test_debug_opt_in(self):
        n=RPGDebugMarkdown()
        self.assertEqual(n.check_lazy_status(True,face_report=None),[])
        self.assertEqual(n.check_lazy_status(True,include_detailers=True,face_report=None),['face_report'])
        self.assertEqual(n.check_lazy_status(False,include_detailers=True,face_report=None),[])

    def test_stale_plan_refused(self):
        plan={'image_digest':image_digest(self.image),'slots':self.plans}
        with self.assertRaisesRegex(ValueError, 'stale'):
            RPGRegionalFaceDetailer().detail(torch.ones_like(self.image),True,1,16,5.,.25,512,.35,
                                               plan=plan,approve_a=True)

    def test_missing_region_never_samples(self):
        plan={'slots':{}}
        with patch('RPG_Illustration_Nodes.face_detail.sample_patch') as f:
            out,_=RPGRegionalFaceDetailer().detail(self.image,True,1,16,5.,.25,512,.35,
                                                    plan=plan,approve_a=True)
            self.assertIs(out,self.image)
            f.assert_not_called()
