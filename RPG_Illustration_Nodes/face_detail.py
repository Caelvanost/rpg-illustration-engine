"""Opt-in local face refinement for illustrations. Preview and explicit per-slot approval."""
import hashlib
import json
import math
import time
from .scene import SLOTS
from .face_regions import align_mask

COLORS = ((1., .15, .15), (.15, .85, 1.), (.2, 1., .25),
          (1., .75, .1), (.8, .25, 1.), (1., .4, .75))


def image_digest(image):
    import torch
    if (not isinstance(image, torch.Tensor) or image.ndim != 4 or
            image.shape[0] != 1 or image.shape[-1] != 3 or
            min(image.shape[1:3]) < 8 or not torch.isfinite(image).all()):
        raise ValueError('Expected one finite RGB image (BHWC).')
    return hashlib.sha256(image.detach().cpu().float().contiguous().numpy().tobytes()).hexdigest()


def dilate(mask, radius):
    import torch.nn.functional as F
    if radius <= 0:
        return mask
    return F.max_pool2d(mask[None, None], 2*radius+1, 1, radius)[0, 0]


def erode(mask, radius):
    import torch.nn.functional as F
    if radius <= 0:
        return mask
    # Explicit zero outside canvas, including for masks touching an image edge.
    return 1 - F.max_pool2d(F.pad(1-mask[None, None], (radius,)*4, value=1),
                            2*radius+1, 1)[0, 0]


def inward_feather(hard, radius):
    import torch
    import torch.nn.functional as F
    if radius <= 0:
        return hard
    # Convolution is allowed to spread values internally; hard clipping prevents
    # any support outside the authorized mask.
    soft = F.avg_pool2d(hard[None, None], 2*radius+1, 1, radius)[0, 0]
    return torch.minimum(soft, hard)


def box_mask(box, h, w):
    import torch
    if (not isinstance(box, (list, tuple)) or len(box) != 4 or
            any(not isinstance(v, int) for v in box)):
        raise ValueError('Invalid face box.')
    x1, y1, x2, y2 = box
    if not (0 <= x1 < x2 <= w and 0 <= y1 < y2 <= h):
        raise ValueError('Face box outside render canvas.')
    mask = torch.zeros(h, w)
    mask[y1:y2, x1:x2] = 1.
    return mask


def keep_largest_component(hard):
    """Keep the largest 8-connected foreground component of a binary CPU mask.

    Ties are resolved by the first foreground pixel in row-major order.
    Never fill holes, dilate, or add pixels to the authorized area.
    """
    import cv2
    import numpy as np
    import torch
    binary = np.ascontiguousarray(hard.detach().cpu().numpy() > 0, dtype=np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    components = int(count - 1)
    if components <= 1:
        return hard, components, 0
    areas = stats[1:, cv2.CC_STAT_AREA]
    largest = int(areas.max())
    candidates = np.flatnonzero(areas == largest) + 1
    if len(candidates) == 1:
        chosen = int(candidates[0])
    else:
        chosen = int(labels.ravel()[np.flatnonzero(np.isin(labels.ravel(), candidates))[0]])
    kept = torch.from_numpy(labels == chosen).to(device=hard.device, dtype=hard.dtype)
    return hard * kept, components, int(areas.sum()) - largest


def build_masks(regions, masks, h, w, edge_guard, neighbor_guard, feather, min_coverage,
                filter_components=True):
    import torch
    active = tuple(s for s in SLOTS if s in regions['active'])
    records = regions['regions']
    boxes = [box_mask(r['box'], h, w) for r in records]
    # Unknown faces are protected by their full boxes. Assigned neighbors use
    # their masks: rectangular boxes can overlap even when subjects do not.
    unknown = torch.zeros(h, w)
    for r, b in zip(records, boxes):
        if r.get('slot') not in active:
            unknown = torch.maximum(unknown, b)
    result, reports = {}, []
    for r, b in zip(records, boxes):
        s = r.get('slot')
        if s not in active:
            reports.append({'slot': None, 'box': r['box'], 'status': 'unassigned',
                            'reason': r.get('reason')})
            continue
        if sum(q.get('slot') == s for q in records) != 1:
            reports.append({'slot': s, 'status': 'duplicate_slot', 'box': r['box']})
            continue
        own = masks.get(s)
        if own is None:
            if len(active) != 1 or r.get('reason') != 'solo':
                raise ValueError('Missing mask for slot '+s)
            own = torch.ones(h, w)
        forbidden = unknown.clone()
        for other, m in masks.items():
            if other != s:
                forbidden = torch.maximum(forbidden, (m >= .10).float())
        own = erode((own >= .70).float(), edge_guard)
        hard = b * own * (1-dilate(forbidden, neighbor_guard))
        # Filter after neighbor protection, before feathering and coverage gating.
        # Only the face box needs component analysis, not the full render canvas.
        components, removed_pixels = None, 0
        if filter_components:
            x1, y1, x2, y2 = r['box']
            kept, components, removed_pixels = keep_largest_component(hard[y1:y2, x1:x2])
            hard[y1:y2, x1:x2] = kept
        alpha = inward_feather(hard, feather)
        coverage = float(hard.sum() / b.sum())
        row = {'slot': s, 'box': r['box'], 'coverage': round(coverage, 4),
               'editable_pixels': int((alpha > 0).sum()),
               'component_count': components, 'removed_component_pixels': removed_pixels,
               'status': 'review_required' if coverage >= min_coverage and alpha.max() > 0 else 'insufficient_area'}
        reports.append(row)
        if row['status'] == 'review_required':
            result[s] = {'box': list(r['box']), 'alpha': alpha}
    # Independent alpha supports must never overlap, even on malformed inputs.
    if result:
        if (torch.stack([v['alpha'] > 0 for v in result.values()]).sum(0) > 1).any():
            raise ValueError('Face masks overlap; refine regional masks before retouching.')
    return result, reports


def overlay(image, masks, opacity=.40):
    import torch
    out = image.detach().cpu().float().clone()
    for i, s in enumerate(SLOTS):
        if s in masks:
            a = masks[s].detach().cpu().float()[None, ..., None] * opacity
            c = torch.tensor(COLORS[i], dtype=out.dtype).view(1,1,1,3)
            out = out*(1-a)+c*a
    return out


class RPGRegionalFaceMaskBuilder:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'enabled': ('BOOLEAN', {'default': False}),
            'edge_guard': ('INT', {'default': 5, 'min': 0, 'max': 24}),
            'neighbor_guard': ('INT', {'default': 10, 'min': 0, 'max': 32}),
            'feather': ('INT', {'default': 16, 'min': 0, 'max': 32}),
            'min_coverage': ('FLOAT', {'default': .25, 'min': .05, 'max': 1., 'step': .05}),
        }, 'optional': {
            'regions': ('RPG_FACE_REGIONS', {'lazy': True}),
            'image': ('IMAGE', {'lazy': True}),
            **{f'mask_{s}': ('MASK', {'lazy': True}) for s in SLOTS},
            'filter_components': ('BOOLEAN', {'default': True}),
        }}
    RETURN_TYPES = ('IMAGE', 'IMAGE', 'RPG_FACE_PLAN', 'STRING')
    RETURN_NAMES = ('regional_preview', 'retouch_preview', 'plan', 'report')
    FUNCTION = 'build'
    CATEGORY = 'RPG Illustration/Detailers'
    DESCRIPTION = 'Preview only. Conservative face masks; review alignment and authorize individual slots before sampling.'

    def check_lazy_status(self, enabled, **kw):
        if not enabled:
            return []
        r = kw.get('regions')
        if r is None:
            return ['regions'] if 'regions' in kw else []
        if r.get('status') != 'review_required':
            return []
        names = ['image']
        if len(r['active']) > 1 or r.get('solo_use_mask', False):
            names += [f'mask_{s}' for s in r['active']]
        return [k for k in names if k in kw and kw[k] is None]

    def build(self, enabled, edge_guard, neighbor_guard, feather, min_coverage,
              regions=None, image=None, filter_components=True, **kw):
        import torch
        if not enabled or (regions is not None and regions.get('status') != 'review_required'):
            status = 'disabled' if not enabled else 'detector_inactive'
            data = {'status': status, 'slots': {}}
            blank = torch.zeros(1,64,64,3)
            return blank, blank, data, json.dumps({'status':status})
        if regions is None:
            raise ValueError('Connect Face Detector regions.')
        digest = image_digest(image)
        h, w = image.shape[1:3]
        if (regions.get('width'), regions.get('height')) != (w,h) or regions.get('image_digest') != digest:
            raise ValueError('Face detection and mask builder must use the same original image; rerun detector.')
        masks = {}
        if len(regions['active']) > 1 or regions.get('solo_use_mask',False):
            masks = {s: align_mask(kw.get(f'mask_{s}'),h,w) for s in regions['active']}
        # Verify that the exact mask inputs match those used for detection.
        for s,m in masks.items():
            if regions.get('mask_digests',{}).get(s) != hashlib.sha256(m.contiguous().numpy().tobytes()).hexdigest():
                raise ValueError('Regional masks differ from detection; reconnect the same masks and rerun.')
        plans, rows = build_masks(regions,masks,h,w,edge_guard,neighbor_guard,feather,min_coverage,
                                  filter_components=filter_components)
        data = {'status':'review_required', 'image_digest':digest, 'slots':plans}
        report = {'status':'review_required', 'width':w,'height':h,'regions':rows,
                  'warnings':regions.get('warnings',[]),
                  'edge_guard':edge_guard,'neighbor_guard':neighbor_guard,'feather':feather,
                  'min_coverage':min_coverage, 'filter_components':filter_components,
                  'note':'Masks are approximate. Largest component is a spatial heuristic, not face segmentation. Review overlays. Component count is null when filtering is off.'}
        return overlay(image,masks), overlay(image,{s:v['alpha'] for s,v in plans.items()}, .65), data, json.dumps(report,indent=2)


def crop_bounds(box, h, w, padding):
    x1,y1,x2,y2 = box
    dx,dy = math.ceil((x2-x1)*padding), math.ceil((y2-y1)*padding)
    return max(0,x1-dx),max(0,y1-dy),min(w,x2+dx),min(h,y2+dy)


def composite(original, patch, alpha):
    import torch
    a = alpha.to(device=original.device,dtype=original.dtype)[None,...,None]
    p = patch.to(device=original.device,dtype=original.dtype)
    if p.shape != original.shape or not torch.isfinite(p).all():
        raise ValueError('Invalid decoded detail patch.')
    return torch.where(a>0,original*(1-a)+p.clamp(0,1)*a,original)


def sample_patch(image, alpha, model, vae, positive, negative, seed, steps, cfg, denoise, target_size):
    import torch.nn.functional as F
    from nodes import VAEEncode, VAEDecode, common_ksampler
    h,w=image.shape[1:3]
    scale=target_size/max(h,w)
    rh,rw=max(8,round(h*scale/8)*8),max(8,round(w*scale/8)*8)
    resized=F.interpolate(image.permute(0,3,1,2),size=(rh,rw),mode='bilinear',align_corners=False).permute(0,2,3,1)
    latent,=VAEEncode().encode(vae,resized)
    # Native latent noise mask, full resolution relative to the resized crop.
    latent=dict(latent,noise_mask=F.interpolate((alpha>0).float()[None,None],size=(rh,rw),mode='nearest')[:,0])
    result,=common_ksampler(model,seed,steps,cfg,'dpmpp_2m','karras',positive,negative,latent,denoise=denoise)
    decoded,=VAEDecode().decode(vae,result)
    return F.interpolate(decoded.permute(0,3,1,2),size=(h,w),mode='bilinear',align_corners=False).permute(0,2,3,1)


class RPGRegionalFaceDetailer:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'image': ('IMAGE',),
            'enabled': ('BOOLEAN', {'default': False}),
            **{f'approve_{s}': ('BOOLEAN', {'default': False}) for s in SLOTS},
            'detail_seed': ('INT', {'default':123456789,'min':0,'max':0xffffffffffffffff}),
            'steps': ('INT', {'default':16,'min':1,'max':40}),
            'cfg': ('FLOAT', {'default':5.,'min':1.,'max':12.,'step':.1}),
            'denoise': ('FLOAT', {'default':.45,'min':0.,'max':.65,'step':.05}),
            'target_size': ('INT', {'default':512,'min':256,'max':768,'step':64}),
            'padding': ('FLOAT', {'default':.35,'min':.1,'max':1.,'step':.05}),
        }, 'optional': {
            'plan': ('RPG_FACE_PLAN', {'lazy': True}),
            'model': ('MODEL', {'lazy': True}),
            'vae': ('VAE', {'lazy': True}),
            **{f'{k}_{s}': ('CONDITIONING', {'lazy': True}) for s in SLOTS for k in ('positive','negative')},
        }}
    RETURN_TYPES = ('IMAGE','STRING')
    RETURN_NAMES = ('image','report')
    FUNCTION = 'detail'
    CATEGORY = 'RPG Illustration/Detailers'
    DESCRIPTION = 'Experimental sequential crop sampling. Explicitly approve reviewed slots; preserves pixels outside the prepared alpha. Disabled passes input through.'

    def selected(self, enabled, denoise, kw):
        return [s for s in SLOTS if enabled and denoise>0 and kw.get(f'approve_{s}',False)]

    def check_lazy_status(self, enabled, denoise, **kw):
        selected=self.selected(enabled,denoise,kw)
        if not selected:
            return []
        plan=kw.get('plan')
        if plan is None:
            return ['plan'] if 'plan' in kw else []
        selected=[s for s in selected if s in plan.get('slots',{})]
        names=['model','vae']+[f'{k}_{s}' for s in selected for k in ('positive','negative')] if selected else []
        return [k for k in names if k in kw and kw[k] is None]

    def detail(self, image, enabled, detail_seed, steps, cfg, denoise, target_size, padding, **kw):
        import torch
        selected=self.selected(enabled,denoise,kw)
        if not selected:
            return image,json.dumps({'status':'disabled_or_no_approval','retouches':[]})
        plan=kw.get('plan')
        if plan is None:
            raise ValueError('Connect Face Mask Builder plan.')
        rows=[{'slot':s,'status':'no_approved_region'} for s in selected if s not in plan.get('slots',{})]
        selected=[s for s in selected if s in plan.get('slots',{})]
        if not selected:
            return image,json.dumps({'status':'no_eligible_regions','retouches':rows})
        if plan.get('image_digest') != image_digest(image):
            raise ValueError('Face plan is stale or belongs to a different source image.')
        h,w=image.shape[1:3]
        model,vae=kw.get('model'),kw.get('vae')
        if model is None or vae is None:
            raise ValueError('Connect base model and VAE.')
        for s in selected:
            for k in ('positive','negative'):
                if kw.get(f'{k}_{s}') is None:
                    raise ValueError('Connect raw slot conditioning: '+k+'_'+s)
            a=plan['slots'][s]['alpha']
            if tuple(a.shape)!=(h,w) or not torch.isfinite(a).all() or a.min()<0 or a.max()>1:
                raise ValueError('Invalid retouch alpha.')
        # All crops reference the unmodified base; no prior face can influence
        # another through its context crop. Sampling is strictly sequential.
        out=image.clone()
        for s in selected:
            start=time.perf_counter()
            entry=plan['slots'][s]
            x1,y1,x2,y2=crop_bounds(entry['box'],h,w,padding)
            a=entry['alpha'][y1:y2,x1:x2]
            source=image[:,y1:y2,x1:x2,:]
            local_seed=(detail_seed+SLOTS.index(s)) & 0xffffffffffffffff
            patch=sample_patch(source,a,model,vae,kw['positive_'+s],kw['negative_'+s],
                               local_seed,steps,cfg,denoise,target_size)
            # Update only this alpha; do not overwrite previous slots in overlapping context crops.
            out[:,y1:y2,x1:x2,:]=composite(out[:,y1:y2,x1:x2,:],patch,a)
            rows.append({'slot':s,'status':'sampled','crop':[x1,y1,x2,y2],'seed':local_seed,
                         'editable_pixels':int((a>0).sum()),'seconds':round(time.perf_counter()-start,3)})
            del patch
        report={'status':'completed','retouches':rows,'steps':steps,'cfg':cfg,'denoise':denoise,
                'target_size':target_size,'padding':padding,'sampler':'dpmpp_2m','scheduler':'karras',
                'note':'Timing is local wall time, not measured VRAM. Verify identity, expression and masks visually.'}
        return out,json.dumps(report,indent=2)
