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
            'mode': (['manual','adaptive','original_ratio','original_size'],),
            'enable_sketch': ('BOOLEAN',{'forceInput':True}),
            'manual_width': ('INT',{'default':960,'min':256,'max':2048,'step':8}),
            'manual_height': ('INT',{'default':1056,'min':256,'max':2048,'step':8}),
            'pixel_budget': ('INT',{'default':1048576,'min':65536,'max':4194304,'step':1024}),
            'multiple': (['32','64','8'],),
            'align_enabled': ('BOOLEAN',{'default':False}),
        },'optional':{'sketch':('IMAGE',{'lazy':True})}}
    RETURN_TYPES=('INT','INT','STRING','BOOLEAN','RPG_GEOMETRY')
    RETURN_NAMES=('width','height','report','align_enabled','geometry')
    FUNCTION='resolve'
    CATEGORY='RPG Illustration/Geometry'
    def check_lazy_status(self,mode,enable_sketch,**kw):
        return ['sketch'] if mode in ('adaptive','original_ratio','original_size') and enable_sketch and 'sketch' in kw and kw['sketch'] is None else []
    def resolve(self,mode,enable_sketch,manual_width,manual_height,pixel_budget,multiple,align_enabled=False,sketch=None):
        w,h=manual_width,manual_height
        source=None
        if mode in ('adaptive','original_ratio','original_size') and enable_sketch:
            if sketch is None or sketch.ndim!=4 or sketch.shape[0]!=1 or sketch.shape[-1]!=3:
                raise ValueError('Adaptive resolution requires one original RGB sketch.')
            sh,sw=map(int,sketch.shape[1:3])
            source=[sw,sh]
            w,h=choose_resolution(sw,sh,pixel_budget,int(multiple))
        elif mode not in ('manual','adaptive','original_ratio','original_size'):
            raise ValueError('Unknown resolution mode.')
        if min(w,h)<256 or max(w,h)>2048 or w%8 or h%8:
            raise ValueError('Canvas dimensions must be multiples of 8 between 256 and 2048.')
        exact=source is not None and mode in ('original_ratio','original_size')
        content_w,content_h=w,h
        final_w,final_h=w,h
        if exact:
            sw,sh=source
            scale=min(w/sw,h/sh)
            content_w=max(1,min(w,round(sw*scale)))
            content_h=max(1,min(h,round(sh*scale)))
            if mode=='original_size':
                final_w,final_h=sw,sh
            else:
                divisor=math.gcd(sw,sh)
                rw,rh=sw//divisor,sh//divisor
                factor=max(1,min(divisor,round(min(content_w/rw,content_h/rh))))
                final_w,final_h=rw*factor,rh*factor
            align_enabled=True
        left,top=(w-content_w)//2,(h-content_h)//2
        geometry={'canvas':[w,h],'content':[left,top,content_w,content_h],
                  'final':[final_w,final_h],'exact':exact}
        report={'mode':mode,'effective_mode':mode if source else 'manual',
                'source':source,'width':w,'height':h,'pixels':w*h,'pixel_budget':pixel_budget,'alignment_enabled':align_enabled,
                'ratio_error_percent':round(100*((w/h)/(source[0]/source[1])-1),4) if source else None}
        report.update(geometry=geometry, final_ratio_error_percent=0.0 if exact else report['ratio_error_percent'])
        return w,h,json.dumps(report,indent=2),align_enabled,geometry

class RPGAlignSpatial:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{'width':('INT',{'forceInput':True}),'height':('INT',{'forceInput':True}),
                            'enabled':('BOOLEAN',{'default':False,'forceInput':True})},
                'optional':{'image':('IMAGE',{'lazy':True}),'mask':('MASK',{'lazy':True}),'geometry':('RPG_GEOMETRY',)}}
    RETURN_TYPES=('IMAGE','MASK')
    RETURN_NAMES=('image','mask')
    FUNCTION='align'
    CATEGORY='RPG Illustration/Geometry'
    def check_lazy_status(self,**kw):
        return [k for k in ('image','mask') if k in kw and kw[k] is None]
    def align(self,width,height,enabled,image=None,mask=None,geometry=None):
        if not enabled:
            return image,mask
        import torch
        import torch.nn.functional as F
        if min(width,height)<1 or max(width,height)>2048:
            raise ValueError('Invalid target canvas.')
        left,top,cw,ch=0,0,width,height
        if geometry is not None:
            if geometry['canvas']!=[width,height]: raise ValueError('Geometry canvas mismatch.')
            left,top,cw,ch=geometry['content']
        padding=(left,width-cw-left,top,height-ch-top)
        # All maps and masks must represent the same full source canvas.
        # Stretch uses identical normalized coordinates; no independent crop/pad.
        if image is not None:
            if image.ndim!=4 or image.shape[-1]!=3:
                raise ValueError('Expected BHWC RGB image.')
            image=F.interpolate(image.permute(0,3,1,2),size=(ch,cw),mode='bilinear',
                                align_corners=False,antialias=True)
            if any(padding): image=F.pad(image,padding,mode='replicate')
            image=image.permute(0,2,3,1).contiguous()
        if mask is not None:
            if mask.ndim==2: mask=mask.unsqueeze(0)
            if mask.ndim!=3: raise ValueError('Expected BHW mask.')
            mask=F.interpolate(mask.unsqueeze(1).float(),size=(ch,cw),mode='nearest-exact')
            if any(padding): mask=F.pad(mask,padding,value=0)
            mask=mask.squeeze(1)
        return image,mask


class RPGRestoreGeometry:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required':{'image':('IMAGE',),'geometry':('RPG_GEOMETRY',)}}
    RETURN_TYPES=('IMAGE',)
    RETURN_NAMES=('image',)
    FUNCTION='restore'
    CATEGORY='RPG Illustration/Geometry'
    def restore(self,image,geometry):
        if not geometry['exact']:
            return (image,)
        import torch.nn.functional as F
        w,h=geometry['canvas']
        if image.ndim!=4 or image.shape[-1]!=3 or tuple(image.shape[1:3])!=(h,w):
            raise ValueError('Final image does not match the generation canvas.')
        x,y,cw,ch=geometry['content']
        fw,fh=geometry['final']
        image=image[:,y:y+ch,x:x+cw,:]
        if (cw,ch)!=(fw,fh):
            image=F.interpolate(image.permute(0,3,1,2),size=(fh,fw),mode='bicubic',
                                align_corners=False,antialias=True).permute(0,2,3,1)
        return (image.clamp(0,1).contiguous(),)
