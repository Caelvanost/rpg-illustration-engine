"""Wire consolidated local debug export without replacing personal settings."""
import argparse
import json
import os
import tempfile
from pathlib import Path
from copy import deepcopy

def migrate(source):
    g=deepcopy(source)
    nodes=g['nodes']
    def one(kind):
        found=[n for n in nodes if n['type']==kind]
        if len(found)!=1: raise ValueError('Expected one '+kind)
        return found[0]
    debug=one('RPGDebugMarkdown')
    face=one('RPGRegionalFaceMaskBuilder')
    detectors=[n for n in nodes if n['type']=='RPGRegionalFaceDetector']
    if not detectors: raise ValueError('Missing face detector')
    region_link=next(p['link'] for p in face['inputs'] if p['type']=='RPG_FACE_REGIONS')
    primary_id=next(l[1] for l in g['links'] if l[0]==region_link)
    primary=next(n for n in detectors if n['id']==primary_id)
    hand=one('RPGRegionalHandDetailer')
    restore=next((n for n in nodes if n['type']=='RPGRestoreGeometry'),hand)
    resolution=next((n for n in nodes if n['type']=='RPGAdaptiveResolution'),None)
    links=g['links']
    lid=max([g.get('last_link_id',0),*(l[0] for l in links)])
    def wire(key,n,output):
        nonlocal lid
        si=next(i for i,p in enumerate(n['outputs']) if p['name']==output)
        p=n['outputs'][si]
        ti=next((i for i,q in enumerate(debug['inputs']) if q['name']==key),None)
        if ti is None:
            ti=len(debug['inputs'])
            debug['inputs'].append({'name':key,'localized_name':key,'type':p['type'],'link':None,'shape':7})
        q=debug['inputs'][ti]
        if q['type']!=p['type']: raise ValueError('Type mismatch '+key)
        if q.get('link') is not None:
            old=next(l for l in links if l[0]==q['link'])
            if old[1:3]==[n['id'],si]: return
            src=next(v for v in nodes if v['id']==old[1])
            src['outputs'][old[2]]['links'].remove(old[0])
            links.remove(old)
        lid+=1
        q['link']=lid
        p['links']=(p.get('links') or [])+[lid]
        links.append([lid,n['id'],si,debug['id'],ti,p['type']])
    if not any(p['name']=='export_zip' for p in debug['inputs']):
        debug['inputs'].append({'name':'export_zip','localized_name':'export_zip','type':'BOOLEAN','link':None,'widget':{'name':'export_zip'}})
        debug['widgets_values'].append(True)
    for key,n,out in [
        ('generation_base',one('VAEDecode'),'IMAGE'),
        ('final_image',restore,'image'),
        ('face_detection',primary,'preview'),
        ('face_masks',face,'retouch_preview'),
        ('face_report',primary,'report'),
        ('face_mask_report',face,'report'),
        ('face_detail_report',one('RPGRegionalFaceDetailer'),'report'),
        ('hand_detection',one('RPGRegionalHandDetector'),'preview'),
        ('hand_masks',one('RPGRegionalHandMaskBuilder'),'retouch_preview'),
        ('hand_report',one('RPGRegionalHandDetector'),'report'),
        ('hand_mask_report',one('RPGRegionalHandMaskBuilder'),'report'),
        ('hand_detail_report',hand,'report')]:
        wire(key,n,out)
    if resolution: wire('resolution_report',resolution,'report')
    protection=[n for n in detectors if n!=primary]
    if len(protection)==1: wire('face_protection_report',protection[0],'report')
    debug['size'][1]=max(debug['size'][1],650)
    g['last_link_id']=lid
    return g

def update(path):
    path=Path(path)
    original=json.loads(path.read_text(encoding='utf-8-sig'))
    result=migrate(original)
    if result==original: return
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
            temp=Path(f.name)
            json.dump(result,f,ensure_ascii=False,indent=2)
        os.replace(temp,path)
    finally:
        if temp: temp.unlink(missing_ok=True)
    print('Updated in place:',path)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('workflow',nargs='+')
    for path in parser.parse_args().workflow: update(path)
