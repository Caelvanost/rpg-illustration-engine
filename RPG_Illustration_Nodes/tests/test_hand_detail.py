import json
import unittest
from unittest.mock import patch
import torch
from RPG_Illustration_Nodes.hand_detail import RPGRegionalHandDetailer, approvals, validate_plan
from RPG_Illustration_Nodes.face_detail import image_digest

class HandDetailTests(unittest.TestCase):
    def setUp(self):
        self.image=torch.zeros(1,64,64,3)
        a=torch.zeros(64,64);a[10:20,10:20]=.5
        b=torch.zeros(64,64);b[35:45,35:45]=1
        self.plan={'status':'review_required','image_digest':image_digest(self.image),
            'hands':{1:{'slot':'a','box':[8,8,24,24],'alpha':a},
                     2:{'slot':'a','box':[32,32,48,48],'alpha':b}}}
        self.node=RPGRegionalHandDetailer()
    def run_detail(self,enabled=True,ids='[1,2]',plan=None):
        return self.node.detail(self.image,enabled,ids,123,16,5,.45,512,.35,
            plan=self.plan if plan is None else plan,model=object(),vae=object(),
            positive_a=[],negative_a=[])
    def test_disabled_and_empty(self):
        with patch('RPG_Illustration_Nodes.hand_detail.sample_patch') as sample:
            for enabled,ids in [(False,'invalid'),(True,'[]')]:
                out,report=self.run_detail(enabled,ids)
                self.assertIs(out,self.image)
                self.assertEqual(json.loads(report)['status'],'disabled_or_no_approval')
            sample.assert_not_called()
    def test_invalid_approval(self):
        for raw in ('[1,1]','[true]','[13]','{}'):
            with self.assertRaises(ValueError):approvals(True,.45,raw)
    def test_unavailable_id(self):
        with patch('RPG_Illustration_Nodes.hand_detail.sample_patch') as sample:
            out,report=self.run_detail(ids='[1,3]')
            self.assertIs(out,self.image)
            self.assertEqual(json.loads(report)['unavailable_ids'],[3])
            sample.assert_not_called()
    def test_stale_plan(self):
        self.plan['image_digest']='stale'
        with self.assertRaises(ValueError):self.run_detail()
    def test_overlap_rejected(self):
        self.plan['hands'][2]=dict(self.plan['hands'][1])
        with self.assertRaises(ValueError):validate_plan(self.image,self.plan)
    def test_sequential_composite_same_slot(self):
        with patch('RPG_Illustration_Nodes.hand_detail.sample_patch',side_effect=lambda image,*args:torch.ones_like(image)) as sample:
            out,report=self.run_detail()
        self.assertEqual(sample.call_count,2)
        self.assertEqual([r['seed'] for r in json.loads(report)['retouches']],[123,124])
        expected=(self.plan['hands'][1]['alpha']+self.plan['hands'][2]['alpha'])[None,...,None].expand_as(out)
        self.assertTrue(torch.equal(out,expected))
    def test_single_approval(self):
        with patch('RPG_Illustration_Nodes.hand_detail.sample_patch',side_effect=lambda image,*args:torch.ones_like(image)) as sample:
            out,_=self.run_detail(ids='[2]')
        sample.assert_called_once()
        self.assertTrue(torch.equal(out,self.plan['hands'][2]['alpha'][None,...,None].expand_as(out)))
