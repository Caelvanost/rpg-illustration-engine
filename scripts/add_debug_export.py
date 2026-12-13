"""Add the diagnostic exporter to a saved ComfyUI UI workflow, without overwriting it."""
import argparse
import copy
import json
from pathlib import Path


SOURCES = (
    ('identity_analysis', 'RPGIdentityAnalyzer', 'identities_json'),
    ('identity_report', 'RPGIdentityAnalyzer', 'report'),
    ('sketch_analysis', 'RPGSketchAnalyzer', 'sketch_json'),
    ('sketch_report', 'RPGSketchAnalyzer', 'report'),
    ('synthesis_details', 'RPGPromptSynthesis', 'synthesis_details'),
    ('synthesis_report', 'RPGPromptSynthesis', 'report'),
    ('validated_json', 'RPGPromptValidator', 'validated_json'),
    ('validation_report', 'RPGPromptValidator', 'report'),
    ('regional_prompts', 'RPGPromptBuilderV4', 'regional_report'),
)


def add_debug_export(workflow, enabled=False):
    graph = copy.deepcopy(workflow)
    if not isinstance(graph.get('nodes'), list) or not isinstance(graph.get('links'), list):
        raise ValueError('Expected a ComfyUI UI workflow JSON, not API format.')
    nodes, links = graph['nodes'], graph['links']
    if any(n['type'] == 'RPGDebugMarkdown' for n in nodes):
        raise ValueError('Workflow already contains RPG Debug Markdown; use its existing enable_debug switch.')
    if any(not isinstance(link, list) or len(link) != 6 for link in links):
        raise ValueError('Unsupported workflow link format; use the v0.4 UI JSON format.')
    resolved = []
    for field, kind, output in SOURCES:
        matches = [n for n in nodes if n['type'] == kind]
        if len(matches) != 1:
            raise ValueError(f'Expected exactly one {kind}, found {len(matches)}.')
        source = matches[0]
        ports = [(i, p) for i, p in enumerate(source.get('outputs', []))
                 if p['name'] == output and p['type'] == 'STRING']
        if len(ports) != 1:
            raise ValueError(f'Missing or ambiguous output: {kind}.{output}')
        resolved.append((field, source, *ports[0]))
    nid = max([graph.get('last_node_id', 0), *[n['id'] for n in nodes]]) + 1
    lid = max([graph.get('last_link_id', 0), *[l[0] for l in links]])
    bottom = max(n['pos'][1] + n['size'][1] for n in nodes)
    x = next(n['pos'][0] for n in nodes if n['type'] == 'RPGPromptBuilderV4')
    inputs = [{'name': 'enable_debug', 'type': 'BOOLEAN', 'link': None,
               'widget': {'name': 'enable_debug'}, 'localized_name': 'enable_debug', 'dir': 3}]
    for index, (field, source, port_index, port) in enumerate(resolved, 1):
        lid += 1
        links.append([lid, source['id'], port_index, nid, index, 'STRING'])
        port['links'] = [*(port.get('links') or []), lid]
        inputs.append({'name': field, 'type': 'STRING', 'link': lid,
                       'localized_name': field, 'dir': 3, 'shape': 7})
    nodes.append({'id': nid, 'type': 'RPGDebugMarkdown', 'title': 'RPG Debug Markdown — local report',
                  'pos': [x, bottom + 120], 'size': [420, 320], 'flags': {},
                  'order': max(n.get('order', 0) for n in nodes) + 1, 'mode': 0,
                  'properties': {'Node name for S&R': 'RPGDebugMarkdown'},
                  'inputs': inputs, 'outputs': [{'name': 'report_path', 'localized_name': 'report_path',
                                                'type': 'STRING', 'dir': 4, 'links': None}],
                  'widgets_values': [enabled], 'widgets_values_named': {'enable_debug': enabled}})
    graph['last_node_id'], graph['last_link_id'] = nid, lid
    return graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workflow', type=Path, help='Personal workflow JSON saved in ComfyUI')
    parser.add_argument('--enable', action='store_true', help='Enable local report export in the new copy')
    args = parser.parse_args()
    source = args.workflow
    target = source.with_name(source.stem + ' - Debug.json')
    try:
        with source.open(encoding='utf-8-sig') as handle:
            graph = add_debug_export(json.load(handle), args.enable)
        with target.open('x', encoding='utf-8', newline='\n') as handle:
            json.dump(graph, handle, ensure_ascii=False, indent=2)
            handle.write('\n')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.exit(1, f'Error: {exc}\n')
    print(f'Created {target} (original unchanged)')


if __name__ == '__main__':
    main()
