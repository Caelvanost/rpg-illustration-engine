"""Chain existing face and hand branches in place, retaining independent bypasses."""
import argparse
import copy
import json
import os
import tempfile
from pathlib import Path

def migrate(source):
    graph=copy.deepcopy(source)
    nodes={n['id']:n for n in graph['nodes']}
    links={l[0]:l for l in graph['links']}
    if len(nodes)!=len(graph['nodes']) or len(links)!=len(graph['links']):
        raise ValueError('Duplicate IDs.')
    def only(kind):
        found=[n for n in nodes.values() if n['type']==kind]
        if len(found)!=1:raise ValueError('Expected exactly one '+kind)
        return found[0]
    detectors=[n for n in nodes.values() if n['type']=='RPGRegionalFaceDetector']
    protection_nodes=[n for n in detectors if n.get('title')=='Face protection — after face retouch']
    originals=[n for n in detectors if n not in protection_nodes]
    if len(originals)!=1 or len(protection_nodes)>1:raise ValueError('Unexpected face detector count.')
    face=originals[0]
    face_mask=only('RPGRegionalFaceMaskBuilder')
    face_detail=only('RPGRegionalFaceDetailer')
    hand=only('RPGRegionalHandDetector')
    hand_mask=only('RPGRegionalHandMaskBuilder')
    hand_detail=only('RPGRegionalHandDetailer')
    def inp(n,name):
        return next(i for i,p in enumerate(n['inputs']) if p['name']==name)
    def out(n,name):
        return next(i for i,p in enumerate(n['outputs']) if p['name']==name)
    def upstream(n,name):
        l=links.get(n['inputs'][inp(n,name)].get('link'))
        return (l[1],l[2]) if l else None
    def validate():
        degree={i:0 for i in nodes};adj={i:[] for i in nodes}
        for lid,a,si,b,ti,typ in links.values():
            p,q=nodes[a]['outputs'][si],nodes[b]['inputs'][ti]
            if lid not in (p.get('links') or []) or q.get('link')!=lid or p['type']!=typ or q['type']!=typ:
                raise ValueError(f'Invalid link {lid}.')
            degree[b]+=1;adj[a].append(b)
        for i,n in nodes.items():
            for j,p in enumerate(n.get('inputs',[])):
                l=p.get('link')
                if l is not None and (l not in links or links[l][3:5]!=[i,j]):raise ValueError('Dangling input.')
            for j,p in enumerate(n.get('outputs',[])):
                for l in p.get('links') or []:
                    if l not in links or links[l][1:3]!=[i,j]:raise ValueError('Dangling output.')
        queue=[i for i in nodes if degree[i]==0];count=0
        while queue:
            i=queue.pop();count+=1
            for b in adj[i]:
                degree[b]-=1
                if degree[b]==0:queue.append(b)
        if count!=len(nodes):raise ValueError('Cycle.')
    validate()
    face_src=(face_detail['id'],out(face_detail,'image'))
    if protection_nodes:
        p=protection_nodes[0]
        if all(upstream(n,'image')==face_src for n in (p,hand,hand_mask,hand_detail)) and upstream(hand_mask,'faces')==(p['id'],out(p,'regions')):
            return graph
        raise ValueError('Partial integration; refusing to guess wiring.')
    # The second invocation is recognized before enforcing the initial layout.
    base=upstream(face_detail,'image')
    if base is None or any(upstream(n,'image')!=base for n in (face,face_mask,hand,hand_mask,hand_detail)):
        raise ValueError('Expected independent detail branches sharing the original image.')
    if upstream(hand_mask,'faces')!=(face['id'],out(face,'regions')):
        raise ValueError('Unexpected hand face protection source.')
    if upstream(hand_mask,'regions')!=(hand['id'],out(hand,'regions')) or upstream(hand_detail,'plan')!=(hand_mask['id'],out(hand_mask,'plan')):
        raise ValueError('Unexpected hand plan chain.')
    if upstream(face_mask,'regions')!=(face['id'],out(face,'regions')) or upstream(face_detail,'plan')!=(face_mask['id'],out(face_mask,'plan')):
        raise ValueError('Unexpected face plan chain.')
    next_node=max([graph.get('last_node_id',0),*nodes])+1
    next_link=max([graph.get('last_link_id',0),*links])+1
    def connect(src,dst,name):
        nonlocal next_link
        a,si=src;ti=inp(dst,name)
        p,q=nodes[a]['outputs'][si],dst['inputs'][ti]
        if q.get('link') is not None or p['type']!=q['type']:raise ValueError('Invalid new connection.')
        p['links']=(p.get('links') or [])+[next_link];q['link']=next_link
        links[next_link]=[next_link,a,si,dst['id'],ti,p['type']];next_link+=1
    def replace(src,dst,name):
        ti=inp(dst,name);q=dst['inputs'][ti];lid=q.get('link')
        if lid is not None:
            _,a,si,_,_,_=links.pop(lid)
            nodes[a]['outputs'][si]['links'].remove(lid)
            q['link']=None
        connect(src,dst,name)
    # Copy only the detector, not a second face sampling branch.
    protection=copy.deepcopy(face)
    protection.update(id=next_node,title='Face protection — after face retouch',mode=0,
        pos=[hand['pos'][0],hand['pos'][1]-max(500,face['size'][1]+80)],
        properties={'Node name for S&R':'RPGRegionalFaceDetector'})
    next_node+=1;nodes[protection['id']]=protection
    for p in protection['inputs']:p['link']=None
    for p in protection['outputs']:p['links']=None
    widgets=[p['name'] for p in protection['inputs'] if p.get('widget')]
    if len(widgets)!=len(protection['widgets_values']) or 'enabled' not in widgets:
        raise ValueError('Unexpected face detector widget layout.')
    protection['widgets_values'][widgets.index('enabled')]=True
    protection.setdefault('widgets_values_named',{})['enabled']=True
    for p in face['inputs']:
        if p['name'] in ('image','enabled'):continue
        src=upstream(face,p['name'])
        if src:connect(src,protection,p['name'])
    connect(face_src,protection,'image')
    for n in (hand,hand_mask,hand_detail):replace(face_src,n,'image')
    replace((protection['id'],out(protection,'regions')),hand_mask,'faces')
    # Existing approvals cannot safely be carried into a new image source.
    widgets=[p['name'] for p in hand_detail['inputs'] if p.get('widget')]
    if len(widgets)!=len(hand_detail['widgets_values']):raise ValueError('Unexpected hand widget layout.')
    for name,value in [('approved_hands','[]'),('enabled',False)]:
        if hand_detail['inputs'][inp(hand_detail,name)].get('link') is not None:
            raise ValueError('Disconnect externally driven hand approvals/enabled before migration.')
        hand_detail['widgets_values'][widgets.index(name)]=value
        hand_detail.setdefault('widgets_values_named',{})[name]=value
    for n in nodes.values():
        if n['type'] in ('PreviewImage','SaveImage') and any(
                p['name']=='images' and upstream(n,'images')==(hand_detail['id'],out(hand_detail,'image'))
                for p in n.get('inputs',[])):
            n['title']='Final refined image — '+('save' if n['type']=='SaveImage' else 'preview')
    validate()
    graph.update(nodes=list(nodes.values()),links=list(links.values()),last_node_id=next_node-1,
                 last_link_id=next_link-1,revision=graph.get('revision',0)+1)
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
    print(f'Updated in place: {args.workflow}' if changed else 'Face + Hand integration already present; no changes.')
