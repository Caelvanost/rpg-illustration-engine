"""Add the optional component-filter widget to an existing alpha 2 UI workflow in place."""
import argparse
import json
import os
import tempfile
from pathlib import Path


def migrate(graph):
    found = [n for n in graph['nodes'] if n['type'] == 'RPGRegionalFaceMaskBuilder']
    if len(found) != 1:
        raise ValueError('Expected exactly one RPGRegionalFaceMaskBuilder.')
    node = found[0]
    if any(p['name'] == 'filter_components' for p in node['inputs']):
        return False
    values = node['widgets_values']
    if not isinstance(values, list) or len(values) != 5:
        raise ValueError('Unexpected widget layout; refresh the node in ComfyUI instead.')
    named = node.get('widgets_values_named')
    if named is not None and not isinstance(named, dict):
        raise ValueError('Unexpected named widget layout.')
    node['inputs'].append(dict(name='filter_components', localized_name='filter_components',
        type='BOOLEAN', link=None, dir=3, widget={'name':'filter_components'}, shape=7))
    values.append(True)
    if named is not None:
        named['filter_components'] = True
    graph['revision'] = graph.get('revision', 0) + 1
    return True


def update(path):
    graph = json.loads(path.read_text(encoding='utf-8-sig'))
    if not migrate(graph):
        return False
    temporary = None
    try:
        # Atomic replacement on the same filesystem; no retained backup.
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                         prefix='.rpg-', suffix='.tmp', delete=False) as f:
            temporary = Path(f.name)
            json.dump(graph, f, indent=2, ensure_ascii=False)
            f.write('\n')
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workflow', type=Path)
    args = parser.parse_args()
    try:
        changed = update(args.workflow)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f'Migration refused: {exc}\n')
    print('Updated in place.' if changed else 'Filter widget already present; unchanged.')
