"""Optional CPU face detection for generic illustrated characters; spatial matching, not recognition."""
import json
import hashlib
import math
from pathlib import Path
from .scene import SLOTS

DEFAULT_MODEL = 'face_detection_yunet_2023mar.onnx'
NO_MODEL = '(None)'


def face_model_directory():
    from folder_paths import models_dir
    return (Path(models_dir) / 'face_detection').resolve()


def face_model_directories():
    """Use configured ComfyUI category paths, with the native directory as fallback."""
    import folder_paths
    native = face_model_directory()
    # ComfyUI loads extra_model_paths before custom nodes; preserve configured priority.
    if hasattr(folder_paths, 'add_model_folder_path'):
        folder_paths.add_model_folder_path('face_detection', str(native))
    try:
        configured = folder_paths.get_folder_paths('face_detection')
    except (KeyError, AttributeError):
        configured = []
    return list(dict.fromkeys([*(Path(p).resolve() for p in configured), native]))


def face_model_choices():
    """List local ONNX basenames from configured model roots."""
    names = set()
    for directory in face_model_directories():
        if directory.is_dir():
            names.update(p.name for p in directory.iterdir()
                         if p.is_file() and p.suffix.lower() == '.onnx'
                         and p.resolve().parent == directory)
    return [NO_MODEL, *sorted(names, key=lambda n: (n.casefold(), n))]


def resolve_face_model(model_name):
    if Path(model_name).name != model_name or '/' in model_name or chr(92) in model_name or not model_name.lower().endswith('.onnx'):
        raise ValueError('Select a local ONNX filename, not a path or URL.')
    for directory in face_model_directories():
        model = (directory / model_name).resolve()
        if model.parent == directory and model.is_file():
            return model
    raise FileNotFoundError(f'Cannot find {model_name}. Configure face_detection in extra_model_paths.yaml or use the native models/face_detection directory. No automatic download.')


def align_mask(mask, height, width):
    import torch
    import torch.nn.functional as F
    if not isinstance(mask, torch.Tensor):
        raise ValueError('Missing regional mask.')
    mask = mask.detach().to(device='cpu', dtype=torch.float32)
    if mask.ndim == 2:
        mask = mask.unsqueeze(0)
    if mask.ndim != 3 or mask.shape[0] != 1 or min(mask.shape[1:]) < 1:
        raise ValueError('Expected one HW/BHW mask.')
    if not torch.isfinite(mask).all() or mask.max() <= 0:
        raise ValueError('Empty or invalid regional mask.')
    # Same full-canvas stretch as the regional conditioning; never crop or shift.
    aligned = F.interpolate(mask[:, None], size=(height, width),
                            mode='bilinear', align_corners=False)[0, 0].clamp(0, 1)
    if aligned.max() <= 0:
        raise ValueError('Mask empty after resize.')
    return aligned


def associate(boxes, masks, active, minimum=.50, margin=.15):
    """boxes: integer xyxy in original image coordinates; masks aligned to image."""
    active = tuple(s for s in SLOTS if s in active)
    result = []
    for box in boxes:
        x1, y1, x2, y2 = box['box']
        scores = {s: float(masks[s][y1:y2, x1:x2].mean()) for s in active if s in masks}
        slot, reason = None, 'no_match'
        if len(active) == 1 and not masks:
            if len(boxes) == 1:
                slot, reason = active[0], 'solo'
            else:
                reason = 'ambiguous_solo'
        elif scores:
            ranked = sorted(scores, key=scores.get, reverse=True)
            best = ranked[0]
            second = scores[ranked[1]] if len(ranked) > 1 else 0.
            if scores[best] >= minimum and scores[best] - second >= margin and scores[best] > second:
                slot, reason = best, 'mask_overlap'
            elif scores[best] >= minimum:
                reason = 'ambiguous_overlap'
        result.append(dict(box, slot=slot, reason=reason,
                           overlaps={s: round(v, 4) for s, v in scores.items()}))
    # Do not silently decide between multiple detected faces in one region.
    for s in active:
        matched = [r for r in result if r['slot'] == s]
        if len(matched) > 1:
            for r in matched:
                r['slot'], r['reason'] = None, 'multiple_faces_for_slot'
    return result


def detect_boxes(image, model_name, confidence, max_side):
    if model_name == NO_MODEL:
        raise ValueError('RPG Face Detector: select a local YuNet ONNX model from models/face_detection.')
    model = resolve_face_model(model_name)
    import cv2
    if not hasattr(cv2, 'FaceDetectorYN'):
        raise RuntimeError('OpenCV FaceDetectorYN is unavailable; use a compatible OpenCV build.')
    h, w = image.shape[1:3]
    ratio = min(1., max_side / max(h, w))
    rw, rh = max(1, round(w * ratio)), max(1, round(h * ratio))
    rgb = (image[0].detach().cpu().clamp(0, 1).mul(255).round().byte().numpy())
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    if (rw, rh) != (w, h):
        bgr = cv2.resize(bgr, (rw, rh), interpolation=cv2.INTER_AREA)
    detector = cv2.FaceDetectorYN.create(str(model), '', (rw, rh), confidence, .3, 5000,
                                       cv2.dnn.DNN_BACKEND_OPENCV, cv2.dnn.DNN_TARGET_CPU)
    _, faces = detector.detect(bgr)
    boxes = []
    for row in ([] if faces is None else faces):
        if len(row) != 15 or not all(math.isfinite(float(v)) for v in row):
            continue
        x, y, bw, bh = map(float, row[:4])
        score = float(row[14])
        if score < confidence or bw <= 0 or bh <= 0:
            continue
        box = [max(0, min(w, math.floor(x*w/rw))), max(0, min(h, math.floor(y*h/rh))),
               max(0, min(w, math.ceil((x+bw)*w/rw))), max(0, min(h, math.ceil((y+bh)*h/rh)))]
        if box[2]-box[0] >= 2 and box[3]-box[1] >= 2:
            boxes.append({'box': box, 'confidence': round(score, 4)})
    return sorted(boxes, key=lambda b: (b['box'][0], b['box'][1]))


def draw_preview(image, regions):
    import numpy as np
    import torch
    from PIL import Image, ImageDraw
    canvas = Image.fromarray(image[0].detach().cpu().clamp(0, 1).mul(255).round().byte().numpy())
    draw = ImageDraw.Draw(canvas)
    for r in regions:
        x1, y1, x2, y2 = r['box']
        color = '#3bea87' if r['slot'] else '#ffae35'
        draw.rectangle((x1, y1, x2-1, y2-1), outline=color, width=3)
        label = f"{r['slot'].upper() if r['slot'] else '?'} {r['confidence']:.2f}"
        draw.text((x1+2, max(0, y1-13)), label, fill=color, stroke_width=1, stroke_fill='black')
    return torch.from_numpy(np.array(canvas).copy()).float().div(255).unsqueeze(0)


class RPGRegionalFaceDetector:
    @classmethod
    def INPUT_TYPES(cls):
        choices = face_model_choices()
        return {'required': {
            'enabled': ('BOOLEAN', {'default': False}),
            'model_name': (choices, {'default': DEFAULT_MODEL if DEFAULT_MODEL in choices else NO_MODEL}),
            'confidence': ('FLOAT', {'default': .65, 'min': .05, 'max': .99, 'step': .05}),
            'min_overlap': ('FLOAT', {'default': .50, 'min': .05, 'max': 1., 'step': .05}),
            'min_margin': ('FLOAT', {'default': .15, 'min': 0., 'max': 1., 'step': .05}),
            'max_side': ('INT', {'default': 2048, 'min': 256, 'max': 2048, 'step': 64}),
            'solo_use_mask': ('BOOLEAN', {'default': False}),
        }, 'optional': {
            'image': ('IMAGE', {'lazy': True}), 'scene': ('RPG_SCENE', {'lazy': True}),
            **{f'mask_{s}': ('MASK', {'lazy': True}) for s in SLOTS},
        }}
    RETURN_TYPES = ('IMAGE', 'RPG_FACE_REGIONS', 'STRING')
    RETURN_NAMES = ('preview', 'regions', 'report')
    FUNCTION = 'detect'
    CATEGORY = 'RPG Illustration/Detailers'
    DESCRIPTION = 'Experimental CPU YuNet detection and spatial mask association. Preview only; does not edit the illustration.'

    def check_lazy_status(self, enabled, solo_use_mask=False, **kw):
        if not enabled:
            return []
        if kw.get('scene') is None:
            return ['scene'] if 'scene' in kw else []
        active = [s for s in SLOTS if s in kw['scene']['active']]
        if not active:
            return []
        names = ['image']
        if len(active) > 1 or solo_use_mask:
            names += [f'mask_{s}' for s in active]
        return [k for k in names if k in kw and kw[k] is None]

    def detect(self, enabled, model_name, confidence, min_overlap, min_margin,
               max_side, solo_use_mask=False, image=None, scene=None, **kw):
        import torch
        if not enabled or (scene is not None and not scene['active']):
            reason = 'disabled' if not enabled else 'no_active_slots'
            data = {'status': reason, 'regions': [], 'missing_slots': []}
            return torch.zeros(1, 64, 64, 3), data, json.dumps(data)
        if scene is None:
            raise ValueError('RPG Face Detector: connect scene.')
        if (not isinstance(image, torch.Tensor) or image.ndim != 4 or
                image.shape[0] != 1 or image.shape[-1] != 3 or min(image.shape[1:3]) < 1 or
                not torch.isfinite(image).all()):
            raise ValueError('RPG Face Detector: connect one finite RGB image (BHWC).')
        active = [s for s in SLOTS if s in scene['active']]
        h, w = image.shape[1:3]
        masks, warnings = {}, []
        if len(active) > 1 or solo_use_mask:
            for s in active:
                mask = kw.get(f'mask_{s}')
                masks[s] = align_mask(mask, h, w)
                if abs((mask.shape[-1]/mask.shape[-2])/(w/h)-1.) > .01:
                    warnings.append(f'Mask {s.upper()} aspect ratio differs; stretched to full render canvas. Verify alignment.')
        boxes = detect_boxes(image, model_name, confidence, max_side)
        regions = associate(boxes, masks, active, min_overlap, min_margin)
        data = {'status': 'review_required', 'width': w, 'height': h, 'active': active,
                'regions': regions, 'missing_slots': [s for s in active if not any(r['slot']==s for r in regions)],
                'warnings': warnings, 'detector': 'YuNet CPU'}
        data['solo_use_mask'] = solo_use_mask
        report = json.dumps(data, ensure_ascii=False, indent=2)
        data['image_digest'] = hashlib.sha256(image.detach().cpu().float().contiguous().numpy().tobytes()).hexdigest()
        data['mask_digests'] = {s: hashlib.sha256(m.contiguous().numpy().tobytes()).hexdigest() for s,m in masks.items()}
        print(f'[RPG Face Detector] boxes={len(boxes)}, assigned={sum(r["slot"] is not None for r in regions)}; review preview.')
        return draw_preview(image, regions), data, report
