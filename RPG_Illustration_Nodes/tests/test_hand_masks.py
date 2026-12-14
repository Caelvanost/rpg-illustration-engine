import unittest
import torch
from RPG_Illustration_Nodes.hand_masks import build_hand_masks, hand_support, RPGRegionalHandMaskBuilder

class HandMaskTests(unittest.TestCase):
    def test_multiple_hands_per_slot(self):
        regions={'active':['a'],'regions':[
            {'id':1,'slot':'a','reason':'solo','box':[8,8,24,24]},
            {'id':2,'slot':'a','reason':'solo','box':[40,40,56,56]}]}
        plans,rows=build_hand_masks(regions,{'regions':[]},{},64,64,0,0,2)
        self.assertEqual(set(plans),{1,2})
        self.assertFalse(((plans[1]['alpha']>0)&(plans[2]['alpha']>0)).any())
    def test_face_unknown_and_neighbor_exclusion(self):
        regions={'active':['a','b'],'regions':[
            {'id':1,'slot':'a','box':[8,8,48,48]},
            {'id':2,'slot':None,'box':[30,30,40,40]}]}
        faces={'regions':[{'box':[8,8,16,16]}]}
        own=torch.ones(64,64);other=torch.zeros(64,64);other[:,44:]=1
        plans,rows=build_hand_masks(regions,faces,{'a':own,'b':other},64,64,0,2,4)
        alpha=plans[1]['alpha']
        self.assertEqual(float(alpha[6:18,6:18].sum()),0)
        self.assertEqual(float(alpha[28:42,28:42].sum()),0)
        self.assertEqual(float(alpha[:,42:].sum()),0)
        self.assertEqual(rows[1]['status'],'unassigned')
    def test_joint_envelope_clipped_to_box(self):
        row={'box':[8,8,40,40],'keypoints':[[12,12],[18,18],[25,25]],'joint_indices':[0,1,2]}
        support,method=hand_support(row,64,64,.08)
        self.assertEqual(method,'joint_envelope')
        self.assertGreater(float(support.sum()),0)
        self.assertLess(float(support.sum()),32*32)
        self.assertEqual(float(support[:8].sum()+support[40:].sum()+support[:,:8].sum()+support[:,40:].sum()),0)
    def test_insufficient_area(self):
        regions={'active':['a'],'regions':[{'id':1,'slot':'a','reason':'solo','box':[8,8,24,24]}]}
        plans,rows=build_hand_masks(regions,{'regions':[{'box':[8,8,24,24]}]},{},64,64,0,0,0)
        self.assertEqual(plans,{})
        self.assertEqual(rows[0]['status'],'insufficient_area')
    def test_disabled(self):
        preview,data,_=RPGRegionalHandMaskBuilder().build(False,5,10,16,.25,.08,True)
        self.assertEqual(data['status'],'disabled')
        self.assertEqual(tuple(preview.shape),(1,64,64,3))
    def test_stale_face_rejected(self):
        from RPG_Illustration_Nodes.face_detail import image_digest
        image=torch.zeros(1,64,64,3)
        regions={'status':'review_required','width':64,'height':64,'image_digest':image_digest(image),'active':['a']}
        with self.assertRaises(ValueError):
            RPGRegionalHandMaskBuilder().build(True,5,10,16,.25,.08,True,regions=regions,faces={'status':'disabled'},image=image)
