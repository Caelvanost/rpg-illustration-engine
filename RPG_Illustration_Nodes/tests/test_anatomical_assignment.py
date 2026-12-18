"""AA1 CPU-only synthetic regression tests; no private image or model required."""
import copy
import json
import unittest

import torch

from RPG_Illustration_Nodes.anatomical_assignment import (
    RPGAnatomicalAssignment, _frame, assign_bodies,
)
from RPG_Illustration_Nodes.face_detail import image_digest


def person(nose=None, torso=(), count=18):
    points = [0, 0, 0] * count
    if nose is not None:
        points[0:3] = [*nose, 1]
    for index, xy in zip((1, 2, 5, 8, 11), torso):
        points[index * 3:index * 3 + 3] = [*xy, 1]
    return {'pose_keypoints_2d': points}


class AA1Tests(unittest.TestCase):
    def setUp(self):
        self.faces = [
            {'slot': 'a', 'box': [10, 10, 30, 30]},
            {'slot': 'b', 'box': [70, 10, 90, 30]},
        ]

    def test_face_links_unique_bodies_and_hand_ids_stay_observations(self):
        people = [person((20, 20), [(20, 35), (22, 38)]),
                  person((80, 20), [(80, 35), (82, 38)])]
        hands = [{'id': 8, 'person': 0, 'slot': None}]
        old_hands = copy.deepcopy(hands)
        rows = assign_bodies(people, self.faces, hands, {}, ['a', 'b'], 128, 128)
        self.assertEqual([r['slot'] for r in rows], ['a', 'b'])
        self.assertEqual(rows[0]['hand_candidate_ids'], [8])
        self.assertEqual(hands, old_hands)

    def test_crossed_arms_not_used_for_body_identity(self):
        a = torch.zeros(128, 128)
        b = torch.zeros(128, 128)
        a[:, :64] = 1
        b[:, 64:] = 1
        rows = assign_bodies([person((20, 20), [(20, 40), (22, 45)])],
                             self.faces, [], {'a': a, 'b': b}, ['a', 'b'], 128, 128)
        self.assertEqual(rows[0]['slot'], 'a')
        self.assertEqual(rows[0]['reason'], 'face_and_body_mask')

    def test_face_mask_conflict_abstains(self):
        b = torch.ones(128, 128)
        a = torch.zeros(128, 128)
        rows = assign_bodies([person((20, 20), [(20, 40), (22, 45)])],
                             self.faces, [], {'a': a, 'b': b}, ['a', 'b'], 128, 128)
        self.assertIsNone(rows[0]['slot'])
        self.assertEqual(rows[0]['reason'], 'conflicting_face_and_body_masks')

    def test_mask_only_requires_two_torso_joints_and_clear_margin(self):
        a = torch.zeros(128, 128)
        b = torch.zeros(128, 128)
        a[30:100, :64] = 1
        p = person(None, [(20, 40), (22, 44)])
        rows = assign_bodies([p], self.faces, [], {'a': a, 'b': b}, ['a', 'b'], 128, 128)
        self.assertEqual(rows[0]['slot'], 'a')
        p = person(None, [(20, 40)])
        rows = assign_bodies([p], self.faces, [], {'a': a, 'b': b}, ['a', 'b'], 128, 128)
        self.assertIsNone(rows[0]['slot'])
        rows = assign_bodies([person(None, [(20, 40), (22, 44)])],
                             self.faces, [], {'a': a, 'b': a}, ['a', 'b'], 128, 128)
        self.assertIsNone(rows[0]['slot'])

    def test_duplicate_pose_for_one_face_abstains(self):
        people = [person((20, 20)), person((21, 21))]
        rows = assign_bodies(people, self.faces, [], {}, ['a', 'b'], 128, 128)
        self.assertEqual([r['slot'] for r in rows], [None, None])
        self.assertEqual(rows[0]['reason'], 'multiple_bodies_for_face')

    def test_duplicate_slot_via_masks_abstains(self):
        mask = torch.ones(128, 128)
        p = person(None, [(10, 50), (12, 55)])
        rows = assign_bodies([p, p], [], [], {'a': mask}, ['a'], 128, 128)
        self.assertEqual([r['slot'] for r in rows], [None, None])
        self.assertEqual(rows[1]['reason'], 'multiple_bodies_for_slot')

    def test_body25_eye_indices_when_nose_missing(self):
        points = [0, 0, 0] * 25
        # BODY-25: 15/16 are eyes; 14 is a knee, not an eye.
        points[15*3:15*3+3] = [19, 20, 1]
        points[16*3:16*3+3] = [21, 20, 1]
        points[14*3:14*3+3] = [100, 105, 1]
        rows = assign_bodies([{'pose_keypoints_2d': points}],
                             self.faces, [], {}, ['a', 'b'], 128, 128)
        self.assertEqual(rows[0]['slot'], 'a')

    def test_missing_body_and_no_head_or_torso_abstain(self):
        rows = assign_bodies([{'pose_keypoints_2d': []}, person(None)],
                             self.faces, [], {}, ['a', 'b'], 128, 128)
        self.assertEqual([r['slot'] for r in rows], [None, None])

    def test_canvas_validation(self):
        payload = {'canvas_width': 128, 'canvas_height': 128, 'people': []}
        self.assertEqual(_frame([payload], 100, 100), [])
        with self.assertRaisesRegex(ValueError, 'canvas'):
            _frame([payload], 129, 129)
        with self.assertRaisesRegex(ValueError, 'one DWPose'):
            _frame([payload, payload], 100, 100)

    def test_disabled_lazy(self):
        obj = RPGAnatomicalAssignment()
        self.assertEqual(obj.check_lazy_status(False, image=None), [])
        data, _ = obj.assign(False)
        self.assertEqual(data['status'], 'disabled')

    def test_node_same_image_digests_and_no_pose_report_leak(self):
        image = torch.zeros(1, 128, 128, 3)
        digest = image_digest(image)
        common = {'status': 'review_required', 'width': 128, 'height': 128,
                  'image_digest': digest, 'active': ['a'], 'mask_digests': {}}
        faces = dict(common, regions=[self.faces[0]])
        hand = dict(common, source='dwpose', regions=[{'id': 1, 'person': 0, 'box': [5, 5, 20, 20]}],
                    pose_keypoints=[{'canvas_width': 128, 'canvas_height': 128,
                                     'people': [person((20, 20))]}])
        node = RPGAnatomicalAssignment()
        result, text = node.assign(True, image=image, hand_regions=hand, face_regions=faces)
        self.assertEqual(result['assigned_count'], 1)
        self.assertNotIn('image_digest', text)
        self.assertNotIn('pose_keypoints_2d', text)
        self.assertEqual(json.loads(text)['bodies'][0]['hand_candidate_ids'], [1])
        stale = dict(faces, image_digest='not-current')
        with self.assertRaisesRegex(ValueError, 'identical'):
            node.assign(True, image=image, hand_regions=hand, face_regions=stale)

    def test_no_body_toggle_fails_closed(self):
        image = torch.zeros(1, 128, 128, 3)
        common = {'status': 'review_required', 'width': 128, 'height': 128,
                  'image_digest': image_digest(image), 'active': ['a'],
                  'mask_digests': {}, 'regions': []}
        hand = dict(common, source='dwpose')
        result, _ = RPGAnatomicalAssignment().assign(
            True, image=image, hand_regions=hand, face_regions=common)
        self.assertEqual(result['status'], 'body_pose_not_enabled')

    def test_hand_detector_retains_pose_only_when_opted_in(self):
        from unittest.mock import patch
        from RPG_Illustration_Nodes.hand_regions import RPGRegionalHandDetector

        payload = [{'canvas_width': 128, 'canvas_height': 128,
                    'people': [person((20, 20))]}]
        image = torch.zeros(1, 128, 128, 3)
        detector = RPGRegionalHandDetector()
        with patch('RPG_Illustration_Nodes.hand_regions.run_dwpose', return_value=payload) as run:
            _, regions, report = detector.detect(
                True, '[]', .5, .15, image=image, scene={'active': ['a']},
                mode='automatic', body_for_assignment=True)
            self.assertEqual(regions['pose_keypoints'], payload)
            self.assertNotIn('pose_keypoints', json.loads(report))
            run.assert_called_once()
            self.assertTrue(run.call_args.kwargs['body_for_assignment'])


if __name__ == '__main__':
    unittest.main()
