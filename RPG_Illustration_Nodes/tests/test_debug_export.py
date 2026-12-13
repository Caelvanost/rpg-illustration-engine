"""CPU-only regression tests for local reports and workflow migration."""
from datetime import datetime, timezone
import copy
import math
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

from RPG_Illustration_Nodes.debug_export import RPGDebugMarkdown, SECTIONS, render_report
from scripts.add_debug_export import SOURCES, add_debug_export


def values():
    return {key: f'{title}: é\n```\nsecond line' for key, title, _ in SECTIONS}


def sample_graph():
    nodes = []
    for _, kind, name in SOURCES:
        node = next((n for n in nodes if n['type'] == kind), None)
        if node is None:
            node = {'id': len(nodes) + 1, 'type': kind, 'pos': [0, 0], 'size': [100, 100],
                    'order': len(nodes), 'outputs': [], 'widgets_values': ['unchanged']}
            nodes.append(node)
        node['outputs'].append({'name': name, 'type': 'STRING', 'links': None})
    return {'nodes': nodes, 'links': [], 'last_node_id': 100, 'last_link_id': 200, 'extra': {'keep': True}}


class DebugExportTests(unittest.TestCase):
    def test_disabled_no_io_or_lazy_request(self):
        n = RPGDebugMarkdown()
        with patch.dict(sys.modules, {'folder_paths': None}):
            self.assertEqual(n.save(False), ('',))
        self.assertEqual(n.check_lazy_status(False, identity_analysis=None), [])
        self.assertEqual(n.check_lazy_status(True, identity_analysis=None, identity_report='ok'), ['identity_analysis'])
        self.assertTrue(math.isnan(n.IS_CHANGED(True)))
        self.assertEqual(n.IS_CHANGED(False), 'disabled')

    def test_report_contains_nine_sections_and_preserves_text(self):
        data = values()
        report = render_report(data, datetime(2026, 12, 13, tzinfo=timezone.utc))
        for key, title, lang in SECTIONS:
            self.assertIn(f'## {title}\n\n````{lang}\n{data[key]}\n````', report)
        self.assertEqual(report.count('\n## '), 9)

    def test_missing_field_rejected_before_io(self):
        with patch.dict(sys.modules, {'folder_paths': None}):
            with self.assertRaisesRegex(ValueError, 'identity_analysis'):
                RPGDebugMarkdown().save(True)

    def test_unique_local_reports_and_no_temp_files(self):
        with tempfile.TemporaryDirectory() as root:
            folder_paths = types.SimpleNamespace(get_output_directory=lambda: root)
            with patch.dict(sys.modules, {'folder_paths': folder_paths}):
                n = RPGDebugMarkdown()
                first, = n.save(True, **values())
                second, = n.save(True, **values())
                self.assertNotEqual(first, second)
                self.assertEqual(Path(first).parent, Path(root).resolve() / 'RPG_Debug')
                self.assertIn('é', Path(first).read_text(encoding='utf-8'))
                self.assertEqual(set(Path(first).parent.iterdir()), {Path(first), Path(second)})

    def test_migration_preserves_existing_nodes_and_wires(self):
        original = sample_graph()
        snapshot = copy.deepcopy(original)
        graph = add_debug_export(original, True)
        self.assertEqual(original, snapshot)
        node = graph['nodes'][-1]
        self.assertEqual(node['id'], 101)
        self.assertEqual(node['widgets_values'], [True])
        self.assertEqual(graph['last_link_id'], 209)
        self.assertEqual(graph['extra'], snapshot['extra'])
        self.assertEqual(len(graph['links']), 9)
        for key, kind, output in SOURCES:
            port = next(p for p in node['inputs'] if p['name'] == key)
            link = next(l for l in graph['links'] if l[0] == port['link'])
            source = next(n for n in graph['nodes'] if n['id'] == link[1])
            self.assertEqual(source['type'], kind)
            self.assertEqual(source['outputs'][link[2]]['name'], output)
            self.assertIn(link[0], source['outputs'][link[2]]['links'])
            self.assertEqual(link[3:], [node['id'], node['inputs'].index(port), 'STRING'])
        self.assertEqual([n['widgets_values'] for n in graph['nodes'][:-1]], [['unchanged']] * len(original['nodes']))
        with self.assertRaisesRegex(ValueError, 'already contains'):
            add_debug_export(graph)

    def test_missing_or_duplicate_source_refused(self):
        graph = sample_graph()
        graph['nodes'].pop()
        with self.assertRaisesRegex(ValueError, 'RPGPromptBuilderV4'):
            add_debug_export(graph)
        graph = sample_graph()
        graph['nodes'].append(copy.deepcopy(graph['nodes'][0]))
        with self.assertRaisesRegex(ValueError, 'RPGIdentityAnalyzer'):
            add_debug_export(graph)


if __name__ == '__main__':
    unittest.main()
