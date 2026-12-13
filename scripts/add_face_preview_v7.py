"""Append a disabled regional face detection preview branch to a v2.5 UI workflow."""
import argparse
import copy
import json
from pathlib import Path

def migrate(source):
    graph = copy.deepcopy(source)
    nodes = {n['id']:n for n in graph['nodes']}
    links = {l[0]:l for l in graph['links']}
    if len(nodes)!=len(graph['nodes']) or len(links)!=len(graph['links']):
        raise ValueError('Duplicate IDs.')
    if any(n['type']=='RPGRegionalFaceDetector' for n in nodes.values()):
        raise ValueError('Face Detector already exists.')
    def only(kind):
        found=[n for n in nodes.values() if n['type']==kind]
        if len(found)!=1: raise ValueError(f'Expected exactly one {kind}.')
        return found[0]
    regional=only('RPGRegionalConditioning')
    decoder=only('VAEDecode')
    def upstream(name):
        port=next(p for p in regional['inputs'] if p['name']==name)
        l=links.get(port.get('link'))
        if l is None: return None
        return nodes[l[1]],l[2]
    scene=upstream('scene')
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
    widgets=[('enabled','BOOLEAN'),('model_name','STRING'),('confidence','FLOAT'),('min_overlap','FLOAT'),
             ('min_margin','FLOAT'),('max_side','INT'),('solo_use_mask','BOOLEAN')]
    slots='abcdef'
    values=[False,'face_detection_yunet_2023mar.onnx',.65,.5,.15,1024,False]
    detector=add('RPGRegionalFaceDetector','Regional Face Detector — preview only',[x+40,y+80],[400,500],
        [port(n,t,widget=True) for n,t in widgets]+[port('image','IMAGE',optional=True),port('scene','RPG_SCENE',optional=True)]
        +[port('mask_'+s,'MASK',optional=True) for s in slots],
        [out('preview','IMAGE'),out('regions','RPG_FACE_REGIONS'),out('report','STRING')],values)
    detector['widgets_values_named']=dict(zip([n for n,t in widgets],values))
    preview=add('PreviewImage','Face regions — unmute to inspect',[x+480,y+80],[400,450],[port('images','IMAGE')],[],[],2)
    report=add('ShowText|pysssss','Face report — unmute to inspect',[x+480,y+570],[400,340],[port('text','STRING')],[out('STRING','STRING')],[],2)
    connect(decoder,0,detector,7);connect(*scene,detector,8)
    for i,s in enumerate(slots):
        src=upstream('mask_'+s)
        if src:connect(*src,detector,9+i)
    connect(detector,0,preview,0);connect(detector,2,report,0)
    graph['groups']=graph.get('groups',[])+[dict(id=max([0,*[g.get('id',0) for g in graph.get('groups',[])]])+1,
        title='16  Regional detailers — face detection preview (experimental)',bounding=[x,y,930,960],color='#496d56',flags={})]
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
        i=queue.pop(0);nodes[i]['order']=order;order+=1
        for b in adj[i]:
            degree[b]-=1
            if not degree[b]:queue.append(b)
    if order!=len(nodes):raise ValueError('Cycle.')
    graph.update(nodes=list(nodes.values()),links=list(links.values()),last_node_id=next_node-1,last_link_id=next_link-1,
                 revision=graph.get('revision',0)+1)
    return graph

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('workflow',type=Path);args=p.parse_args()
    target=args.workflow.with_name(args.workflow.stem+' - face-preview.json')
    try:
        graph=migrate(json.loads(args.workflow.read_text(encoding='utf-8-sig')))
        with target.open('x',encoding='utf-8') as f:json.dump(graph,f,indent=2,ensure_ascii=False);f.write('\n')
    except (OSError,ValueError,TypeError,KeyError,IndexError,StopIteration) as exc:
        p.exit(1,f'Migration refused: {exc}\n')
    print(f'Created {target}; original unchanged.')
