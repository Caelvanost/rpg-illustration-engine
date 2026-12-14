"""Conservative hand masks, preview only."""
import hashlib
import json
from .scene import SLOTS
from .face_regions import align_mask
from .face_detail import (image_digest, box_mask, dilate, erode, inward_feather,
                          keep_largest_component, overlay)

def hand_support(row,h,w,joint_radius):
    import torch
    import cv2
    import numpy as np
    b=box_mask(row['box'],h,w)
    if 'keypoints' not in row:
        return b,'manual_box'
    points=row['keypoints']; indices=row['joint_indices']
    if len(points)!=len(indices) or len(set(indices))!=len(indices):
        raise ValueError('Invalid hand joints.')
    x,y,X,Y=row['box']
    canvas=np.zeros((Y-y,X-x),np.uint8)
    joints={i:(int(round(px))-x,int(round(py))-y) for i,(px,py) in zip(indices,points)}
    radius=max(1,round(max(X-x,Y-y)*joint_radius))
    for p in joints.values():cv2.circle(canvas,p,radius,1,-1)
    for start in (1,5,9,13,17):
        for a,z in [(0,start),*((j,j+1) for j in range(start,start+3))]:
            if a in joints and z in joints:cv2.line(canvas,joints[a],joints[z],1,2*radius+1)
    palm=[0,5,9,13,17]
    if all(i in joints for i in palm):
        cv2.fillConvexPoly(canvas,cv2.convexHull(np.array([joints[i] for i in palm],np.int32)),1)
    support=torch.zeros(h,w)
    support[y:Y,x:X]=torch.from_numpy(canvas).float()
    return support,'joint_envelope'

def build_hand_masks(regions,faces,masks,h,w,edge_guard=5,neighbor_guard=10,
                     feather=16,min_coverage=.25,joint_radius=.08,filter_components=True):
    import torch
    active=tuple(regions['active'])
    records=regions['regions']
    ids=[r['id'] for r in records]
    if len(set(ids))!=len(ids):raise ValueError('Duplicate hand IDs.')
    boxes=[box_mask(r['box'],h,w) for r in records]
    face_block=torch.zeros(h,w)
    for f in faces['regions']:face_block=torch.maximum(face_block,box_mask(f['box'],h,w))
    face_block=dilate(face_block,neighbor_guard)
    unknown=torch.zeros(h,w)
    for r,b in zip(records,boxes):
        if r.get('slot') not in active:unknown=torch.maximum(unknown,b)
    unknown=dilate(unknown,neighbor_guard)
    missing_faces=set(faces.get('missing_slots',[]))
    plans={};reports=[]
    for r,b in zip(records,boxes):
        s=r.get('slot');row={'id':r['id'],'slot':s,'box':r['box']}
        if s not in active:
            reports.append(dict(row,status='unassigned',reason=r.get('reason')))
            continue
        if s in missing_faces:
            reports.append(dict(row,status='missing_assigned_face',reason='face_assignment_required_for_slot'))
            continue
        own=masks.get(s)
        if own is None:
            if len(active)!=1 or r.get('reason')!='solo':raise ValueError('Missing own mask.')
            own=torch.ones(h,w)
        support,method=hand_support(r,h,w,joint_radius)
        neighbor=torch.zeros(h,w)
        for other,m in masks.items():
            if other!=s:neighbor=torch.maximum(neighbor,(m>=.10).float())
        for other,ob in zip(records,boxes):
            if other['id']!=r['id']:neighbor=torch.maximum(neighbor,ob)
        forbidden=torch.maximum(torch.maximum(face_block,unknown),dilate(neighbor,neighbor_guard))
        hard=support*erode((own>=.70).float(),edge_guard)*(1-forbidden)
        components=None;removed=0
        if filter_components:
            x,y,X,Y=r['box']
            kept,components,removed=keep_largest_component(hard[y:Y,x:X])
            hard[y:Y,x:X]=kept
        alpha=inward_feather(hard,feather)
        pixels=int((alpha>0).sum())
        coverage=float(hard.sum()/support.sum()) if support.sum()>0 else 0.
        status='review_required' if pixels and coverage>=min_coverage else 'insufficient_area'
        reports.append(dict(row,status=status,method=method,coverage=round(coverage,4),
            box_coverage=round(float(hard.sum()/b.sum()),4),support_pixels=int(support.sum()),
            editable_pixels=pixels,component_count=components,removed_component_pixels=removed,
            face_overlap_pixels=int(((alpha>0)&(face_block>0)).sum()),
            ambiguous_overlap_pixels=int(((alpha>0)&(unknown>0)).sum())))
        if status=='review_required':
            plans[r['id']]={'slot':s,'box':r['box'],'alpha':alpha}
    if plans and (torch.stack([p['alpha']>0 for p in plans.values()]).sum(0)>1).any():
        raise ValueError('Hand masks overlap.')
    return plans,reports

class RPGRegionalHandMaskBuilder:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{
            'enabled':('BOOLEAN',{'default':False}),
            'edge_guard':('INT',{'default':5,'min':0,'max':24}),
            'neighbor_guard':('INT',{'default':10,'min':0,'max':32}),
            'feather':('INT',{'default':16,'min':0,'max':32}),
            'min_coverage':('FLOAT',{'default':.25,'min':.05,'max':1.,'step':.05}),
            'joint_radius':('FLOAT',{'default':.08,'min':.02,'max':.20,'step':.01}),
            'filter_components':('BOOLEAN',{'default':True}),
        },'optional':{
            'regions':('RPG_HAND_REGIONS',{'lazy':True}),
            'faces':('RPG_FACE_REGIONS',{'lazy':True}),
            'image':('IMAGE',{'lazy':True}),
            **{f'mask_{s}':('MASK',{'lazy':True}) for s in SLOTS},
        }}
    RETURN_TYPES=('IMAGE','RPG_HAND_PLAN','STRING')
    RETURN_NAMES=('retouch_preview','plan','report')
    FUNCTION='build'
    CATEGORY='RPG Illustration/Detailers'
    DESCRIPTION='Review-only hand masks with face and neighbor protection; requires active face detection.'
    def check_lazy_status(self,enabled,**kw):
        if not enabled:return []
        r=kw.get('regions')
        if r is None:return ['regions'] if 'regions' in kw else []
        if r.get('status')!='review_required':return []
        names=['faces','image']
        if len(r['active'])>1 or r.get('solo_use_mask'):names += ['mask_'+s for s in r['active']]
        return [k for k in names if k in kw and kw[k] is None]
    def build(self,enabled,edge_guard,neighbor_guard,feather,min_coverage,joint_radius,
              filter_components,regions=None,faces=None,image=None,**kw):
        import torch
        if not enabled or (regions is not None and regions.get('status')!='review_required'):
            status='disabled' if not enabled else 'detector_inactive'
            return torch.zeros(1,64,64,3),{'status':status,'hands':{}},json.dumps({'status':status})
        if regions is None:raise ValueError('Connect Hand Detector regions.')
        digest=image_digest(image);h,w=image.shape[1:3]
        if (regions.get('width'),regions.get('height'),regions.get('image_digest'))!=(w,h,digest):
            raise ValueError('Hand Detector must use same original image.')
        if (not faces or faces.get('status')!='review_required' or
            (faces.get('width'),faces.get('height'),faces.get('image_digest'))!=(w,h,digest) or
            faces.get('active')!=regions.get('active')):
            raise ValueError('Enable Face Detector on the same original image and active slots.')
        missing_faces=[s for s in regions['active'] if not any(f.get('slot')==s for f in faces['regions'])]
        masks={}
        if len(regions['active'])>1 or regions.get('solo_use_mask'):
            masks={s:align_mask(kw.get('mask_'+s),h,w) for s in regions['active']}
        digests={s:hashlib.sha256(m.contiguous().numpy().tobytes()).hexdigest() for s,m in masks.items()}
        if regions.get('mask_digests')!=digests or faces.get('mask_digests')!=digests:
            raise ValueError('Regional masks differ between detectors and builder.')
        plans,rows=build_hand_masks(regions,dict(faces,missing_slots=missing_faces),masks,h,w,edge_guard,neighbor_guard,
                                    feather,min_coverage,joint_radius,filter_components)
        combined={}
        for p in plans.values():
            s=p['slot'];combined[s]=torch.maximum(combined.get(s,torch.zeros(h,w)),p['alpha'])
        data={'status':'review_required','image_digest':digest,'hands':plans}
        report={'status':'review_required','width':w,'height':h,'regions':rows,
                'editable_hands':len(plans),'edge_guard':edge_guard,'neighbor_guard':neighbor_guard,
                'feather':feather,'min_coverage':min_coverage,'joint_radius':joint_radius,
                'filter_components':filter_components,'missing_face_slots':missing_faces,
                'protected_face_boxes':len(faces['regions']),
                'warnings':regions.get('warnings',[])+(['Incomplete face assignment: affected slots excluded; all detected face boxes protected. Review missed faces visually.'] if missing_faces else []),
                'note':'Approximate joint envelope or manual box, not anatomical segmentation. Review required; missed detections are not protected.'}
        return overlay(image,combined,.65),data,json.dumps(report,indent=2)
