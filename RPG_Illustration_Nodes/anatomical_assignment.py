"""AA1: conservative DWPose body-to-slot association. No sampling or identity inference.

The hand detector can opt in to retaining body keypoints from its *same* DWPose
invocation. Person indices are only meaningful inside that invocation.
"""
import hashlib
import json
import math

from .scene import SLOTS
from .face_regions import align_mask
from .face_detail import image_digest


def _frame(payload, height, width):
    """Require the same bottom/right-padded coordinate frame as Hand Detector."""
    if isinstance(payload, (list, tuple)):
        if len(payload) != 1:
            raise ValueError('AA1: expected one DWPose frame.')
        payload = payload[0]
    if not isinstance(payload, dict) or not isinstance(payload.get('people'), list):
        raise ValueError('AA1: invalid DWPose pose payload.')
    expected = (math.ceil(width / 64) * 64, math.ceil(height / 64) * 64)
    if (payload.get('canvas_width'), payload.get('canvas_height')) != expected:
        raise ValueError('AA1: pose canvas differs from padded source image.')
    return payload['people']


def _body_points(person, height, width):
    """OpenPose COCO-18 / BODY-25 triples; no inferred or extrapolated joints."""
    raw = person.get('pose_keypoints_2d')
    if raw is None or raw == []:
        return {}, 'no_body_keypoints'
    if not isinstance(raw, list) or len(raw) not in (18 * 3, 25 * 3):
        return {}, 'unsupported_body_schema'
    joints = {}
    for i in range(len(raw) // 3):
        x, y, confidence = raw[3 * i:3 * i + 3]
        if (any(type(v) not in (int, float) or not math.isfinite(v)
                for v in (x, y, confidence))):
            return {}, 'invalid_body_points'
        if confidence >= .5 and 0 <= x < width and 0 <= y < height:
            joints[i] = (float(x), float(y))
    return joints, 'ok' if joints else 'no_valid_body_points'


def _head(joints, count):
    if 0 in joints:  # COCO / BODY-25 nose
        return joints[0]
    eyes = [joints[k] for k in ((14, 15, 16, 17) if count == 18 else (15, 16, 17, 18)) if k in joints]
    if not eyes:
        return None
    return (sum(p[0] for p in eyes) / len(eyes),
            sum(p[1] for p in eyes) / len(eyes))


def _torso(joints, count):
    # COCO-18 vs BODY-25 index maps; do not include elbow/wrist crossings.
    ids = (1, 2, 5, 8, 11) if count == 18 else (1, 2, 5, 8, 9, 12)
    return [joints[k] for k in ids if k in joints]


def _nearby_face(head, faces):
    if head is None:
        return None, 'no_head_points'
    candidates = []
    for i, face in enumerate(faces):
        x, y, X, Y = face['box']
        radius = max(X - x, Y - y) * .85
        distance = math.dist(head, ((x + X) / 2, (y + Y) / 2))
        if radius > 0 and distance <= radius:
            candidates.append(i)
    if len(candidates) > 1:
        return None, 'ambiguous_head_faces'
    if not candidates:
        return None, 'no_nearby_face'
    return candidates[0], 'head_to_face'


def assign_bodies(people, faces, hands, masks, active, height, width,
                  min_body_overlap=.75, min_margin=.30):
    """Produce a conservative, unique person -> slot map without changing regions.

    A unique head/face match can establish a slot. Otherwise >=2 actual torso
    joints must strongly support one regional mask, with a separation margin.
    Conflicting face/mask evidence abstains. Ambiguous face or body links abstain.
    """
    if any(not isinstance(p, dict) for p in people):
        raise ValueError('AA1: invalid DWPose person.')
    candidates = []
    for index, person in enumerate(people):
        raw = person.get('pose_keypoints_2d')
        count = len(raw) // 3 if isinstance(raw, list) else 0
        joints, validity = _body_points(person, height, width)
        face_index, face_reason = _nearby_face(_head(joints, count), faces)
        torso = _torso(joints, count)
        scores = {
            s: round(sum(float(masks[s][int(y), int(x)]) for x, y in torso) / len(torso), 4)
            for s in active if s in masks and torso
        }
        ranked = sorted(scores, key=lambda s: (-scores[s], SLOTS.index(s)))
        best = ranked[0] if ranked else None
        second = scores[ranked[1]] if len(ranked) > 1 else 0.0
        mask_strong = (len(torso) >= 2 and best is not None
                       and scores[best] >= min_body_overlap
                       and scores[best] > second and scores[best] - second >= min_margin)
        face_slot = faces[face_index].get('slot') if face_index is not None else None
        slot, reason = None, validity if validity != 'ok' else face_reason
        if face_reason == 'ambiguous_head_faces':
            reason = face_reason
        elif face_slot in active:
            # Contradictory torso evidence must not override a face silently.
            if mask_strong and best != face_slot:
                reason = 'conflicting_face_and_body_masks'
            else:
                slot = face_slot
                reason = 'face_and_body_mask' if mask_strong else 'unique_head_face'
        elif mask_strong:
            slot, reason = best, 'strong_body_mask'
        candidates.append({
            'person': index, 'slot': slot, 'status': 'assigned' if slot else 'unassigned',
            'reason': reason, 'face_index': face_index, 'face_slot': face_slot,
            'torso_points': len(torso), 'body_mask_scores': scores,
            'hand_candidate_ids': [r['id'] for r in hands if r.get('person') == index],
        })
    # Face cannot identify two separate pose bodies. Abstain for both.
    matched = {}
    for row in candidates:
        if row['face_index'] is not None:
            matched.setdefault(row['face_index'], []).append(row)
    for group in matched.values():
        if len(group) > 1:
            for row in group:
                row.update(slot=None, status='unassigned', reason='multiple_bodies_for_face')
    # One body per active slot. Never resolve a tie by order or index.
    matched = {}
    for row in candidates:
        if row['slot'] is not None:
            matched.setdefault(row['slot'], []).append(row)
    for group in matched.values():
        if len(group) > 1:
            for row in group:
                row.update(slot=None, status='unassigned', reason='multiple_bodies_for_slot')
    return candidates


class RPGAnatomicalAssignment:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'enabled': ('BOOLEAN', {'default': False}),
            'min_body_overlap': ('FLOAT', {'default': .75, 'min': .5, 'max': 1., 'step': .05}),
            'min_margin': ('FLOAT', {'default': .30, 'min': .0, 'max': 1., 'step': .05}),
        }, 'optional': {
            'image': ('IMAGE', {'lazy': True}),
            'face_regions': ('RPG_FACE_REGIONS', {'lazy': True}),
            'hand_regions': ('RPG_HAND_REGIONS', {'lazy': True}),
            **{f'mask_{s}': ('MASK', {'lazy': True}) for s in SLOTS},
        }}
    RETURN_TYPES = ('RPG_ANATOMICAL_ASSIGNMENT', 'STRING')
    RETURN_NAMES = ('assignment', 'report')
    FUNCTION = 'assign'
    CATEGORY = 'RPG Illustration/Detailers'
    DESCRIPTION = ('AA1 diagnosis only: match DWPose bodies to A-F. Requires Hand Detector '
                   'automatic mode and body_for_assignment enabled. Never changes retouch plans.')

    def check_lazy_status(self, enabled, **kw):
        if not enabled:
            return []
        names = ['hand_regions', 'face_regions', 'image']
        r = kw.get('hand_regions')
        if isinstance(r, dict) and r.get('pose_keypoints') is not None:
            names += [f'mask_{s}' for s in r.get('active', [])
                      if r.get('mask_digests', {}).get(s) is not None]
        return [name for name in names if name in kw and kw[name] is None]

    def assign(self, enabled, min_body_overlap=.75, min_margin=.30,
               image=None, face_regions=None, hand_regions=None, **kw):
        if not enabled:
            result = {'status': 'disabled', 'bodies': []}
            return result, json.dumps(result)
        if not isinstance(hand_regions, dict) or not isinstance(face_regions, dict):
            raise ValueError('AA1: connect both Face and Hand Detector regions.')
        if (hand_regions.get('status') != 'review_required'
                or face_regions.get('status') != 'review_required'):
            result = {'status': 'detectors_inactive', 'bodies': []}
            return result, json.dumps(result)
        digest = image_digest(image)
        height, width = image.shape[1:3]
        if any((r.get('width'), r.get('height'), r.get('image_digest'))
               != (width, height, digest) for r in (hand_regions, face_regions)):
            raise ValueError('AA1: face, hand and image sources must be identical.')
        active = [s for s in SLOTS if s in hand_regions.get('active', [])]
        if active != [s for s in SLOTS if s in face_regions.get('active', [])]:
            raise ValueError('AA1: face and hand slots differ.')
        if hand_regions.get('source') != 'dwpose':
            result = {'status': 'automatic_mode_required', 'bodies': [], 'active': active}
            return result, json.dumps(result, indent=2)
        payload = hand_regions.get('pose_keypoints')
        if payload is None:
            result = {'status': 'body_pose_not_enabled', 'bodies': [], 'active': active,
                      'action': 'Enable body_for_assignment on RPG Regional Hand Detector.'}
            return result, json.dumps(result, indent=2)
        people = _frame(payload, height, width)
        masks = {}
        expected = hand_regions.get('mask_digests') or {}
        if expected != (face_regions.get('mask_digests') or {}):
            raise ValueError('AA1: face and hand regional masks do not match.')
        for slot in active:
            if slot in expected:
                mask = align_mask(kw.get('mask_' + slot), height, width)
                actual = hashlib.sha256(mask.contiguous().numpy().tobytes()).hexdigest()
                if actual != expected[slot]:
                    raise ValueError('AA1: regional mask differs from detector for ' + slot)
                masks[slot] = mask
        bodies = assign_bodies(people, face_regions['regions'], hand_regions['regions'],
                              masks, active, height, width,
                              min_body_overlap, min_margin)
        result = {
            'status': 'review_required', 'active': active,
            'image_digest': digest, 'width': width, 'height': height,
            'bodies': bodies,
            'assigned_count': sum(r['status'] == 'assigned' for r in bodies),
            'unassigned_count': sum(r['status'] != 'assigned' for r in bodies),
            'note': ('AA1 only: body-to-slot evidence; hand IDs are observations, '
                     'not hand ownership. No face/hand region is reassigned, '
                     'no inferred joints and no automatic detailer approval.'),
        }
        # The report deliberately omits raw keypoints and image digests.
        report = {k: v for k, v in result.items() if k != 'image_digest'}
        return result, json.dumps(report, ensure_ascii=False, indent=2)
