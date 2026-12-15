"""Resolution selection from original sketch dimensions, without loading diffusion models."""
import math
import json

def choose_resolution(width, height, budget, multiple=32):
    if min(width,height,budget,multiple)<=0:
        raise ValueError('Positive dimensions and budget required.')
    # Nearest grid dimensions to the ideal area, with a hard pixel ceiling.
    ratio=width/height
    ideal_w=math.sqrt(budget*ratio)
    ideal_h=math.sqrt(budget/ratio)
    candidates=[]
    for w in range(256,2049,multiple):
        for h in range(256,2049,multiple):
            if w*h>budget:
                continue
            cost=math.log(w/ideal_w)**2+math.log(h/ideal_h)**2
            candidates.append((cost,-w*h,w,h))
    if not candidates:
        raise ValueError('Pixel budget too small for minimum canvas.')
    _,_,w,h=min(candidates)
    return w,h

class RPGAdaptiveResolution:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{
            'mode': (['manual','adaptive'],),
            'enable_sketch': ('BOOLEAN',{'forceInput':True}),
            'manual_width': ('INT',{'default':960,'min':256,'max':2048,'step':8}),
            'manual_height': ('INT',{'default':1056,'min':256,'max':2048,'step':8}),
            'pixel_budget': ('INT',{'default':1048576,'min':65536,'max':4194304,'step':1024}),
            'multiple': (['32','64','8'],),
            'align_enabled': ('BOOLEAN',{'default':False}),
        },'optional':{'sketch':('IMAGE',{'lazy':True})}}
    RETURN_TYPES=('INT','INT','STRING','BOOLEAN')
    RETURN_NAMES=('width','height','report','align_enabled')
    FUNCTION='resolve'
    CATEGORY='RPG Illustration/Geometry'
    def check_lazy_status(self,mode,enable_sketch,**kw):
        return ['sketch'] if mode=='adaptive' and enable_sketch and 'sketch' in kw and kw['sketch'] is None else []
    def resolve(self,mode,enable_sketch,manual_width,manual_height,pixel_budget,multiple,align_enabled=False,sketch=None):
        w,h=manual_width,manual_height
        source=None
        if mode=='adaptive' and enable_sketch:
            if sketch is None or sketch.ndim!=4 or sketch.shape[0]!=1 or sketch.shape[-1]!=3:
                raise ValueError('Adaptive resolution requires one original RGB sketch.')
            sh,sw=map(int,sketch.shape[1:3])
            source=[sw,sh]
            w,h=choose_resolution(sw,sh,pixel_budget,int(multiple))
        elif mode not in ('manual','adaptive'):
            raise ValueError('Unknown resolution mode.')
        if min(w,h)<256 or max(w,h)>2048 or w%8 or h%8:
            raise ValueError('Canvas dimensions must be multiples of 8 between 256 and 2048.')
        report={'mode':mode,'effective_mode':'adaptive' if source else 'manual',
                'source':source,'width':w,'height':h,'pixels':w*h,'pixel_budget':pixel_budget,'alignment_enabled':align_enabled,
                'ratio_error_percent':round(100*((w/h)/(source[0]/source[1])-1),4) if source else None}
        return w,h,json.dumps(report,indent=2),align_enabled

class RPGAlignSpatial:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{'width':('INT',{'forceInput':True}),'height':('INT',{'forceInput':True}),
                            'enabled':('BOOLEAN',{'default':False,'forceInput':True})},
                'optional':{'image':('IMAGE',{'lazy':True}),'mask':('MASK',{'lazy':True})}}
    RETURN_TYPES=('IMAGE','MASK')
    RETURN_NAMES=('image','mask')
    FUNCTION='align'
    CATEGORY='RPG Illustration/Geometry'
    def check_lazy_status(self,**kw):
        return [k for k in ('image','mask') if k in kw and kw[k] is None]
    def align(self,width,height,enabled,image=None,mask=None):
        if not enabled:
            return image,mask
        import torch
        import torch.nn.functional as F
        if min(width,height)<1 or max(width,height)>2048:
            raise ValueError('Invalid target canvas.')
        # All maps and masks must represent the same full source canvas.
        # Stretch uses identical normalized coordinates; no independent crop/pad.
        if image is not None:
            if image.ndim!=4 or image.shape[-1]!=3:
                raise ValueError('Expected BHWC RGB image.')
            image=F.interpolate(image.permute(0,3,1,2),size=(height,width),mode='bilinear',
                                align_corners=False,antialias=True).permute(0,2,3,1).contiguous()
        if mask is not None:
            if mask.ndim==2: mask=mask.unsqueeze(0)
            if mask.ndim!=3: raise ValueError('Expected BHW mask.')
            mask=F.interpolate(mask.unsqueeze(1).float(),size=(height,width),mode='nearest-exact').squeeze(1)
        return image,mask
