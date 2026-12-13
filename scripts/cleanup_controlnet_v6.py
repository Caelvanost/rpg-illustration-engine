"""Clean and group an already migrated v2.5 UI workflow; never overwrite it."""
import argparse
import copy
import json
from pathlib import Path


def cleanup(source):
    graph = copy.deepcopy(source)
    nodes = {n['id']: n for n in graph['nodes']}
    links = {l[0]: l for l in graph['links']}
    if len(nodes) != len(graph['nodes']) or len(links) != len(graph['links']):
        raise ValueError('Duplicate node or link ID.')
    stages = [nodes.get(i) for i in (146, 170, 171, 172)]
    if any(n is None or n['type'] != 'RPGOptionalControlNet' for n in stages):
        raise ValueError('Expected migrated v2.5 ControlNet stages (146, 170, 171, 172).')
    def inp(n, name):
        return next(p for p in n['inputs'] if p['name'] == name)
    def source_node(n, name):
        lid = inp(n, name).get('link')
        return nodes[links[lid][1]] if lid is not None else None
    def disconnect(lid):
        l = links.pop(lid)
        out = nodes[l[1]]['outputs'][l[2]]
        out['links'] = [v for v in out.get('links') or [] if v != lid] or None
        nodes[l[3]]['inputs'][l[4]]['link'] = None
    def remove(n):
        for lid, l in list(links.items()):
            if n['id'] in (l[1], l[3]):
                disconnect(lid)
        del nodes[n['id']]
    def consumers(n):
        return [l for l in links.values() if l[1] == n['id']]
    presets = [source_node(n, 'preset') for n in stages]
    if any(p is None or p['type'] != 'RPGControlPreset' for p in presets) or len({p['id'] for p in presets}) != 1:
        raise ValueError('Expected one shared ControlNet preset.')
    maps = [source_node(n, 'image') for n in stages]
    if any(m is None or m['type'] != 'RPGControlMap' for m in maps) or [m['widgets_values'][0] for m in maps] != ['scribble','lineart','openpose','depth']:
        raise ValueError('Unexpected map sources; keep custom layout and migrate manually.')
    removed = []
    # Remove legacy Apply/Loader only when no remaining downstream consumer.
    for nid, kind in ((40, 'ControlNetApplyAdvanced'), (42, 'ControlNetLoader')):
        n = nodes.get(nid)
        if n and n['type'] == kind and not consumers(n):
            remove(n)
            removed.append(nid)
    # The legacy inversion can still be a legitimate manual map: leave it wired.
    n = nodes.get(38)
    if n and n['type'] == 'ImageInvert' and not consumers(n):
        remove(n)
        removed.append(38)
    # Fold the old Scribble boolean only if its sole consumer is the Scribble enabled port.
    # Otherwise preserve it (and any other custom toggle sources).
    scribble = stages[0]
    toggle = source_node(scribble, 'enabled')
    if toggle and toggle['type'] == 'Primitive boolean [Crystools]' and toggle.get('mode',0) == 0:
        vals = toggle.get('widgets_values', [])
        own = toggle.get('inputs', [])
        if len(vals) == 1 and isinstance(vals[0], bool) and len(consumers(toggle)) == 1 and all(p.get('link') is None for p in own):
            values = scribble.get('widgets_values')
            if not isinstance(values, list) or len(values) != 5:
                raise ValueError('Unexpected Scribble widget layout.')
            values[0] = vals[0]
            if isinstance(scribble.get('widgets_values_named'), dict):
                scribble['widgets_values_named']['enabled'] = vals[0]
            removed.append(toggle['id'])
            remove(toggle)
    # Arrange a single group, preserving graph connections and all remaining values.
    preset = presets[0]
    previews = []
    for m in maps:
        previews.append([nodes[l[3]] for l in consumers(m) if nodes[l[3]]['type'] == 'PreviewImage'])
    module = [preset, *stages, *maps, *[n for row in previews for n in row]]
    # Keep exclusive remaining toggle sources near their stages without deleting them.
    toggles = [source_node(n, 'enabled') for n in stages]
    extra = {t['id']:t for t in toggles if t and t['type'] == 'Primitive boolean [Crystools]' and len(consumers(t)) == 1}
    module += list(extra.values())
    ids = {n['id'] for n in module}
    # Remove only known previous ControlNet groups without other surviving nodes.
    old_prefixes = ('12  ControlNet preset', '14  Optional ControlNet chain',
                    '15  Control maps', 'Control maps v2.5', '12  Multi-ControlNet')
    groups = []
    for g in graph.get('groups', []):
        x,y,width,height = g['bounding']
        occupied = any(n['id'] not in ids and x <= n['pos'][0] < x+width and y <= n['pos'][1] < y+height for n in nodes.values())
        if not (g.get('title','').startswith(old_prefixes) and not occupied):
            groups.append(g)
    x = max([0, *[n['pos'][0]+n['size'][0] for n in nodes.values() if n['id'] not in ids],
             *[g['bounding'][0]+g['bounding'][2] for g in groups]]) + 150
    y = min(n['pos'][1] for n in nodes.values())
    preset['pos'] = [x+50,y+80]
    row_y = y+80+max(150,preset['size'][1])+70
    max_right = preset['pos'][0]+preset['size'][0]
    stage_width = max(n['size'][0] for n in stages)
    map_width = max(n['size'][0] for n in maps)
    for i,(s,m,pvs,t) in enumerate(zip(stages,maps,previews,toggles)):
        top = row_y
        if t and t['id'] in extra:
            t['pos'] = [x+50,top]
            top += t['size'][1]+50
        s['pos'] = [x+50,top]
        m['pos'] = [x+50+stage_width+70,top]
        px = m['pos'][0]+map_width+70
        for p in pvs:
            p['pos'] = [px,top]
            px += p['size'][0]+50
        max_right = max(max_right, m['pos'][0]+map_width, px)
        row_y = top+max(s['size'][1],m['size'][1],*[p['size'][1] for p in pvs])+80
    groups.append({'id':max([0,*[g.get('id',0) for g in groups]])+1,
                   'title':'12  Multi-ControlNet — preset, toggles, maps & previews',
                   'bounding':[x,y,max_right-x+50,row_y-y],'color':'#6b527d','flags':{}})
    graph['groups']=groups
    graph['nodes']=list(nodes.values())
    graph['links']=list(links.values())
    # Check every link in both directions and recalculate topological order.
    degree={nid:0 for nid in nodes}
    adj={nid:[] for nid in nodes}
    for lid,a,si,b,ti,typ in links.values():
        out,port=nodes[a]['outputs'][si],nodes[b]['inputs'][ti]
        if lid not in (out.get('links') or []) or port.get('link')!=lid or out['type']!=typ or port['type']!=typ:
            raise ValueError(f'Invalid link {lid}.')
        degree[b]+=1; adj[a].append(b)
    for nid,n in nodes.items():
        for i,p in enumerate(n.get('inputs',[])):
            lid=p.get('link')
            if lid is not None and (lid not in links or links[lid][3:5]!=[nid,i]):
                raise ValueError('Dangling input.')
        for i,p in enumerate(n.get('outputs',[])):
            for lid in p.get('links') or []:
                if lid not in links or links[lid][1:3]!=[nid,i]:
                    raise ValueError('Dangling output.')
    queue=[nid for nid,d in degree.items() if not d]
    order=0
    while queue:
        nid=queue.pop(0); nodes[nid]['order']=order; order+=1
        for b in adj[nid]:
            degree[b]-=1
            if degree[b]==0: queue.append(b)
    if order!=len(nodes): raise ValueError('Cycle in graph.')
    return graph, removed


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workflow',type=Path)
    args=parser.parse_args()
    target=args.workflow.with_name(args.workflow.stem+' - cleaned.json')
    try:
        graph, removed=cleanup(json.loads(args.workflow.read_text(encoding='utf-8-sig')))
        with target.open('x',encoding='utf-8',newline='\n') as f:
            json.dump(graph,f,ensure_ascii=False,indent=2); f.write('\n')
    except (OSError,ValueError,KeyError,TypeError,IndexError,StopIteration) as exc:
        parser.exit(1,f'Cleanup refused: {exc}\n')
    print(f'Created {target}; original unchanged. Removed node IDs: {removed}.')


if __name__=='__main__':
    main()
