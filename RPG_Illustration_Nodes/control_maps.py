"""Optional, local ControlNet preprocessing; no aux imports at registration."""
from .scene import SLOTS

KINDS = ('scribble', 'lineart', 'openpose', 'depth')
PRESETS = {
    'Custom': {},
    'Scribble Only': {'scribble': (1., 0., .85)},
    'Depth Only': {'depth': (1., 0., 1.)},
    'Scribble + Lineart': {'scribble': (1., 0., .85), 'lineart': (.30, 0., .85)},
    'Depth + Lineart': {'depth': (1., 0., 1.), 'lineart': (.30, 0., .85)},
    'Disabled': {},
}
BBOX = ['yolo_nas_m_fp16.onnx', 'yolox_l.onnx', 'yolo_nas_l_fp16.onnx',
        'yolo_nas_s_fp16.onnx', 'yolox_l.torchscript.pt', 'None']
POSE = ['dw-ll_ucoco_384.onnx', 'dw-ll_ucoco_384_bs5.torchscript.pt', 'dw-ll_ucoco.onnx']
DEPTH = ['depth_anything_v2_vitb.pth', 'depth_anything_v2_vitl.pth',
         'depth_anything_v2_vits.pth', 'depth_anything_v2_vitg.pth']


def preset_config(preset, kind):
    if preset not in PRESETS or kind not in KINDS:
        raise ValueError('Unknown RPG ControlNet preset or kind.')
    if preset == 'Custom':
        return {'preset': preset, 'kind': kind, 'custom': True}
    values = PRESETS[preset].get(kind)
    strength, start, end = values or (0., 0., 1.)
    return dict(preset=preset, kind=kind, custom=False, enabled=values is not None,
                strength=strength, start_percent=start, end_percent=end)


def effective_config(enabled, strength, start_percent, end_percent, preset=None):
    if preset and not preset.get('custom', True):
        return tuple(preset[key] for key in ('enabled', 'strength', 'start_percent', 'end_percent'))
    return enabled, strength, start_percent, end_percent


class RPGControlPreset:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'preset': (list(PRESETS), {'default': 'Custom'})}}
    RETURN_TYPES = ('RPG_CONTROL_CONFIG',) * 4
    RETURN_NAMES = KINDS
    FUNCTION = 'select'
    CATEGORY = 'RPG Illustration/ControlNet'
    DESCRIPTION = 'Custom preserves stage switches and strengths. Other presets override them; models and maps remain independently selected.'
    def select(self, preset):
        return tuple(preset_config(preset, kind) for kind in KINDS)


def _aux(name, image, **kwargs):
    # Resolve at execution, after all ComfyUI custom nodes are registered.
    from nodes import NODE_CLASS_MAPPINGS
    cls = NODE_CLASS_MAPPINGS.get(name)
    if cls is None:
        raise RuntimeError(f'RPG Control Map: {name} unavailable. Install/update comfyui_controlnet_aux or use a manual map.')
    obj = cls()
    result = getattr(obj, obj.FUNCTION)(image=image, **kwargs)
    if isinstance(result, dict):
        result = result.get('result')
    if not isinstance(result, (tuple, list)) or not result:
        raise RuntimeError(f'RPG Control Map: unexpected result from {name}.')
    return result[0]


def validate_image(image):
    import torch
    if (not isinstance(image, torch.Tensor) or image.ndim != 4 or
            image.shape[0] != 1 or image.shape[-1] != 3 or
            min(image.shape[1:3]) < 1 or not torch.isfinite(image).all().item()):
        raise ValueError('RPG Control Map: expected one finite RGB image (BHWC).')
    return image


def isolate(sketch, mask):
    """Keep the original canvas and visible silhouette; white outside the mask."""
    import torch
    import torch.nn.functional as F
    sketch = validate_image(sketch)
    if not isinstance(mask, torch.Tensor):
        raise ValueError('RPG Control Map: missing regional mask.')
    if mask.ndim == 2:
        mask = mask.unsqueeze(0)
    if mask.ndim != 3 or mask.shape[0] != 1 or min(mask.shape[1:]) < 1:
        raise ValueError('RPG Control Map: expected a single HW/BHW mask.')
    h, w = sketch.shape[1:3]
    mh, mw = mask.shape[1:]
    if abs((mw / mh) / (w / h) - 1.) > .01:
        raise ValueError('RPG Control Map: mask and sketch aspect ratios differ; align masks before regional DWPose.')
    mask = mask.to(device=sketch.device, dtype=sketch.dtype)
    if not torch.isfinite(mask).all().item() or mask.max().item() <= 0:
        raise ValueError('RPG Control Map: empty or invalid regional mask.')
    if (mh, mw) != (h, w):
        mask = F.interpolate(mask.unsqueeze(1), (h, w), mode='bilinear', align_corners=False)[:, 0]
    return 1. - (1. - sketch) * mask.clamp(0, 1).unsqueeze(-1)


def merge_pose_maps(images):
    """R1/R3 prototype: screen blend in original coordinates, not keypoint fusion."""
    if not images:
        raise ValueError('RPG Control Map: regional OpenPose requires an active character.')
    merged = validate_image(images[0]).clamp(0, 1)
    for image in images[1:]:
        image = validate_image(image)
        if image.shape != merged.shape:
            raise ValueError('RPG Control Map: regional pose maps have different dimensions.')
        image = image.to(merged).clamp(0, 1)
        merged = 1. - (1. - merged) * (1. - image)
    return merged


class RPGControlMap:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'kind': (list(KINDS),),
            'mode': (['automatic', 'manual', 'regional'], {'default': 'automatic'}),
            'resolution': ('INT', {'default': 1024, 'min': 256, 'max': 2048, 'step': 64}),
            'lineart_method': (['realistic', 'coarse', 'anime', 'anyline'],),
            'depth_model': (DEPTH,),
            'bbox_detector': (BBOX,), 'pose_estimator': (POSE,),
            'detect_body': ('BOOLEAN', {'default': True}),
            'detect_hand': ('BOOLEAN', {'default': True}),
            'detect_face': ('BOOLEAN', {'default': True}),
            'xinsir_scaling': ('BOOLEAN', {'default': True}),
        }, 'optional': {
            'sketch': ('IMAGE', {'lazy': True}), 'manual_map': ('IMAGE', {'lazy': True}),
            'scene': ('RPG_SCENE', {'lazy': True}),
            **{f'mask_{s}': ('MASK', {'lazy': True}) for s in SLOTS},
        }}
    RETURN_TYPES = ('IMAGE',)
    RETURN_NAMES = ('control_map',)
    FUNCTION = 'prepare'
    CATEGORY = 'RPG Illustration/ControlNet'
    DESCRIPTION = 'Automatic: original sketch. Manual: pass prepared map unchanged. Regional: OpenPose only; active masks, white background, screen merge. Preview before use.'

    def check_lazy_status(self, kind, mode, **kw):
        if mode == 'manual':
            names = ['manual_map']
        elif mode == 'regional' and kind == 'openpose':
            names = ['scene', 'sketch']
            if kw.get('scene') is not None:
                names += [f'mask_{s}' for s in SLOTS if s in kw['scene']['active']]
        else:
            names = ['sketch']
        return [n for n in names if n in kw and kw[n] is None]

    def prepare(self, kind, mode, resolution, lineart_method, depth_model,
                bbox_detector, pose_estimator, detect_body, detect_hand, detect_face,
                xinsir_scaling, sketch=None, manual_map=None, scene=None, **masks):
        if mode == 'manual':
            return (validate_image(manual_map),)
        if mode not in ('automatic', 'regional') or kind not in KINDS:
            raise ValueError('RPG Control Map: invalid mode/kind.')
        if mode == 'regional' and kind != 'openpose':
            raise ValueError('RPG Control Map: regional mode is only supported for OpenPose.')
        sketch = validate_image(sketch)
        if kind == 'scribble':
            return (1. - sketch,)
        if kind == 'lineart':
            if lineart_method in ('realistic', 'coarse'):
                result = _aux('LineArtPreprocessor', sketch, resolution=resolution,
                              coarse='enable' if lineart_method == 'coarse' else 'disable')
            elif lineart_method == 'anime':
                result = _aux('AnimeLineArtPreprocessor', sketch, resolution=resolution)
            elif lineart_method == 'anyline':
                result = _aux('AnyLineArtPreprocessor_aux', sketch, resolution=resolution)
            else:
                raise ValueError('Unknown lineart method.')
            return (validate_image(result),)
        if kind == 'depth':
            return (validate_image(_aux('DepthAnythingV2Preprocessor', sketch,
                                        resolution=resolution, ckpt_name=depth_model)),)
        flag = lambda v: 'enable' if v else 'disable'
        def pose(image):
            return validate_image(_aux('DWPreprocessor', image, resolution=resolution,
                bbox_detector=bbox_detector, pose_estimator=pose_estimator,
                detect_body=flag(detect_body), detect_hand=flag(detect_hand),
                detect_face=flag(detect_face), scale_stick_for_xinsr_cn=flag(xinsir_scaling)))
        if mode == 'automatic':
            return (pose(sketch),)
        if scene is None or not scene.get('active'):
            raise ValueError('RPG Control Map: regional OpenPose needs active character slots and masks.')
        images = [pose(isolate(sketch, masks.get(f'mask_{s}')))
                  for s in SLOTS if s in scene['active']]
        return (merge_pose_maps(images),)
