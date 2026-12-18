"""Synthetic AA1 workflow migration tests; never use personal workflows."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from scripts.add_anatomical_assignment_aa1 import migrate, update_in_place


def graph():
    image = {'id': 1, 'type': 'VAEDecode', 'pos': [0, 0],
             'inputs': [], 'outputs': [
                 {'name': 'IMAGE', 'type': 'IMAGE', 'links': [1]}]}
    face = {'id': 2, 'type': 'RPGRegionalFaceDetector', 'pos': [100, 0],
            'inputs': [], 'outputs': [
                {'name': 'preview', 'type': 'IMAGE', 'links': None},
                {'name': 'regions', 'type': 'RPG_FACE_REGIONS', 'links': [2]}]}
    hand = {'id': 3, 'type': 'RPGRegionalHandDetector', 'pos': [200, 0],
            'inputs': [
                {'name': 'enabled', 'type': 'BOOLEAN', 'link': None,
                 'widget': {'name': 'enabled'}},
                {'name': 'image', 'type': 'IMAGE', 'link': 1},
                {'name': 'mask_a', 'type': 'MASK', 'link': None},
            ],
            'outputs': [
                {'name': 'preview', 'type': 'IMAGE', 'links': None},
                {'name': 'regions', 'type': 'RPG_HAND_REGIONS', 'links': [3]}],
            'widgets_values': [True]}
    builder = {'id': 4, 'type': 'RPGRegionalHandMaskBuilder', 'pos': [300, 0],
               'inputs': [
                   {'name': 'faces', 'type': 'RPG_FACE_REGIONS', 'link': 2},
                   {'name': 'regions', 'type': 'RPG_HAND_REGIONS', 'link': 3}],
               'outputs': []}
    debug = {'id': 5, 'type': 'RPGDebugMarkdown', 'pos': [400, 0],
             'inputs': [], 'outputs': [
                 {'name': 'report_path', 'type': 'STRING', 'links': None}]}
    return {'nodes': [image, face, hand, builder, debug],
            'links': [
                [1, 1, 0, 3, 1, 'IMAGE'],
                [2, 2, 1, 4, 0, 'RPG_FACE_REGIONS'],
                [3, 3, 1, 4, 1, 'RPG_HAND_REGIONS']],
            'last_node_id': 5, 'last_link_id': 3, 'revision': 0}


class AA1MigrationTests(unittest.TestCase):
    def test_add_and_idempotent(self):
        before = graph()
        after = migrate(before)
        self.assertEqual(len(after['nodes']), 6)
        self.assertEqual(len(after['links']), 7)
        self.assertEqual(len(before['nodes']), 5)  # deep-copy
        self.assertEqual(migrate(after), after)
        hand = next(n for n in after['nodes'] if n['type'] == 'RPGRegionalHandDetector')
        aa = next(n for n in after['nodes'] if n['type'] == 'RPGAnatomicalAssignment')
        self.assertEqual(hand['widgets_values'], [True, False])
        self.assertEqual(aa['widgets_values'], [False, .75, .30])
        self.assertEqual({p['name'] for p in aa['outputs']}, {'assignment', 'report'})
        debug = next(n for n in after['nodes'] if n['type'] == 'RPGDebugMarkdown')
        self.assertIsNotNone(next(p for p in debug['inputs']
                                  if p['name'] == 'anatomical_assignment_report')['link'])

    def test_refuses_partial_or_bad_graph(self):
        bad = graph()
        bad['nodes'][3]['inputs'][0]['link'] = None
        with self.assertRaises(ValueError):
            migrate(bad)
        bad = graph()
        bad['nodes'][2]['inputs'].append({
            'name': 'body_for_assignment', 'type': 'BOOLEAN', 'link': None,
            'widget': {'name': 'body_for_assignment'}})
        with self.assertRaisesRegex(ValueError, 'Partial'):
            migrate(bad)

    def test_atomic_local_update_and_idempotency(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'synthetic.json'
            path.write_text(json.dumps(graph()), encoding='utf-8')
            self.assertTrue(update_in_place(path))
            first = path.read_bytes()
            self.assertFalse(update_in_place(path))
            self.assertEqual(path.read_bytes(), first)


if __name__ == '__main__':
    unittest.main()
