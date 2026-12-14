"""Append disabled local retouch branches to an alpha 1 workflow."""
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
    if any(n['type']=='RPGRegionalFaceMaskBuilder' for n in nodes.values()):
        raise ValueError('Face Mask Builder already exists.')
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
    detector=only('RPGRegionalFaceDetector')
    sampler=only('KSampler')
    debug=only('RPGDebugMarkdown')
    def src(node,name):
        p=next(p for p in node['inputs'] if p['name']==name)
        l=links.get(p.get('link'))
        return (nodes[l[1]],l[2]) if l else None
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

    slots='abcdef'
    mw=[["enabled","BOOLEAN",False],["edge_guard","INT",5],["neighbor_guard","INT",10],["feather","INT",16],["min_coverage","FLOAT",0.25]]
    dw=[["enabled","BOOLEAN",False],["approve_a","BOOLEAN",False],["approve_b","BOOLEAN",False],["approve_c","BOOLEAN",False],["approve_d","BOOLEAN",False],["approve_e","BOOLEAN",False],["approve_f","BOOLEAN",False],["detail_seed","INT",123456789],["steps","INT",16],["cfg","FLOAT",5],["denoise","FLOAT",0.45],["target_size","INT",512],["padding","FLOAT",0.35]]
    def settings(spec):
        return [port(n,t,widget=True) for n,t,v in spec]
    def vals(spec):
        return [v for n,t,v in spec]
    def named(node,spec):
        node['widgets_values_named']={n:v for n,t,v in spec}
    def wire(a,si,b,name):
        ti=next(i for i,p in enumerate(b['inputs']) if p['name']==name)
        connect(a,si,b,ti)
    m=add('RPGRegionalFaceMaskBuilder','Face Mask Builder — review overlays',[x+40,y+80],[400,400],
          settings(mw)+[port('regions','RPG_FACE_REGIONS',optional=True),port('image','IMAGE',optional=True)]
          +[port('mask_'+s,'MASK',optional=True) for s in slots]+[port('filter_components','BOOLEAN',widget=True,optional=True)],
          [out('regional_preview','IMAGE'),out('retouch_preview','IMAGE'),out('plan','RPG_FACE_PLAN'),out('report','STRING')],vals(mw)+[True])
    d=add('RPGRegionalFaceDetailer','Face Detailer — approve slots after review',[x+40,y+550],[420,740],
          [port('image','IMAGE')]+settings(dw)+[port('plan','RPG_FACE_PLAN',optional=True),port('model','MODEL',optional=True),port('vae','VAE',optional=True)]
          +[port(k+'_'+s,'CONDITIONING',optional=True) for s in slots for k in ('positive','negative')],
          [out('image','IMAGE'),out('report','STRING')],vals(dw))
    named(m,mw);m['widgets_values_named']['filter_components']=True;named(d,dw)
    wire(detector,1,m,'regions');wire(decoder,0,m,'image');wire(decoder,0,d,'image');wire(m,2,d,'plan')
    wire(*src(sampler,'model'),d,'model');wire(*src(decoder,'vae'),d,'vae')
    for s in slots:
        mask=src(detector,'mask_'+s)
        if mask:wire(*mask,m,'mask_'+s)
        for k in ('positive','negative'):
            source=upstream(k+'_'+s)
            if source:wire(*source,d,k+'_'+s)
    def preview(source,i,title,pos):
        n=add('PreviewImage',title,pos,[400,440],[port('images','IMAGE')],[],[],2)
        wire(source,i,n,'images')
    def report(source,i,title,pos):
        n=add('ShowText|pysssss',title,pos,[400,300],[port('text','STRING')],[out('STRING','STRING')],[],2)
        wire(source,i,n,'text')
    preview(m,0,'Regional masks — unmute',[x+500,y+80])
    preview(m,1,'Editable face masks — unmute',[x+940,y+80])
    report(m,3,'Face mask report — unmute',[x+1380,y+80])
    preview(d,0,'Refined image — unmute',[x+500,y+550])
    report(d,1,'Retouch report — unmute',[x+1380,y+550])
    save=add('SaveImage','Save refined image — optional',[x+940,y+550],[400,440],
             [port('images','IMAGE'),port('filename_prefix','STRING',widget=True)],[],['RPG_Illustration_Refined'],2)
    wire(d,0,save,'images')
    if any(p['name']=='include_detailers' for p in debug['inputs']):
        raise ValueError('Debug already migrated.')
    debug['inputs'].append(port('include_detailers','BOOLEAN',widget=True))
    debug['widgets_values'].append(False)
    debug.setdefault('widgets_values_named',{})['include_detailers']=False
    for name,source,i in [('face_report',detector,2),('face_mask_report',m,3),('face_detail_report',d,1)]:
        debug['inputs'].append(port(name,'STRING',optional=True))
        wire(source,i,debug,name)
    graph['groups']=graph.get('groups',[])+[dict(id=max([0,*[g.get('id',0) for g in graph.get('groups',[])]])+1,
        title='17  Regional detailers — mask review and face retouch (experimental)',bounding=[x,y,1830,1350],color='#496d56',flags={})]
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
    target=args.workflow.with_name(args.workflow.stem+' - face-detail-alpha2.json')
    try:
        graph=migrate(json.loads(args.workflow.read_text(encoding='utf-8-sig')))
        with target.open('x',encoding='utf-8') as f:json.dump(graph,f,indent=2,ensure_ascii=False);f.write('\n')
    except (OSError,ValueError,TypeError,KeyError,IndexError,StopIteration) as exc:
        p.exit(1,f'Migration refused: {exc}\n')
    print(f'Created {target}; original unchanged.')
