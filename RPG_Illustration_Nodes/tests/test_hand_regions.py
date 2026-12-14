import unittest
import torch
from RPG_Illustration_Nodes.hand_regions import parse_boxes, associate_hands, RPGRegionalHandDetector

class HandRegionsTests(unittest.TestCase):
    def test_multiple_hands_one_slot(self):
        rows=parse_boxes('[[0,0,4,4],[4,4,8,8]]',8,8)
        self.assertEqual([r['slot'] for r in associate_hands(rows,{},['a'])],['a','a'])
    def test_ambiguous(self):
        rows=parse_boxes('[[0,0,4,4]]',8,8)
        masks={'a':torch.ones(8,8),'b':torch.ones(8,8)}
        self.assertIsNone(associate_hands(rows,masks,['a','b'])[0]['slot'])
    def test_overlap(self):
        rows=parse_boxes('[[0,0,4,4],[2,2,8,8]]',8,8)
        self.assertEqual([r['slot'] for r in associate_hands(rows,{},['a'])],[None,None])
    def test_invalid_box(self):
        with self.assertRaises(ValueError):parse_boxes('[[0,0,9,4]]',8,8)
    def test_disabled(self):
        _,data,_=RPGRegionalHandDetector().detect(False,'invalid',.5,.15)
        self.assertEqual(data['status'],'disabled')
