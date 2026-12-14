"""Experimental hand region preview from explicitly supplied render-coordinate boxes."""
import json
from .scene import SLOTS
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
        }}
    RETURN_TYPES=('IMAGE','RPG_HAND_REGIONS','STRING')
    RETURN_NAMES=('preview','regions','report')
    FUNCTION='detect'
    CATEGORY='RPG Illustration/Detailers'
    DESCRIPTION='Manual hand candidate preview and regional association. No automatic detection or sampling.'
    def check_lazy_status(self,enabled,solo_use_mask=False,**kw):
        if not enabled:return []
        if kw.get('scene') is None:return ['scene'] if 'scene' in kw else []
        active=[s for s in SLOTS if s in kw['scene']['active']]
        if not active:return []
        names=['image']+([f'mask_{s}' for s in active] if len(active)>1 or solo_use_mask else [])
        return [k for k in names if k in kw and kw[k] is None]
    def detect(self,enabled,boxes_json,min_overlap,min_margin,solo_use_mask=False,image=None,scene=None,**kw):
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
        rows=associate_hands(parse_boxes(boxes_json,h,w),masks,active,min_overlap,min_margin)
        from PIL import Image,ImageDraw
        import numpy as np
        canvas=Image.fromarray(image[0].detach().cpu().clamp(0,1).mul(255).round().byte().numpy())
        draw=ImageDraw.Draw(canvas)
        for row in rows:
            x,y,X,Y=row['box']
            color='#3bea87' if row['slot'] else '#ffae35'
            draw.rectangle((x,y,X-1,Y-1),outline=color,width=3)
            draw.text((x+2,max(0,y-13)),f"H{row['id']} {(row['slot'] or '?').upper()}",fill=color,stroke_width=1,stroke_fill='black')
        data={'status':'review_required','source':'manual_boxes','width':w,'height':h,'active':active,'regions':rows,'warnings':warnings}
        report=json.dumps(data,indent=2)
        data['image_digest']=digest
        return torch.from_numpy(np.array(canvas).copy()).float().div(255).unsqueeze(0),data,report
