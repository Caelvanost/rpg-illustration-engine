"""Add adaptive resolution and shared alignment to an existing workflow in place."""
import argparse
import copy
import json
import os
import tempfile
from pathlib import Path

def compatible_types(source, target, link):
    """Allow ComfyUI wildcard ports without accepting conflicting concrete types."""
    concrete = [set(v.split(',')) for v in (source, target, link)
                if isinstance(v, str) and v != '*']
    if any(not isinstance(v, str) for v in (source, target, link)):
        return source == target == link
    return not concrete or bool(set.intersection(*concrete))

def migrate_base(source):
    graph=copy.deepcopy(source)
    nodes={n['id']:n for n in graph['nodes']}
    links={l[0]:l for l in graph['links']}
    if len(nodes)!=len(graph['nodes']) or len(links)!=len(graph['links']):
        raise ValueError('Duplicate IDs.')
    def only(kind):
        found=[n for n in nodes.values() if n['type']==kind]
        if len(found)!=1: raise ValueError('Expected exactly one '+kind)
        return found[0]
    def inp(n,k): return next(i for i,p in enumerate(n['inputs']) if p['name']==k)
    def upstream(n,k):
        l=links.get(n['inputs'][inp(n,k)].get('link'))
        return (l[1],l[2]) if l else None
    def validate():
        adj={i:[] for i in nodes};degree={i:0 for i in nodes}
        for lid,a,si,b,ti,t in links.values():
            p,q=nodes[a]['outputs'][si],nodes[b]['inputs'][ti]
            if lid not in (p.get('links') or []) or q.get('link')!=lid or not compatible_types(p['type'],q['type'],t):
                raise ValueError('Inconsistent link '+str(lid))
            adj[a].append(b);degree[b]+=1
        for n in nodes.values():
            for i,p in enumerate(n.get('inputs',[])):
                lid=p.get('link')
                if lid is not None and (lid not in links or links[lid][3:5]!=[n['id'],i]):
                    raise ValueError('Dangling input.')
            for i,p in enumerate(n.get('outputs',[])):
                for lid in p.get('links') or []:
                    if lid not in links or links[lid][1:3]!=[n['id'],i]:
                        raise ValueError('Dangling output.')
        queue=[i for i in nodes if degree[i]==0];count=0
        while queue:
            i=queue.pop();count+=1
            for b in adj[i]:
                degree[b]-=1
                if degree[b]==0:queue.append(b)
        if count!=len(nodes):raise ValueError('Cycle.')
    validate()
    latent=only('EmptyLatentImage')
    scene=only('RPGSplitSceneInputs')
    existing=[n for n in nodes.values() if n['type']=='RPGAdaptiveResolution']
    if existing:
        if len(existing)==1 and upstream(latent,'width')==(existing[0]['id'],0) and upstream(latent,'height')==(existing[0]['id'],1):
            return graph
        raise ValueError('Partial geometry integration.')
    if any(n['type']=='RPGAlignSpatial' for n in nodes.values()):
        raise ValueError('Unexpected existing alignment nodes.')
    if any(upstream(latent,k) is not None for k in ('width','height')):
        raise ValueError('Latent dimensions already linked.')
    widgets=[p['name'] for p in latent['inputs'] if p.get('widget')]
    if len(widgets)!=len(latent['widgets_values']):raise ValueError('Unexpected latent widget layout.')
    w,h=(latent['widgets_values'][widgets.index(k)] for k in ('width','height'))
    sketch=upstream(scene,'image_sketch')
    toggle=upstream(scene,'enable_sketch')
    if sketch is None or toggle is None:
        raise ValueError('Expected sketch and enable_sketch sources.')
    ni=max([graph.get('last_node_id',0),*nodes]);li=max([graph.get('last_link_id',0),*links])
    order=max(n.get('order',0) for n in nodes.values())
    x=max(n['pos'][0]+n['size'][0] for n in nodes.values())+100
    y=min(n['pos'][1] for n in nodes.values())
    def add(kind,title,spec,outs,pos,size,mode=0):
        nonlocal ni,order
        ni+=1;order+=1
        inputs=[];values=[]
        for k,t,v in spec:
            p={'name':k,'localized_name':k,'type':t,'link':None}
            if v is not None:p['widget']={'name':k};values.append(v)
            inputs.append(p)
        n={'id':ni,'type':kind,'title':title,'pos':pos,'size':size,'mode':mode,'order':order,'flags':{},
           'properties':{'Node name for S&R':kind},'inputs':inputs,
           'outputs':[{'name':k,'localized_name':k,'type':t,'links':None} for k,t in outs],
           'widgets_values':values}
        nodes[ni]=n
        return n
    def connect(src,n,k):
        nonlocal li
        a,si=src;ti=inp(n,k);p=nodes[a]['outputs'][si];q=n['inputs'][ti]
        if q.get('link') is not None or p['type']!=q['type']:raise ValueError('Invalid connection '+k)
        li+=1;q['link']=li;p['links']=(p.get('links') or [])+[li];links[li]=[li,a,si,n['id'],ti,p['type']]
    def replace(src,n,k):
        q=n['inputs'][inp(n,k)];lid=q.get('link')
        if lid is not None:
            _,a,si,_,_,_=links.pop(lid);nodes[a]['outputs'][si]['links'].remove(lid);q['link']=None
        connect(src,n,k)
    r=add('RPGAdaptiveResolution','Adaptive resolution — shared canvas',
          [('mode','COMBO','manual'),('enable_sketch','BOOLEAN',None),('manual_width','INT',w),('manual_height','INT',h),
           ('pixel_budget','INT',1048576),('multiple','COMBO','32'),('align_enabled','BOOLEAN',False),('sketch','IMAGE',None)],
          [('width','INT'),('height','INT'),('report','STRING'),('align_enabled','BOOLEAN')],[x,y],[390,300])
    connect(sketch,r,'sketch');connect(toggle,r,'enable_sketch')
    connect((r['id'],0),latent,'width');connect((r['id'],1),latent,'height')
    # One shared resizer per original source and type; never resize portraits or VLM input.
    targets={}
    mask_consumers={'RPGRegionalConditioning','RPGRegionalFaceDetector','RPGRegionalFaceMaskBuilder',
                    'RPGRegionalHandDetector','RPGRegionalHandMaskBuilder','RPGControlMap'}
    for n in list(nodes.values()):
        for p in n.get('inputs',[]):
            k=p['name']
            typ='MASK' if n['type'] in mask_consumers and n['type']!='RPGControlMap' and k in ['mask_'+s for s in 'abcdef'] else (
                'IMAGE' if n['type']=='RPGOptionalControlNet' and k=='image' else None)
            if typ:
                src=upstream(n,k)
                if src:targets.setdefault((src,typ),[]).append((n,k))
    for i,((src,typ),destinations) in enumerate(targets.items()):
        n=add('RPGAlignSpatial','Align '+typ.lower()+' — '+str(src[0]),
              [('width','INT',None),('height','INT',None),('enabled','BOOLEAN',None),
               ('image','IMAGE',None),('mask','MASK',None)],
              [('image','IMAGE'),('mask','MASK')],[x+440+(i%3)*340,y+(i//3)*210],[300,180])
        for k,j in [('width',0),('height',1),('enabled',3)]:connect((r['id'],j),n,k)
        connect(src,n,typ.lower())
        for dst,k in destinations:replace((n['id'],0 if typ=='IMAGE' else 1),dst,k)
    report=add('ShowText|pysssss','Adaptive resolution report',[('text','STRING',None)],
               [('STRING','STRING')],[x,y+350],[390,300],2)
    connect((r['id'],2),report,'text')
    validate()
    graph.update(nodes=list(nodes.values()),links=list(links.values()),last_node_id=ni,last_link_id=li,
                 revision=graph.get('revision',0)+1)
    return graph

def migrate(source):
    graph=migrate_base(source)
    nodes={n['id']:n for n in graph['nodes']}
    links={l[0]:l for l in graph['links']}
    def only(kind):
        found=[n for n in nodes.values() if n['type']==kind]
        if len(found)!=1:raise ValueError('Expected exactly one '+kind)
        return found[0]
    r=only('RPGAdaptiveResolution')
    hand=only('RPGRegionalHandDetailer')
    ni=max([graph.get('last_node_id',0),*nodes])
    li=max([graph.get('last_link_id',0),*links])
    def connect(a,si,b,ti):
        nonlocal li
        p,q=a['outputs'][si],b['inputs'][ti]
        if q.get('link') is not None or p['type']!=q['type']:
            raise ValueError('Invalid geometry connection.')
        li+=1;p['links']=(p.get('links') or [])+[li];q['link']=li
        links[li]=[li,a['id'],si,b['id'],ti,p['type']]
    def port(name,typ):
        return {'name':name,'localized_name':name,'type':typ,'link':None}
    restores=[n for n in nodes.values() if n['type']=='RPGRestoreGeometry']
    if restores:
        if len(restores)!=1:raise ValueError('Duplicate restoration nodes.')
        # Existing complete migration: verify geometry connections before returning.
        if len(r['outputs'])!=5:raise ValueError('Partial geometry upgrade.')
        for n in [*restores,*[n for n in nodes.values() if n['type']=='RPGAlignSpatial']]:
            q=next((p for p in n['inputs'] if p['name']=='geometry'),None)
            l=links.get(q.get('link')) if q else None
            if not l or l[1:3]!=[r['id'],4]:raise ValueError('Missing shared geometry.')
        return graph
    if len(r['outputs'])!=4:raise ValueError('Unexpected resolution outputs.')
    r['outputs'].append({'name':'geometry','localized_name':'geometry','type':'RPG_GEOMETRY','links':None})
    for n in nodes.values():
        if n['type']=='RPGAlignSpatial':
            if any(p['name']=='geometry' for p in n['inputs']):raise ValueError('Partial align upgrade.')
            n['inputs'].append(port('geometry','RPG_GEOMETRY'))
            connect(r,4,n,len(n['inputs'])-1)
    si=next(i for i,p in enumerate(hand['outputs']) if p['name']=='image')
    # Only terminal image sinks on the final hand branch; leave diagnostics in working coordinates.
    destinations=[]
    for lid in list(hand['outputs'][si].get('links') or []):
        l=links[lid];dst=nodes[l[3]]
        if dst['type'] in ('PreviewImage','SaveImage') and dst['inputs'][l[4]]['name']=='images':
            destinations.append((lid,dst,l[4]))
    if not destinations:raise ValueError('No final preview/save connected to Hand Detailer.')
    ni+=1
    n={'id':ni,'type':'RPGRestoreGeometry','title':'Restore original image geometry',
       'pos':[hand['pos'][0],hand['pos'][1]+hand['size'][1]+80],'size':[350,110],
       'mode':0,'order':max(v.get('order',0) for v in nodes.values())+1,'flags':{},
       'properties':{'Node name for S&R':'RPGRestoreGeometry'},
       'inputs':[port('image','IMAGE'),port('geometry','RPG_GEOMETRY')],
       'outputs':[{'name':'image','localized_name':'image','type':'IMAGE','links':None}],
       'widgets_values':[]}
    nodes[ni]=n
    for lid,dst,ti in destinations:
        del links[lid];hand['outputs'][si]['links'].remove(lid);dst['inputs'][ti]['link']=None
        connect(n,0,dst,ti)
    connect(hand,si,n,0);connect(r,4,n,1)
    graph.update(nodes=list(nodes.values()),links=list(links.values()),last_node_id=ni,last_link_id=li,
                 revision=graph.get('revision',0)+1)
    # Base migration validates reciprocal links and acyclicity even for an existing adaptive node.
    return migrate_base(graph)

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
    print(f'Updated in place: {args.workflow}' if changed else 'Geometry integration already present; no changes.')
