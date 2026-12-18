"""Experimental manual and DWPose hand candidate preview."""
import json
import hashlib
from .scene import SLOTS
from .control_maps import BBOX, POSE
from .face_regions import align_mask
from .face_detail import image_digest

def associate_hands(rows, masks, active, minimum=.50, margin=.15):
    result = []
    for row in rows:
        x1,y1,x2,y2 = row['box']
        scores = {s: float(m[y1:y2,x1:x2].mean()) for s,m in masks.items()}
        ranked = sorted(scores, key=scores.get, reverse=True)
        slot, reason = None, 'no_match'
        if len(active)==1 and not masks:
            slot, reason = active[0], 'solo'
        elif ranked:
            best = ranked[0]
            second = scores[ranked[1]] if len(ranked)>1 else 0.
            if scores[best]>=minimum and scores[best]>second and scores[best]-second>=margin:
                slot, reason = best, 'mask_overlap'
            elif scores[best]>=minimum:
                reason = 'ambiguous_overlap'
        result.append(dict(row,slot=slot,reason=reason,overlaps={s:round(v,4) for s,v in scores.items()}))
    # Overlapping candidate boxes require review rather than automatic arbitration.
    for i,a in enumerate(result):
        for b in result[i+1:]:
            x,y,X,Y=a['box']; u,v,U,V=b['box']
            if min(X,U)>max(x,u) and min(Y,V)>max(y,v):
                a['slot']=b['slot']=None
                a['reason']=b['reason']='overlapping_candidates'
    return result

def parse_boxes(value,h,w):
    rows=json.loads(value)
    if not isinstance(rows,list) or len(rows)>12:
        raise ValueError('Expected JSON list of up to 12 hand boxes.')
    result=[]
    for i,box in enumerate(rows):
        if not isinstance(box,list) or len(box)!=4 or any(type(v) is not int for v in box):
            raise ValueError('Each hand box must be four integer render coordinates.')
        x,y,X,Y=box
        if not (0<=x<X<=w and 0<=y<Y<=h):
            raise ValueError('Hand box outside render canvas.')
        result.append({'id':i+1,'box':box})
    return result

def automatic_boxes(payload,h,w,min_points=8,padding=.10):
    """Read one OpenPose frame, retaining only reported points, not inferred fingers."""
    import math
    if isinstance(payload,str):payload=json.loads(payload)
    if isinstance(payload,(list,tuple)):
        if len(payload)!=1:raise ValueError('Expected one DWPose frame.')
        payload=payload[0]
    if not isinstance(payload,dict) or not isinstance(payload.get('people'),list):
        raise ValueError('Unsupported DWPose keypoint schema.')
    cw,ch=payload.get('canvas_width'),payload.get('canvas_height')
    if type(cw) is not int or type(ch) is not int or min(cw,ch)<=0:
        raise ValueError('Invalid DWPose canvas.')
    # The caller pads to a multiple of 64 before inference. Refuse an
    # unexpected coordinate canvas instead of guessing its transform.
    if (cw,ch)!=(math.ceil(w/64)*64,math.ceil(h/64)*64):
        raise ValueError(f'Unexpected DWPose canvas {cw}x{ch}; expected padded render size.')
    rows=[];skipped=[]
    for i,person in enumerate(payload['people']):
        if not isinstance(person,dict):raise ValueError('Invalid DWPose person.')
        for side in ('left','right'):
            raw=person.get('hand_'+side+'_keypoints_2d')
            if raw is None or raw==[]:continue
            if not isinstance(raw,list) or len(raw)!=63:
                raise ValueError('Expected 21 flat DWPose hand point triples.')
            points=[];joint_indices=[]
            for j in range(0,63,3):
                x,y,c=raw[j:j+3]
                if not all(type(v) in (int,float) and math.isfinite(v) for v in (x,y,c)):
                    raise ValueError('Invalid DWPose point.')
                if c>=.5 and 0<=x<w and 0<=y<h:
                    points.append([float(x),float(y)])
                    joint_indices.append(j//3)
            if len(points)<min_points:
                skipped.append({'person':i,'side':side,'valid_points':len(points),'reason':'insufficient_points'})
                continue
            xs,ys=zip(*points)
            span=max(max(xs)-min(xs),max(ys)-min(ys))
            if span<8 or min(max(xs)-min(xs),max(ys)-min(ys))<2:
                skipped.append({'person':i,'side':side,'valid_points':len(points),'reason':'degenerate_points'})
                continue
            p=span*padding
            box=[max(0,math.floor(min(xs)-p)),max(0,math.floor(min(ys)-p)),
                 min(w,math.ceil(max(xs)+p+1)),min(h,math.ceil(max(ys)+p+1))]
            rows.append({'id':len(rows)+1,'box':box,'person':i,'side':side,
                         'valid_points':len(points),'keypoints':points,'joint_indices':joint_indices})
    if len(rows)>12:raise ValueError('More than 12 automatic hand candidates; use manual mode.')
    return rows,skipped

def duplicate_metrics(a,b):
    """Compare corresponding joint indices, not compacted point positions."""
    import math
    x,y,X,Y=a['box'];u,v,U,V=b['box']
    inter=max(0,min(X,U)-max(x,u))*max(0,min(Y,V)-max(y,v))
    iou=inter/((X-x)*(Y-y)+(U-u)*(V-v)-inter)
    pa=dict(zip(a['joint_indices'],a['keypoints']))
    pb=dict(zip(b['joint_indices'],b['keypoints']))
    common=sorted(pa.keys() & pb.keys())
    scale=min(max(X-x,Y-y),max(U-u,V-v))
    distances=sorted(math.dist(pa[i],pb[i])/scale for i in common)
    return {'iou':iou,'common_points':len(common),
            'mean_distance':sum(distances)/len(distances) if distances else None,
            'max_distance':max(distances) if distances else None,
            'wrist_distance':math.dist(pa[0],pb[0])/scale if 0 in common else None}

def deduplicate_hands(rows):
    """Suppress only mutually similar, same-side detections from different people.
    Ambiguous chains and conflicting candidates remain for overlap protection.
    """
    pairs={}
    for i,a in enumerate(rows):
        for j in range(i+1,len(rows)):
            b=rows[j]
            if a['person']==b['person'] or a['side']!=b['side']:continue
            m=duplicate_metrics(a,b)
            if (m['iou']>=.75 and m['common_points']>=12 and
                m['mean_distance']<=.06 and m['max_distance']<=.15 and
                m['wrist_distance'] is not None and m['wrist_distance']<=.08):
                pairs[i,j]=m
    neighbors={i:set() for i in range(len(rows))}
    for i,j in pairs:
        neighbors[i].add(j);neighbors[j].add(i)
    visited=set();removed=set();report=[]
    for i in range(len(rows)):
        if i in visited:continue
        group={i};queue=[i]
        while queue:
            k=queue.pop()
            for j in neighbors[k]-group:
                group.add(j);queue.append(j)
        visited.update(group)
        if len(group)<2:continue
        ordered=sorted(group)
        if any((a,b) not in pairs for p,a in enumerate(ordered) for b in ordered[p+1:]):
            continue
        # Point count is completeness, not detector confidence. Stable ID breaks ties.
        keep=min(group,key=lambda k:(-rows[k]['valid_points'],rows[k]['id']))
        for k in sorted(group-{keep}):
            removed.add(k)
            report.append({'removed_id':rows[k]['id'],'kept_id':rows[keep]['id'],
                           'reason':'same_hand_duplicate',
                           **pairs[tuple(sorted((k,keep)))]})
    return [r for i,r in enumerate(rows) if i not in removed],report

def run_dwpose(image,bbox_detector,pose_estimator,body_for_assignment=False):
    import torch.nn.functional as F
    from nodes import NODE_CLASS_MAPPINGS
    cls=NODE_CLASS_MAPPINGS.get('DWPreprocessor')
    if cls is None:raise RuntimeError('DWPose unavailable; install the existing controlnet_aux extension or use manual mode.')
    if tuple(getattr(cls,'RETURN_TYPES',()))[:2]!=('IMAGE','POSE_KEYPOINT'):
        raise RuntimeError('Unsupported DWPose output contract; use manual mode.')
    h,w=image.shape[1:3]
    # Explicit bottom/right padding avoids ambiguity about the internal canvas.
    padded=F.pad(image.permute(0,3,1,2),(0,(-w)%64,0,(-h)%64),mode='replicate').permute(0,2,3,1)
    obj=cls()
    result=getattr(obj,obj.FUNCTION)(image=padded,detect_hand='enable',detect_body='enable' if body_for_assignment else 'disable',
        detect_face='disable',resolution=1024,bbox_detector=bbox_detector,
        pose_estimator=pose_estimator,scale_stick_for_xinsr_cn='disable')
    if isinstance(result,dict):result=result.get('result')
    if not isinstance(result,(tuple,list)) or len(result)!=2:
        raise RuntimeError('Unexpected DWPose result; use manual mode.')
    return result[1]

class RPGRegionalHandDetector:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{
            'enabled':('BOOLEAN',{'default':False}),
            'boxes_json':('STRING',{'default':'[]','multiline':True}),
            'min_overlap':('FLOAT',{'default':.50,'min':.05,'max':1.,'step':.05}),
            'min_margin':('FLOAT',{'default':.15,'min':0.,'max':1.,'step':.05}),
            'solo_use_mask':('BOOLEAN',{'default':False}),
        },'optional':{
            'image':('IMAGE',{'lazy':True}),'scene':('RPG_SCENE',{'lazy':True}),
            **{f'mask_{s}':('MASK',{'lazy':True}) for s in SLOTS},
            'mode':(['manual','automatic'],{'default':'manual'}),
            'bbox_detector':(BBOX,{'default':'yolo_nas_m_fp16.onnx'}),
            'pose_estimator':(POSE,{'default':'dw-ll_ucoco_384.onnx'}),
            'min_points':('INT',{'default':8,'min':3,'max':21}),
            'box_padding':('FLOAT',{'default':.10,'min':0.,'max':.50,'step':.05}),
            'body_for_assignment':('BOOLEAN',{'default':False}),
        }}
    RETURN_TYPES=('IMAGE','RPG_HAND_REGIONS','STRING')
    RETURN_NAMES=('preview','regions','report')
    FUNCTION='detect'
    CATEGORY='RPG Illustration/Detailers'
    DESCRIPTION='Manual or DWPose hand candidate preview; regional association only, no sampling.'
    def check_lazy_status(self,enabled,solo_use_mask=False,**kw):
        if not enabled:return []
        if kw.get('scene') is None:return ['scene'] if 'scene' in kw else []
        active=[s for s in SLOTS if s in kw['scene']['active']]
        if not active:return []
        names=['image']+([f'mask_{s}' for s in active] if len(active)>1 or solo_use_mask else [])
        return [k for k in names if k in kw and kw[k] is None]
    def detect(self,enabled,boxes_json,min_overlap,min_margin,solo_use_mask=False,image=None,scene=None,mode='manual',bbox_detector='yolo_nas_m_fp16.onnx',
               pose_estimator='dw-ll_ucoco_384.onnx',min_points=8,box_padding=.10,body_for_assignment=False,**kw):
        import torch
        if not enabled or (scene is not None and not scene['active']):
            data={'status':'disabled' if not enabled else 'no_active_slots','regions':[]}
            return torch.zeros(1,64,64,3),data,json.dumps(data)
        if scene is None:raise ValueError('Connect scene.')
        digest=image_digest(image)
        h,w=image.shape[1:3]
        active=[s for s in SLOTS if s in scene['active']]
        masks={};warnings=[]
        if len(active)>1 or solo_use_mask:
            for s in active:
                m=kw.get(f'mask_{s}')
                masks[s]=align_mask(m,h,w)
                if abs((m.shape[-1]/m.shape[-2])/(w/h)-1.)>.01:
                    warnings.append(f'Mask {s.upper()} aspect ratio differs; verify alignment.')
        skipped=[];duplicates=[];raw_count=0;pose_payload=None
        if mode=='automatic':
            pose_payload=run_dwpose(image,bbox_detector,pose_estimator,body_for_assignment=body_for_assignment)
            candidates,skipped=automatic_boxes(pose_payload,h,w,min_points,box_padding)
            raw_count=len(candidates)
            candidates,duplicates=deduplicate_hands(candidates)
        elif mode=='manual':
            candidates=parse_boxes(boxes_json,h,w)
        else:raise ValueError('Unknown hand detector mode.')
        rows=associate_hands(candidates,masks,active,min_overlap,min_margin)
        from PIL import Image,ImageDraw
        import numpy as np
        canvas=Image.fromarray(image[0].detach().cpu().clamp(0,1).mul(255).round().byte().numpy())
        draw=ImageDraw.Draw(canvas)
        for row in rows:
            x,y,X,Y=row['box']
            color='#3bea87' if row['slot'] else '#ffae35'
            draw.rectangle((x,y,X-1,Y-1),outline=color,width=3)
            draw.text((x+2,max(0,y-13)),f"H{row['id']} {(row['slot'] or '?').upper()}",fill=color,stroke_width=1,stroke_fill='black')
        data={'status':'review_required','source':'dwpose' if mode=='automatic' else 'manual_boxes','width':w,'height':h,'active':active,'regions':rows,'warnings':warnings}
        if mode=='automatic':
            data.update(skipped=skipped,min_points=min_points,box_padding=box_padding,
                        raw_candidate_count=raw_count,duplicates=duplicates,
                        deduplication={'iou_min':.75,'common_points_min':12,'mean_distance_max':.06,
                                       'max_distance_max':.15,'wrist_distance_max':.08},
                        bbox_detector=bbox_detector,pose_estimator=pose_estimator,
                        note='Exported point validity is not calibrated confidence; review all candidates.')
        report=json.dumps(data,indent=2)
        if mode=='automatic' and body_for_assignment:
            # Keep keypoints only in the in-memory regions output, never in the text report.
            # Person indices must correspond to this exact hand-inference invocation.
            data['pose_keypoints']=pose_payload
        data['image_digest']=digest
        data['solo_use_mask']=solo_use_mask
        data['mask_digests']={s:hashlib.sha256(m.contiguous().numpy().tobytes()).hexdigest() for s,m in masks.items()}
        return torch.from_numpy(np.array(canvas).copy()).float().div(255).unsqueeze(0),data,report
