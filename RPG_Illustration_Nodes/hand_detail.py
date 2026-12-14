"""Opt-in sequential hand refinement using reviewed hand plans."""
import json
import time
from .scene import SLOTS
from .face_detail import image_digest, crop_bounds, sample_patch, composite

def approvals(enabled,denoise,approved_hands):
    if not enabled or denoise<=0:return []
    rows=json.loads(approved_hands)
    if not isinstance(rows,list) or len(rows)>12:raise ValueError('Expected list of reviewed hand IDs.')
    if any(type(i) is not int or not 1<=i<=12 for i in rows) or len(set(rows))!=len(rows):
        raise ValueError('Expected distinct integer hand IDs from 1 to 12.')
    return sorted(rows)

def validate_plan(image,plan):
    import torch
    if plan.get('status')!='review_required' or plan.get('image_digest')!=image_digest(image):
        raise ValueError('Hand plan stale or inactive; review again.')
    h,w=image.shape[1:3]
    union=torch.zeros(h,w,dtype=torch.bool)
    for i,p in plan['hands'].items():
        if type(i) is not int or not 1<=i<=12 or p['slot'] not in SLOTS:
            raise ValueError('Invalid hand plan entry.')
        a=p['alpha'];x,y,X,Y=p['box']
        if not (0<=x<X<=w and 0<=y<Y<=h):raise ValueError('Invalid hand box.')
        if tuple(a.shape)!=(h,w) or not torch.isfinite(a).all() or a.min()<0 or a.max()>1:
            raise ValueError('Invalid hand alpha.')
        support=a.detach().cpu()>0
        if not support.any() or int(support.sum())!=int(support[y:Y,x:X].sum()) or (union&support).any():
            raise ValueError('Hand alpha empty, outside box, or overlapping.')
        union|=support

class RPGRegionalHandDetailer:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{
            'image':('IMAGE',),'enabled':('BOOLEAN',{'default':False}),
            'approved_hands':('STRING',{'default':'[]'}),
            'detail_seed':('INT',{'default':123456789,'min':0,'max':0xffffffffffffffff}),
            'steps':('INT',{'default':16,'min':1,'max':40}),
            'cfg':('FLOAT',{'default':5.,'min':1.,'max':12.,'step':.1}),
            'denoise':('FLOAT',{'default':.45,'min':0.,'max':.65,'step':.05}),
            'target_size':('INT',{'default':512,'min':256,'max':768,'step':64}),
            'padding':('FLOAT',{'default':.35,'min':.1,'max':1.,'step':.05}),
        },'optional':{
            'plan':('RPG_HAND_PLAN',{'lazy':True}),
            'model':('MODEL',{'lazy':True}),'vae':('VAE',{'lazy':True}),
            **{f'{k}_{s}':('CONDITIONING',{'lazy':True}) for s in SLOTS for k in ('positive','negative')},
            'use_anatomy':('BOOLEAN',{'default':False}),
            **{f'anatomy_{k}_{s}':('CONDITIONING',{'lazy':True}) for s in SLOTS for k in ('positive','negative')},
        }}
    RETURN_TYPES=('IMAGE','STRING')
    RETURN_NAMES=('image','report')
    FUNCTION='detail'
    CATEGORY='RPG Illustration/Detailers'
    DESCRIPTION='Review the current hand mask report before approving IDs. Sequential local sampling; no edit outside alpha.'
    def check_lazy_status(self,enabled,denoise,approved_hands,**kw):
        ids=approvals(enabled,denoise,approved_hands)
        if not ids:return []
        plan=kw.get('plan')
        if plan is None:return ['plan'] if 'plan' in kw else []
        slots={plan['hands'][i]['slot'] for i in ids if i in plan.get('hands',{})}
        prefix='anatomy_' if kw.get('use_anatomy',False) else ''
        names=['model','vae']+[f'{prefix}{k}_{s}' for s in sorted(slots) for k in ('positive','negative')] if slots else []
        return [k for k in names if k in kw and kw[k] is None]
    def detail(self,image,enabled,approved_hands,detail_seed,steps,cfg,denoise,target_size,padding,**kw):
        ids=approvals(enabled,denoise,approved_hands)
        if not ids:return image,json.dumps({'status':'disabled_or_no_approval','retouches':[]})
        plan=kw.get('plan')
        if plan is None:raise ValueError('Connect Hand Mask Builder plan.')
        hands=plan.get('hands',{})
        # Never silently reinterpret an ID that disappeared.
        if any(i not in hands for i in ids):
            return image,json.dumps({'status':'no_eligible_regions','retouches':[],
                'unavailable_ids':[i for i in ids if i not in hands]})
        validate_plan(image,plan)
        model,vae=kw.get('model'),kw.get('vae')
        if model is None or vae is None:raise ValueError('Connect base model and VAE.')
        prefix='anatomy_' if kw.get('use_anatomy',False) else ''
        for i in ids:
            s=hands[i]['slot']
            if any(kw.get(prefix+k+'_'+s) is None for k in ('positive','negative')):
                raise ValueError('Missing selected slot conditioning: '+s)
        h,w=image.shape[1:3]
        out=image.clone();rows=[]
        for i in ids:
            start=time.perf_counter()
            p=hands[i];s=p['slot']
            x,y,X,Y=crop_bounds(p['box'],h,w,padding)
            alpha=p['alpha'][y:Y,x:X]
            seed=(detail_seed+i-1)&0xffffffffffffffff
            patch=sample_patch(image[:,y:Y,x:X,:],alpha,model,vae,
                kw[prefix+'positive_'+s],kw[prefix+'negative_'+s],seed,steps,cfg,denoise,target_size)
            out[:,y:Y,x:X,:]=composite(out[:,y:Y,x:X,:],patch,alpha)
            rows.append({'id':i,'slot':s,'status':'sampled','crop':[x,y,X,Y],
                         'seed':seed,'editable_pixels':int((alpha>0).sum()),
                         'seconds':round(time.perf_counter()-start,3)})
            del patch
        return out,json.dumps({'status':'completed','retouches':rows,'steps':steps,'cfg':cfg,
            'denoise':denoise,'target_size':target_size,'padding':padding,
            'sampler':'dpmpp_2m','scheduler':'karras',
            'conditioning_mode':'anatomy' if prefix else 'raw',
            'note':'Review current IDs before each run. Anatomy mode uses separately encoded augmented character prompts.'},indent=2)
