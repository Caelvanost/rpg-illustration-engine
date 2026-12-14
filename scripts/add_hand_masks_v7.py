"""Append hand mask review branch to personal workflow in place."""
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
    found=[n for n in nodes.values() if n['type']=='RPGRegionalHandMaskBuilder']
    if len(found)==1:return graph
    if found:raise ValueError('Duplicate Hand Mask Builders.')
    def only(kind):
        found=[n for n in nodes.values() if n['type']==kind]
        if len(found)!=1:raise ValueError('Expected exactly one '+kind)
        return found[0]
    hand=only('RPGRegionalHandDetector')
    face=only('RPGRegionalFaceDetector')
    def upstream(n,name):
        p=next(p for p in n['inputs'] if p['name']==name)
        l=links.get(p.get('link'))
        return (nodes[l[1]],l[2]) if l else None
    def output(n,name):
        return n,next(i for i,p in enumerate(n['outputs']) if p['name']==name)
    image=upstream(hand,'image')
    if image is None or image!=upstream(face,'image'):
        raise ValueError('Detectors must share original image source.')
    next_node=max([graph.get('last_node_id',0),*nodes])+1
    next_link=max([graph.get('last_link_id',0),*links])+1
    order=max([0,*[n.get('order',0) for n in nodes.values()]])+1
    x=max([0,*[n['pos'][0]+n['size'][0] for n in nodes.values()],
        *[g['bounding'][0]+g['bounding'][2] for g in graph.get('groups',[])]])+120
    y=-810
    def port(name,typ,widget=False,optional=False):
        p=dict(name=name,localized_name=name,type=typ,link=None,dir=3)
        if widget:p['widget']={'name':name}
        if optional:p['shape']=7
        return p
    def out(name,typ):
        return dict(name=name,localized_name=name,type=typ,links=None,dir=4)
    def add(kind,title,pos,size,inputs,outputs,values,mode=0):
        nonlocal next_node,order
        n=dict(id=next_node,type=kind,title=title,pos=pos,size=size,flags={},order=order,mode=mode,
               properties={'Node name for S&R':kind},inputs=inputs,outputs=outputs,widgets_values=values)
        nodes[next_node]=n;next_node+=1;order+=1
        return n
    def connect(a,si,b,name):
        nonlocal next_link
        ti=next(i for i,p in enumerate(b['inputs']) if p['name']==name)
        p,q=a['outputs'][si],b['inputs'][ti]
        if q['link'] is not None or p['type']!=q['type']:raise ValueError('Invalid new connection.')
        p['links']=(p.get('links') or [])+[next_link];q['link']=next_link
        links[next_link]=[next_link,a['id'],si,b['id'],ti,p['type']];next_link+=1
    spec=[('enabled','BOOLEAN',False),('edge_guard','INT',5),('neighbor_guard','INT',10),
          ('feather','INT',16),('min_coverage','FLOAT',.25),('joint_radius','FLOAT',.08),
          ('filter_components','BOOLEAN',True)]
    builder=add('RPGRegionalHandMaskBuilder','Hand Mask Builder — review only',[x+40,y+80],[400,550],
        [port(n,t,widget=True) for n,t,v in spec]+[port('regions','RPG_HAND_REGIONS',optional=True),
        port('faces','RPG_FACE_REGIONS',optional=True),port('image','IMAGE',optional=True)]
        +[port('mask_'+s,'MASK',optional=True) for s in 'abcdef'],
        [out('retouch_preview','IMAGE'),out('plan','RPG_HAND_PLAN'),out('report','STRING')],
        [v for n,t,v in spec])
    builder['widgets_values_named']={n:v for n,t,v in spec}
    preview=add('PreviewImage','Hand masks — unmute to inspect',[x+480,y+80],[400,450],[port('images','IMAGE')],[],[],2)
    report=add('ShowText|pysssss','Hand mask report — unmute to inspect',[x+480,y+570],[400,340],
        [port('text','STRING')],[out('STRING','STRING')],[],2)
    connect(*output(hand,'regions'),builder,'regions')
    connect(*output(face,'regions'),builder,'faces')
    connect(*image,builder,'image')
    for s in 'abcdef':
        src=upstream(hand,'mask_'+s)
        if src:connect(*src,builder,'mask_'+s)
    connect(builder,0,preview,'images');connect(builder,2,report,'text')
    graph['groups']=graph.get('groups',[])+[dict(id=max([0,*[g.get('id',0) for g in graph.get('groups',[])]])+1,
        title='Regional detailers — hand masks (experimental)',bounding=[x,y,930,960],color='#496d56',flags={})]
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
            if not degree[b]:queue.append(b)
    if count!=len(nodes):raise ValueError('Cycle.')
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
    print(f'Updated in place: {args.workflow}' if changed else 'Hand Mask Builder already present; no changes.')
