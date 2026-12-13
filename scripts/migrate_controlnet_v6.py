"""Non-destructive v2.4.1 -> v2.5 migration for the canonical ID layout."""
import argparse
import copy
import json
from pathlib import Path


def migrate(source, template):
    graph = copy.deepcopy(source)
    nodes = {n['id']: n for n in graph['nodes']}
    tpl = {n['id']: n for n in template['nodes']}
    expected = {38:'ImageInvert',40:'ControlNetApplyAdvanced',42:'ControlNetLoader',85:'LoadImage',
                90:'RPGSplitSceneInputs',101:'Primitive boolean [Crystools]',133:'RPGRegionalConditioning',
                146:'RPGControlNetSwitch',170:'RPGOptionalControlNet',171:'RPGOptionalControlNet',172:'RPGOptionalControlNet'}
    for nid, kind in expected.items():
        if nodes.get(nid, {}).get('type') != kind:
            raise ValueError(f'Expected v2.4.1 node {nid}: {kind}. Import the template manually for customized layouts.')
    if any(n['type'] in ('RPGControlMap','RPGControlPreset') for n in nodes.values()):
        raise ValueError('Already migrated.')
    if any(not isinstance(l,list) or len(l)!=6 for l in graph['links']):
        raise ValueError('Unsupported UI link format.')
    links = {l[0]:l for l in graph['links']}
    def ip(nid, name):
        return next((p for p in nodes[nid]['inputs'] if p['name']==name), None)
    def incoming(nid,name):
        p = ip(nid,name)
        if p is None or p.get('link') is None:
            return None
        l = links[p['link']]
        return (l[1], nodes[l[1]]['outputs'][l[2]]['name'])
    def disconnect(nid,name):
        p=ip(nid,name)
        if p is None or p.get('link') is None:
            return
        lid=p['link']
        l=links.pop(lid)
        out=nodes[l[1]]['outputs'][l[2]]
        out['links']=[v for v in out.get('links') or [] if v!=lid] or None
        p['link']=None
    next_link=max([graph.get('last_link_id',0),*links])
    next_node=max([graph.get('last_node_id',0),*nodes])
    def connect(src, nid, name):
        nonlocal next_link
        if src is None:
            return
        a, port=src
        si=next(i for i,p in enumerate(nodes[a]['outputs']) if p['name']==port)
        ti=next(i for i,p in enumerate(nodes[nid]['inputs']) if p['name']==name)
        out=nodes[a]['outputs'][si]
        inp=nodes[nid]['inputs'][ti]
        if inp.get('link') is not None or out['type']!=inp['type']:
            raise ValueError(f'Incompatible connection: {a}.{port} -> {nid}.{name}')
        next_link+=1
        links[next_link]=[next_link,a,si,nid,ti,out['type']]
        out['links']=[*(out.get('links') or []),next_link]
        inp['link']=next_link
    def clone(t, pos):
        nonlocal next_node
        next_node+=1
        n=copy.deepcopy(t)
        n['id']=next_node
        n['pos']=pos
        for p in n.get('inputs',[]): p['link']=None
        for p in n.get('outputs',[]): p['links']=None
        nodes[next_node]=n
        return next_node
    def values(n, names):
        if any(incoming(n['id'],k) is not None for k in names):
            raise ValueError('Linked native ControlNet parameter unsupported; migrate manually.')
        named=n.get('widgets_values_named',{})
        if all(k in named for k in names): return [named[k] for k in names]
        vals=n.get('widgets_values',[])
        if len(vals)!=len(names): raise ValueError('Unexpected widget layout.')
        return vals
    # Ensure the standard Scribble branch, otherwise do not silently change routing.
    for field, expected_source in [('controlled_positive',(40,'positive')),('controlled_negative',(40,'negative'))]:
        if incoming(146,field)!=expected_source: raise ValueError('Customized Scribble branch; migrate manually.')
    if incoming(40,'control_net')!=(42,'CONTROL_NET'): raise ValueError('Customized Scribble model source.')
    if any(nodes[nid].get('mode',0)!=0 for nid in (40,42,146)):
        raise ValueError('Muted or bypassed native Scribble path; migrate manually.')
    if incoming(40,'positive')!=incoming(146,'base_positive') or incoming(40,'negative')!=incoming(146,'base_negative'):
        raise ValueError('Customized native Scribble conditioning; migrate manually.')
    old_scribble_map=incoming(40,'image')
    if old_scribble_map is None: raise ValueError('Scribble map missing.')
    old_scribble_enabled=incoming(146,'enabled')
    if old_scribble_enabled is None: raise ValueError('Scribble enable source missing.')
    params=values(nodes[40],['strength','start_percent','end_percent'])
    model,=values(nodes[42],['control_net_name'])
    a,b=incoming(146,'base_positive'),incoming(146,'base_negative')
    vae=incoming(40,'vae')
    for p in nodes[146]['inputs']: disconnect(146,p['name'])
    old=nodes[146]
    new=copy.deepcopy(tpl[146])
    new['pos']=old['pos']
    new['outputs']=old['outputs']
    for p in new['inputs']: p['link']=None
    names=['enabled','control_net_name','strength','start_percent','end_percent']
    new['widgets_values']=[False,model,*params]
    new['widgets_values_named']=dict(zip(names,new['widgets_values']))
    nodes[146]=new
    for src,name in [(a,'positive'),(b,'negative'),(vae,'vae'),(old_scribble_enabled,'enabled')]:
        connect(src,146,name)
    # Keep disconnected legacy nodes in the private copy so shared custom branches are not destroyed.
    right=max(n['pos'][0]+n['size'][0] for n in nodes.values())+150
    top=min(n['pos'][1] for n in nodes.values())
    preset_t=next(n for n in tpl.values() if n['type']=='RPGControlPreset')
    preset=clone(preset_t,[right,top])
    maps={n['widgets_values_named']['kind']:n for n in tpl.values() if n['type']=='RPGControlMap'}
    preview=next(n for n in tpl.values() if n['type']=='PreviewImage' and n.get('title','').startswith('Preview scribble'))
    for i,(kind,stage) in enumerate(zip(('scribble','lineart','openpose','depth'),(146,170,171,172))):
        existing=old_scribble_map if i==0 else incoming(stage,'image')
        disconnect(stage,'image')
        if ip(stage,'preset') is not None and ip(stage,'preset').get('link') is not None:
            raise ValueError('Already connected preset; migrate manually.')
        if ip(stage,'preset') is None:
            nodes[stage]['inputs'].append(copy.deepcopy(next(p for p in tpl[stage]['inputs'] if p['name']=='preset')))
            ip(stage,'preset')['link']=None
        m=clone(maps[kind],[right+450,top+i*550])
        # Preserve any existing prepared map in the personal workflow.
        if existing is not None:
            nodes[m]['widgets_values'][1]='manual'
            nodes[m]['widgets_values_named']['mode']='manual'
            connect(existing,m,'manual_map')
        connect((85,'IMAGE'),m,'sketch')
        if kind=='openpose':
            connect((90,'scene'),m,'scene')
            for s in 'abcdef':
                connect(incoming(133,'mask_'+s),m,'mask_'+s)
        connect((m,'control_map'),stage,'image')
        connect((preset,kind),stage,'preset')
        pv=clone(preview,[right+900,top+i*550])
        nodes[pv]['title']='Preview '+kind+' (unmute to inspect)'
        connect((m,'control_map'),pv,'images')
    # Keep private nodes and groups intact; add a separate visible module.
    groups=graph.setdefault('groups',[])
    groups.append({'id':max([0,*[g.get('id',0) for g in groups]])+1,
                   'title':'Control maps v2.5 — presets and previews',
                   'bounding':[right-50,top-80,1320,2290],
                   'color':'#6b527d','flags':{}})
    graph['nodes']=list(nodes.values())
    graph['links']=list(links.values())
    graph['last_node_id'],graph['last_link_id']=next_node,next_link
    # Verify both directions, types and DAG, including unchanged private nodes.
    degree={nid:0 for nid in nodes}
    adj={nid:[] for nid in nodes}
    for lid,a,si,b,ti,typ in links.values():
        out,inp=nodes[a]['outputs'][si],nodes[b]['inputs'][ti]
        if lid not in (out.get('links') or []) or inp['link']!=lid or out['type']!=typ or inp['type']!=typ:
            raise ValueError(f'Invalid link {lid}.')
        degree[b]+=1; adj[a].append(b)
    for nid,n in nodes.items():
        for i,p in enumerate(n.get('inputs',[])):
            lid=p.get('link')
            if lid is not None and (lid not in links or links[lid][3:5]!=[nid,i]):
                raise ValueError(f'Dangling input link on {nid}.{p["name"]}.')
        for i,p in enumerate(n.get('outputs',[])):
            for lid in p.get('links') or []:
                if lid not in links or links[lid][1:3]!=[nid,i]:
                    raise ValueError(f'Dangling output link on {nid}.{p["name"]}.')
    queue=[nid for nid,d in degree.items() if not d]
    order=0
    while queue:
        a=queue.pop(0); nodes[a]['order']=order; order+=1
        for b in adj[a]:
            degree[b]-=1
            if not degree[b]: queue.append(b)
    if order!=len(nodes): raise ValueError('Cycle in migrated graph.')
    return graph


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workflow',type=Path)
    args=parser.parse_args()
    template=Path(__file__).resolve().parents[1]/'Workflows'/'RPG Illustration Engine.json'
    target=args.workflow.with_name(args.workflow.stem+' - v2.5.json')
    try:
        graph=migrate(json.loads(args.workflow.read_text(encoding='utf-8-sig')),json.loads(template.read_text(encoding='utf-8')))
        from cleanup_controlnet_v6 import cleanup
        graph, _ = cleanup(graph)
        with target.open('x',encoding='utf-8',newline='\n') as f:
            json.dump(graph,f,ensure_ascii=False,indent=2); f.write('\n')
    except (OSError,ValueError,KeyError,TypeError,StopIteration) as exc:
        parser.exit(1,f'Migration refused: {exc}\n')
    print(f'Created {target}; original unchanged. Custom preset retains old controls; existing maps are manual.')


if __name__=='__main__':
    main()
