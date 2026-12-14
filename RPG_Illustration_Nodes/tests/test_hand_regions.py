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

    def test_auto_padded_coordinates(self):
        from RPG_Illustration_Nodes.hand_regions import automatic_boxes
        points=[v for i in range(21) for v in (10+i,20+i,1)]
        rows,skipped=automatic_boxes([{'canvas_width':64,'canvas_height':64,
            'people':[{'hand_left_keypoints_2d':points}]}],60,60)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['box'],[8,18,33,43])
        self.assertEqual(rows[0]['valid_points'],21)
        self.assertEqual(skipped,[])
    def test_auto_missing_points(self):
        from RPG_Illustration_Nodes.hand_regions import automatic_boxes
        rows,skipped=automatic_boxes({'canvas_width':64,'canvas_height':64,
            'people':[{'hand_right_keypoints_2d':[0,0,0]*21}]},60,60)
        self.assertEqual(rows,[])
        self.assertEqual(skipped[0]['reason'],'insufficient_points')
    def test_auto_bad_canvas(self):
        from RPG_Illustration_Nodes.hand_regions import automatic_boxes
        with self.assertRaises(ValueError):
            automatic_boxes({'canvas_width':60,'canvas_height':60,'people':[]},60,60)
    def test_auto_disabled_no_inference(self):
        from unittest.mock import patch
        with patch('RPG_Illustration_Nodes.hand_regions.run_dwpose') as run:
            _,data,_=RPGRegionalHandDetector().detect(False,'invalid',.5,.15,mode='automatic')
            self.assertEqual(data['status'],'disabled')
            run.assert_not_called()

    def test_auto_preserves_joint_indices(self):
        from RPG_Illustration_Nodes.hand_regions import automatic_boxes
        points=[v for i in range(21) for v in (10+i,20+i,0 if i==3 else 1)]
        rows,_=automatic_boxes({'canvas_width':64,'canvas_height':64,
            'people':[{'hand_left_keypoints_2d':points}]},60,60)
        self.assertEqual(rows[0]['joint_indices'],[i for i in range(21) if i!=3])

    @staticmethod
    def _candidate(i,person,dx=0,side='right',joint_shift=0):
        points=[[20+j*3+dx,30+j*2+joint_shift] for j in range(21)]
        return dict(id=i,person=person,side=side,box=[10+dx,20,110+dx,120],
                    valid_points=21,joint_indices=list(range(21)),keypoints=points)

    def test_dedup_near_identical(self):
        from RPG_Illustration_Nodes.hand_regions import deduplicate_hands
        a=self._candidate(1,0);b=self._candidate(2,1,dx=3)
        rows,duplicates=deduplicate_hands([a,b])
        self.assertEqual([r['id'] for r in rows],[1])
        self.assertEqual((duplicates[0]['removed_id'],duplicates[0]['kept_id']),(2,1))

    def test_dedup_different_sides_preserves_overlap(self):
        from RPG_Illustration_Nodes.hand_regions import deduplicate_hands
        a=self._candidate(1,0);b=self._candidate(2,1,side='left')
        rows,duplicates=deduplicate_hands([a,b])
        self.assertEqual(duplicates,[])
        self.assertEqual([r['slot'] for r in associate_hands(rows,{},['a'])],[None,None])

    def test_dedup_distinct_joints_and_ambiguous_chain(self):
        from RPG_Illustration_Nodes.hand_regions import deduplicate_hands
        a=self._candidate(1,0);b=self._candidate(2,1,joint_shift=20)
        self.assertEqual(len(deduplicate_hands([a,b])[0]),2)
        b=self._candidate(2,1,dx=5);c=self._candidate(3,2,dx=10)
        self.assertEqual(len(deduplicate_hands([a,b,c])[0]),3)
