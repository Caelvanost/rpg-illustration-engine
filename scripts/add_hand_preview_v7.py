"""Append a disabled manual hand preview branch without changing existing settings."""
import argparse
import copy
import json
import os
import tempfile
from pathlib import Path

def migrate(source):
    graph = copy.deepcopy(source)
    nodes = {n['id']:n for n in graph['nodes']}
    links = {l[0]:l for l in graph['links']}
    if len(nodes)!=len(graph['nodes']) or len(links)!=len(graph['links']):
        raise ValueError('Duplicate IDs.')
    if any(n['type']=='RPGRegionalHandDetector' for n in nodes.values()):
        raise ValueError('Hand Detector already exists.')
    def only(kind):
        found=[n for n in nodes.values() if n['type']==kind]
        if len(found)!=1: raise ValueError(f'Expected exactly one {kind}.')
        return found[0]
    only('RPGRegionalConditioning')
    # Reuse the exact original render and regional sources already connected to
    # the face detector, even when additional VAE decoders exist.
    face=only('RPGRegionalFaceDetector')
    def face_source(name):
        port=next(p for p in face['inputs'] if p['name']==name)
        link=links.get(port.get('link'))
        return (nodes[link[1]],link[2]) if link else None
    image=face_source('image')
    if image is None: raise ValueError('Missing original image connection on Face Detector.')
    scene=face_source('scene')
    if scene is None: raise ValueError('Missing scene connection.')
    next_node=max([graph.get('last_node_id',0),*nodes])+1
    next_link=max([graph.get('last_link_id',0),*links])+1
    x=max([0,*[n['pos'][0]+n['size'][0] for n in nodes.values()],
           *[g['bounding'][0]+g['bounding'][2] for g in graph.get('groups',[])]])+120
    y=-810
    def port(name,typ,widget=False,optional=False):
        p={'name':name,'localized_name':name,'type':typ,'link':None,'dir':3}
        if widget:p['widget']={'name':name}
        if optional:p['shape']=7
        return p
    def out(name,typ):
        return {'name':name,'localized_name':name,'type':typ,'links':None,'dir':4}
    def add(kind,title,pos,size,inputs,outputs,values,mode=0):
        nonlocal next_node
        n=dict(id=next_node,type=kind,title=title,pos=pos,size=size,flags={},order=0,mode=mode,
               properties={'Node name for S&R':kind},inputs=inputs,outputs=outputs,widgets_values=values)
        nodes[next_node]=n;next_node+=1
        return n
    def connect(a,si,b,ti):
        nonlocal next_link
        p,q=a['outputs'][si],b['inputs'][ti]
        if q['link'] is not None or p['type']!=q['type']:raise ValueError('Invalid new connection.')
        p['links']=(p.get('links') or [])+[next_link];q['link']=next_link
        links[next_link]=[next_link,a['id'],si,b['id'],ti,p['type']];next_link+=1
    widgets=[('enabled','BOOLEAN'),('boxes_json','STRING'),('min_overlap','FLOAT'),
             ('min_margin','FLOAT'),('solo_use_mask','BOOLEAN')]
    slots='abcdef'
    values=[False,'[]',.5,.15,False]
    detector=add('RPGRegionalHandDetector','Regional Hand Detector — manual preview',[x+40,y+80],[400,500],
        [port(n,t,widget=True) for n,t in widgets]+[port('image','IMAGE',optional=True),port('scene','RPG_SCENE',optional=True)]
        +[port('mask_'+s,'MASK',optional=True) for s in slots],
        [out('preview','IMAGE'),out('regions','RPG_HAND_REGIONS'),out('report','STRING')],values)
    detector['widgets_values_named']=dict(zip([n for n,t in widgets],values))
    preview=add('PreviewImage','Hand regions — unmute to inspect',[x+480,y+80],[400,450],[port('images','IMAGE')],[],[],2)
    report=add('ShowText|pysssss','Hand report — unmute to inspect',[x+480,y+570],[400,340],[port('text','STRING')],[out('STRING','STRING')],[],2)
    connect(*image,detector,5);connect(*scene,detector,6)
    for i,s in enumerate(slots):
        src=face_source('mask_'+s)
        if src:connect(*src,detector,7+i)
    connect(detector,0,preview,0);connect(detector,2,report,0)
    graph['groups']=graph.get('groups',[])+[dict(id=max([0,*[g.get('id',0) for g in graph.get('groups',[])]])+1,
        title='Regional detailers — hand preview (experimental)',bounding=[x,y,930,960],color='#496d56',flags={})]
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
    queue=[i for i in nodes if degree[i]==0];order=0
    while queue:
        i=queue.pop(0);order+=1
        for b in adj[i]:
            degree[b]-=1
            if not degree[b]:queue.append(b)
    if order!=len(nodes):raise ValueError('Cycle.')
    # Preserve existing node order metadata; append new branch after existing nodes.
    old_ids={n['id'] for n in source['nodes']}
    order=max([0,*[n.get('order',0) for n in source['nodes']]])+1
    for n in nodes.values():
        if n['id'] not in old_ids:
            n['order']=order;order+=1
    graph.update(nodes=list(nodes.values()),links=list(links.values()),last_node_id=next_node-1,last_link_id=next_link-1,
                 revision=graph.get('revision',0)+1)
    return graph

def update_in_place(workflow):
    workflow=Path(workflow)
    if workflow.is_symlink() or not workflow.is_file():
        raise ValueError('Expected an existing regular workflow file.')
    original=workflow.read_bytes()
    source=json.loads(original.decode('utf-8-sig'))
    if sum(n['type']=='RPGRegionalHandDetector' for n in source['nodes'])==1:
        return False
    graph=migrate(source)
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
    print(f'Updated in place: {args.workflow}' if changed else 'Hand Detector already present; no changes.')
