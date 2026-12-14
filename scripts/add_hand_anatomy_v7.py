"""Append anatomy encoders to personal workflow in place."""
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
    if len(found)!=1:raise ValueError('Expected exactly one Hand Detailer.')
    detail=found[0]
    if any(p['name']=='use_anatomy' for p in detail['inputs']):
        if sum(n['type']=='RPGHandAnatomyConditioning' for n in nodes.values())==6:
            return graph
        raise ValueError('Partial anatomy migration.')
    if any(n['type']=='RPGHandAnatomyConditioning' for n in nodes.values()):
        raise ValueError('Unexpected existing anatomy encoders.')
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
    def connect(a,si,b,name):
        nonlocal next_link
        ti=next(i for i,p in enumerate(b['inputs']) if p['name']==name)
        p,q=a['outputs'][si],b['inputs'][ti]
        if q['link'] is not None or p['type']!=q['type']:raise ValueError('Invalid new connection.')
        p['links']=(p.get('links') or [])+[next_link];q['link']=next_link
        links[next_link]=[next_link,a['id'],si,b['id'],ti,p['type']];next_link+=1
    def upstream(n,name):
        p=next(p for p in n['inputs'] if p['name']==name)
        l=links.get(p.get('link'))
        return (nodes[l[1]],l[2]) if l else None
    detail['inputs'].append(port('use_anatomy','BOOLEAN',True,True))
    detail['widgets_values'].append(False)
    detail.setdefault('widgets_values_named',{})['use_anatomy']=False
    detail['size'][1]=max(detail['size'][1],900)
    pos='anatomically correct hand, natural finger proportions, coherent knuckles and joints, natural wrist, preserve hand pose'
    neg='extra fingers, missing fingers, fused fingers, malformed fingers, distorted hand, broken wrist, duplicated hand'
    for i,s in enumerate('abcdef'):
        p=upstream(detail,'positive_'+s);n=upstream(detail,'negative_'+s)
        if p is None or n is None or p[0]['id']!=n[0]['id'] or p[0]['type']!='RPGCharacterConditioning':
            raise ValueError('Expected matching character encoder for slot '+s)
        original=p[0]
        if [q['name'] for q in original['inputs']]!=['clip','positive','negative','lora_name','strength_model','strength_clip','additional_negative']:
            raise ValueError('Unexpected character encoder layout.')
        if len(original['widgets_values'])!=4:raise ValueError('Unexpected character widget layout.')
        node=copy.deepcopy(original)
        node.update(id=next_node,type='RPGHandAnatomyConditioning',title='Hand anatomy '+s.upper(),
                    pos=[x+40+(i%3)*440,y+80+(i//3)*550],size=[410,500],order=order,
                    properties={'Node name for S&R':'RPGHandAnatomyConditioning'})
        next_node+=1;order+=1;nodes[node['id']]=node
        for q in node['inputs']:q['link']=None
        for q in node['outputs']:q['links']=None
        for name,value in [('hand_positive',pos),('hand_negative',neg)]:
            node['inputs'].append(port(name,'STRING',True))
            node['widgets_values'].append(value)
            node.setdefault('widgets_values_named',{})[name]=value
        for q in original['inputs']:
            src=upstream(original,q['name'])
            if src:connect(*src,node,q['name'])
            elif q['name'] in ('clip','positive','negative'):raise ValueError('Missing source '+q['name'])
        for k in ('positive','negative'):
            name='anatomy_'+k+'_'+s
            detail['inputs'].append(port(name,'CONDITIONING',optional=True))
            si=next(j for j,q in enumerate(node['outputs']) if q['name']==k)
            connect(node,si,detail,name)
    graph['groups']=graph.get('groups',[])+[dict(id=max([0,*[g.get('id',0) for g in graph.get('groups',[])]])+1,
        title='Regional detailers — hand anatomy prompts (experimental)',bounding=[x,y,1380,1160],color='#496d56',flags={})]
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
    print(f'Updated in place: {args.workflow}' if changed else 'Hand anatomy already present; no changes.')
