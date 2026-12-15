"""Consolidate an existing face-ready Alpha 2 workflow atomically, in place.

Already integrated workflows are left unchanged. Earlier workflows without
the face branch must first use their historical migration.
"""
import argparse
import json
import os
import tempfile
from pathlib import Path
from add_hand_preview_v7 import migrate as hand_preview
from enable_hand_auto_v7 import migrate as hand_auto
from add_hand_masks_v7 import migrate as hand_masks
from add_hand_detail_v7 import migrate as hand_detail
from add_hand_anatomy_v7 import migrate as hand_anatomy
from integrate_detailers_v7 import migrate as integrate

def migrate(source):
    graph=source
    def count(kind):
        return sum(n['type']==kind for n in graph['nodes'])
    if count('RPGRegionalHandDetector')==0:
        graph=hand_preview(graph)
    graph=hand_auto(graph)
    graph=hand_masks(graph)
    graph=hand_detail(graph)
    graph=hand_anatomy(graph)
    graph=integrate(graph)
    return graph

def update_in_place(workflow):
    workflow=Path(workflow)
    if workflow.is_symlink() or not workflow.is_file():
        raise ValueError('Expected an existing regular workflow file.')
    original=workflow.read_bytes()
    source=json.loads(original.decode('utf-8-sig'))
    graph=migrate(source)
    if graph==source:return False
    temporary=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='\n',
                dir=workflow.parent,prefix='.'+workflow.name+'.',suffix='.tmp',delete=False) as f:
            temporary=Path(f.name)
            json.dump(graph,f,indent=2,ensure_ascii=False)
            f.write('\n')
            f.flush()
            os.fsync(f.fileno())
        if workflow.read_bytes()!=original:
            raise ValueError('Workflow changed during migration; close ComfyUI and retry.')
        os.replace(temporary,workflow)
        temporary=None
    finally:
        if temporary is not None:temporary.unlink(missing_ok=True)
    return True

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('workflow',type=Path)
    args=p.parse_args()
    try:
        changed=update_in_place(args.workflow)
    except (OSError,ValueError,TypeError,KeyError,IndexError,StopIteration) as exc:
        p.exit(1,f'Migration refused: {exc}\n')
    print(f'Updated in place: {args.workflow}' if changed else 'Alpha 2 integration already present; no changes.')
