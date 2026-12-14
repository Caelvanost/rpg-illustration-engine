"""Append hand retouch branch to personal workflow in place."""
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
    found=[n for n in nodes.values() if n['type']=='RPGRegionalHandDetailer']
    if len(found)==1:return graph
    if found:raise ValueError('Duplicate Hand Detailers.')
    def only(kind):
        found=[n for n in nodes.values() if n['type']==kind]
        if len(found)!=1:raise ValueError('Expected exactly one '+kind)
        return found[0]
    hand=only('RPGRegionalHandMaskBuilder')
    face=only('RPGRegionalFaceDetailer')
    def upstream(n,name):
        p=next(p for p in n['inputs'] if p['name']==name)
        l=links.get(p.get('link'))
        return (nodes[l[1]],l[2]) if l else None
    def output(n,name):
        return n,next(i for i,p in enumerate(n['outputs']) if p['name']==name)
    image=upstream(hand,'image')
    if image is None or image!=upstream(face,'image'):
        raise ValueError('Mask Builder and Face Detailer must share original image source.')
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
    spec=[('enabled','BOOLEAN',False),('approved_hands','STRING','[]'),
          ('detail_seed','INT',123456789),('steps','INT',16),('cfg','FLOAT',5.),
          ('denoise','FLOAT',.45),('target_size','INT',512),('padding','FLOAT',.35)]
    detail=add('RPGRegionalHandDetailer','Hand Detailer — review and approve IDs',[x+40,y+80],[440,620],
        [port('image','IMAGE')]+[port(n,t,widget=True) for n,t,v in spec]
        +[port('plan','RPG_HAND_PLAN',optional=True),port('model','MODEL',optional=True),
          port('vae','VAE',optional=True)]
        +[port(k+'_'+s,'CONDITIONING',optional=True) for s in 'abcdef' for k in ('positive','negative')],
        [out('image','IMAGE'),out('report','STRING')],[v for n,t,v in spec])
    detail['widgets_values_named']={n:v for n,t,v in spec}
    preview=add('PreviewImage','Hand refined image — unmute',[x+520,y+80],[400,450],
        [port('images','IMAGE')],[],[],2)
    report=add('ShowText|pysssss','Hand retouch report — unmute',[x+520,y+570],[400,340],
        [port('text','STRING')],[out('STRING','STRING')],[],2)
    save=add('SaveImage','Save hand refined image — optional',[x+960,y+80],[400,450],
        [port('images','IMAGE'),port('filename_prefix','STRING',widget=True)],[],['RPG_Hand_Refined'],2)
    connect(*image,detail,'image')
    connect(*output(hand,'plan'),detail,'plan')
    for name in ['model','vae']+[k+'_'+s for s in 'abcdef' for k in ('positive','negative')]:
        src=upstream(face,name)
        if src:connect(*src,detail,name)
        elif name in ('model','vae'):raise ValueError('Missing '+name+' source.')
    connect(detail,0,preview,'images');connect(detail,1,report,'text');connect(detail,0,save,'images')
    graph['groups']=graph.get('groups',[])+[dict(id=max([0,*[g.get('id',0) for g in graph.get('groups',[])]])+1,
        title='Regional detailers — hand retouch (experimental)',bounding=[x,y,1410,960],color='#496d56',flags={})]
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
    print(f'Updated in place: {args.workflow}' if changed else 'Hand Detailer already present; no changes.')
