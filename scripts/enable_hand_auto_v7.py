"""Add automatic hand detector widgets in place, preserving the existing branch."""
import argparse
import copy
import json
import os
import tempfile
from pathlib import Path

SPEC=[('mode','COMBO','manual'),('bbox_detector','COMBO','yolo_nas_m_fp16.onnx'),
      ('pose_estimator','COMBO','dw-ll_ucoco_384.onnx'),('min_points','INT',8),
      ('box_padding','FLOAT',.10)]
def migrate(source):
    graph=copy.deepcopy(source)
    nodes={n['id']:n for n in graph['nodes']}
    links={l[0]:l for l in graph['links']}
    if len(nodes)!=len(graph['nodes']) or len(links)!=len(graph['links']):
        raise ValueError('Duplicate IDs.')
    found=[n for n in nodes.values() if n['type']=='RPGRegionalHandDetector']
    if len(found)!=1:raise ValueError('Expected exactly one Hand Detector; run add_hand_preview_v7.py first.')
    n=found[0]
    names=[p['name'] for p in n['inputs']]
    existing=[name for name,_,_ in SPEC if name in names]
    if len(existing)==len(SPEC):return graph
    if existing:raise ValueError('Partially migrated Hand Detector; refusing to guess widget order.')
    widgets=[p['name'] for p in n['inputs'] if p.get('widget')]
    if widgets!=['enabled','boxes_json','min_overlap','min_margin','solo_use_mask'] or len(n['widgets_values'])!=5:
        raise ValueError('Unexpected Hand Detector widget layout.')
    for lid,a,si,b,ti,typ in links.values():
        p,q=nodes[a]['outputs'][si],nodes[b]['inputs'][ti]
        if lid not in (p.get('links') or []) or q.get('link')!=lid or p['type']!=typ or q['type']!=typ:
            raise ValueError(f'Invalid link {lid}.')
    for i,node in nodes.items():
        for j,p in enumerate(node.get('inputs',[])):
            l=p.get('link')
            if l is not None and (l not in links or links[l][3:5]!=[i,j]):raise ValueError('Dangling input.')
        for j,p in enumerate(node.get('outputs',[])):
            for l in p.get('links') or []:
                if l not in links or links[l][1:3]!=[i,j]:raise ValueError('Dangling output.')
    named=n.setdefault('widgets_values_named',{})
    for name,typ,value in SPEC:
        n['inputs'].append(dict(name=name,localized_name=name,type=typ,link=None,dir=3,shape=7,widget={'name':name}))
        n['widgets_values'].append(value)
        named[name]=value
    n['title']='Regional Hand Detector — manual / automatic'
    n['size'][1]=max(n['size'][1],650)
    graph['revision']=graph.get('revision',0)+1
    return graph

def update_in_place(workflow):
    workflow=Path(workflow)
    if workflow.is_symlink() or not workflow.is_file():
        raise ValueError('Expected an existing regular workflow file.')
    original=workflow.read_bytes()
    source=json.loads(original.decode('utf-8-sig'))
    graph=migrate(source)
    if graph==source:return False
    payload=json.dumps(graph,indent=2,ensure_ascii=False)+'\n'
    temporary=None
    try:
        # Same directory and filesystem: replace only after a complete write.
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='\n',
                dir=workflow.parent,prefix='.'+workflow.name+'.',suffix='.tmp',delete=False) as f:
            temporary=Path(f.name)
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        if workflow.read_bytes()!=original:
            raise ValueError('Workflow changed during migration; close ComfyUI and retry.')
        os.replace(temporary,workflow)
        temporary=None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return True

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('workflow',type=Path)
    args=p.parse_args()
    try:
        changed=update_in_place(args.workflow)
    except (OSError,ValueError,TypeError,KeyError,IndexError,StopIteration) as exc:
        p.exit(1,f'Migration refused: {exc}\n')
    print(f'Updated in place: {args.workflow}' if changed else 'Hand automatic widgets already present; no changes.')
