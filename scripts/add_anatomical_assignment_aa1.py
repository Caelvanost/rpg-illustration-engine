"""Safely add the optional AA1 diagnosis to an existing ComfyUI workflow.

No detector or detailer is switched on by the migration. To run AA1, set the
Hand Detector's new body_for_assignment widget to True and enable AA1. No private
workflow is uploaded; invoke this script locally on a copy or trusted original.
"""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import tempfile


def migrate(source):
    graph = deepcopy(source)
    nodes = {n['id']: n for n in graph['nodes']}
    links = {e[0]: e for e in graph['links']}
    if len(nodes) != len(graph['nodes']) or len(links) != len(graph['links']):
        raise ValueError('Duplicate node/link IDs.')

    def only(kind):
        found = [n for n in nodes.values() if n['type'] == kind]
        if len(found) != 1:
            raise ValueError('Expected exactly one ' + kind)
        return found[0]

    def idx(node, direction, name):
        return next(i for i, p in enumerate(node[direction]) if p['name'] == name)

    def upstream(node, port):
        e = links.get(node['inputs'][idx(node, 'inputs', port)].get('link'))
        return (e[1], e[2]) if e else None

    def validate():
        indegree = {i: 0 for i in nodes}
        successors = {i: [] for i in nodes}
        for lid, a, ai, b, bi, typ in links.values():
            if a not in nodes or b not in nodes:
                raise ValueError('Unknown link endpoint.')
            p, q = nodes[a]['outputs'][ai], nodes[b]['inputs'][bi]
            if (lid not in (p.get('links') or []) or q.get('link') != lid
                    or p['type'] not in (typ, '*') or q['type'] not in (typ, '*')):
                raise ValueError('Inconsistent link ' + str(lid))
            indegree[b] += 1
            successors[a].append(b)
        for node in nodes.values():
            for i, p in enumerate(node.get('inputs', [])):
                lid = p.get('link')
                if lid is not None and (lid not in links or links[lid][3:5] != [node['id'], i]):
                    raise ValueError('Dangling input.')
            for i, p in enumerate(node.get('outputs', [])):
                for lid in p.get('links') or []:
                    if lid not in links or links[lid][1:3] != [node['id'], i]:
                        raise ValueError('Dangling output.')
        queue = [i for i in nodes if indegree[i] == 0]
        visited = 0
        while queue:
            i = queue.pop()
            visited += 1
            for b in successors[i]:
                indegree[b] -= 1
                if indegree[b] == 0:
                    queue.append(b)
        if visited != len(nodes):
            raise ValueError('Cycle.')

    validate()
    hand = only('RPGRegionalHandDetector')
    hand_mask = only('RPGRegionalHandMaskBuilder')
    face_source = upstream(hand_mask, 'faces')
    if not face_source or nodes[face_source[0]]['type'] != 'RPGRegionalFaceDetector':
        raise ValueError('Hand Mask Builder must have a face-detector regions input.')
    hand_image = upstream(hand, 'image')
    if not hand_image:
        raise ValueError('Connect Hand Detector image before migration.')
    if upstream(hand_mask, 'regions') != (hand['id'], idx(hand, 'outputs', 'regions')):
        raise ValueError('Hand mask input does not match Hand Detector.')

    already = [n for n in nodes.values() if n['type'] == 'RPGAnatomicalAssignment']
    if already:
        if len(already) != 1:
            raise ValueError('Multiple AA1 nodes.')
        aa = already[0]
        for name, expected in {
            'image': hand_image,
            'hand_regions': (hand['id'], idx(hand, 'outputs', 'regions')),
            'face_regions': face_source,
        }.items():
            if upstream(aa, name) != expected:
                raise ValueError('Existing AA1 has unexpected wiring.')
        if not any(p['name'] == 'body_for_assignment' for p in hand['inputs']):
            raise ValueError('Partial AA1 migration (missing Hand Detector toggle).')
        return graph

    if any(p['name'] == 'body_for_assignment' for p in hand['inputs']):
        raise ValueError('Partial AA1 migration: hand toggle exists but AA1 is missing.')
    hand['inputs'].append({
        'name': 'body_for_assignment', 'localized_name': 'body_for_assignment',
        'type': 'BOOLEAN', 'link': None, 'widget': {'name': 'body_for_assignment'},
    })
    hand.setdefault('widgets_values', []).append(False)
    hand.setdefault('widgets_values_named', {})['body_for_assignment'] = False

    aa_id = max([graph.get('last_node_id', 0), *nodes]) + 1
    aa = {
        'id': aa_id, 'type': 'RPGAnatomicalAssignment',
        'pos': [hand['pos'][0] + 460, hand['pos'][1] + 200],
        'size': [340, 370], 'flags': {}, 'order': 0, 'mode': 0,
        'inputs': [
            {'name': name, 'localized_name': name, 'type': typ, 'link': None,
             'widget': {'name': name}}
            for name, typ in [('enabled', 'BOOLEAN'),
                              ('min_body_overlap', 'FLOAT'), ('min_margin', 'FLOAT')]
        ] + [
            {'name': name, 'localized_name': name, 'type': typ,
             'link': None, 'shape': 7}
            for name, typ in [('image', 'IMAGE'),
                              ('face_regions', 'RPG_FACE_REGIONS'),
                              ('hand_regions', 'RPG_HAND_REGIONS'),
                              *((f'mask_{s}', 'MASK') for s in 'abcdef')]
        ],
        'outputs': [
            {'name': 'assignment', 'localized_name': 'assignment',
             'type': 'RPG_ANATOMICAL_ASSIGNMENT', 'links': None, 'slot_index': 0},
            {'name': 'report', 'localized_name': 'report',
             'type': 'STRING', 'links': None, 'slot_index': 1},
        ],
        'properties': {'Node name for S&R': 'RPGAnatomicalAssignment'},
        'widgets_values': [False, .75, .30],
    }
    nodes[aa_id] = aa
    next_link = max([graph.get('last_link_id', 0), *links]) + 1

    def connect(source, target, dest_name):
        nonlocal next_link
        a, output = source
        dest_index = idx(target, 'inputs', dest_name)
        src, dst = nodes[a]['outputs'][output], target['inputs'][dest_index]
        if dst.get('link') is not None or src['type'] != dst['type']:
            raise ValueError('AA1 port mismatch at ' + dest_name)
        lid = next_link
        next_link += 1
        src['links'] = (src.get('links') or []) + [lid]
        dst['link'] = lid
        links[lid] = [lid, a, output, target['id'], dest_index, src['type']]

    connect(hand_image, aa, 'image')
    connect(face_source, aa, 'face_regions')
    connect((hand['id'], idx(hand, 'outputs', 'regions')), aa, 'hand_regions')
    for s in 'abcdef':
        source = upstream(hand, 'mask_' + s)
        if source:
            connect(source, aa, 'mask_' + s)

    debugs = [n for n in nodes.values() if n['type'] == 'RPGDebugMarkdown']
    if len(debugs) > 1:
        raise ValueError('Multiple debug exporters.')
    if debugs:
        debug = debugs[0]
        port = 'anatomical_assignment_report'
        if not any(p['name'] == port for p in debug['inputs']):
            debug['inputs'].append({'name': port, 'localized_name': port,
                                    'type': 'STRING', 'link': None, 'shape': 7})
        if upstream(debug, port) is None:
            connect((aa_id, idx(aa, 'outputs', 'report')), debug, port)
        else:
            raise ValueError('AA1 report port is already in use.')

    validate()
    graph.update(nodes=list(nodes.values()), links=list(links.values()),
                 last_node_id=aa_id, last_link_id=next_link - 1,
                 revision=graph.get('revision', 0) + 1)
    return graph


def update_in_place(workflow):
    workflow = Path(workflow)
    if workflow.is_symlink() or not workflow.is_file():
        raise ValueError('Expected existing regular workflow.')
    original = workflow.read_bytes()
    source = json.loads(original.decode('utf-8-sig'))
    result = migrate(source)
    if result == source:
        return False
    data = json.dumps(result, indent=2, ensure_ascii=False) + '\n'
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
                mode='w', encoding='utf-8', newline='\n',
                dir=workflow.parent, prefix='.' + workflow.name + '.',
                suffix='.tmp', delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if workflow.read_bytes() != original:
            raise ValueError('Workflow changed during migration.')
        os.replace(temporary, workflow)
        temporary = None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workflow', nargs='+', type=Path)
    args = parser.parse_args()
    for path in args.workflow:
        changed = update_in_place(path)
        print(('Updated in place: ' if changed else 'AA1 already present: ') + str(path))
