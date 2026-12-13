"""Allowlisted submitted API-prompt snapshot; no execution or image data."""
from .control_maps import KINDS, effective_config, preset_config

FIELDS = {
    'CheckpointLoaderSimple': ('ckpt_name',),
    'KSampler': ('seed', 'steps', 'cfg', 'sampler_name', 'scheduler', 'denoise', 'latent_image', 'model', 'positive', 'negative'),
    'KSamplerAdvanced': ('noise_seed', 'steps', 'cfg', 'sampler_name', 'scheduler', 'start_at_step', 'end_at_step', 'add_noise', 'return_with_leftover_noise'),
    'EmptyLatentImage': ('width', 'height', 'batch_size'),
    'RPGCharacterConditioning': ('lora_name', 'strength_model', 'strength_clip', 'additional_negative'),
    'RPGRegionalConditioning': ('mask_strength', 'solo_use_mask', *('mask_' + s for s in 'abcdef')),
    'RPGOptionalControlNet': ('enabled', 'control_net_name', 'strength', 'start_percent', 'end_percent', 'image', 'preset'),
    'RPGControlNetSwitch': ('enabled', 'base_positive', 'controlled_positive'),
    'ControlNetApplyAdvanced': ('control_net', 'image', 'strength', 'start_percent', 'end_percent'),
    'ControlNetLoader': ('control_net_name',),
    'RPGControlMap': ('kind', 'mode', 'resolution', 'lineart_method', 'depth_model', 'bbox_detector', 'pose_estimator', 'detect_body', 'detect_hand', 'detect_face', 'xinsir_scaling', 'sketch', 'manual_map', *('mask_' + s for s in 'abcdef')),
    'RPGControlPreset': ('preset',),
    'RPGRegionalFaceDetector': ('enabled','model_name','confidence','min_overlap','min_margin','max_side','solo_use_mask'),
    'RPGRegionalFaceMaskBuilder': ('enabled','edge_guard','neighbor_guard','feather','min_coverage','filter_components'),
    'RPGRegionalFaceDetailer': ('enabled', *('approve_'+s for s in 'abcdef'), 'detail_seed','steps','cfg','denoise','target_size','padding'),
    'LoadImage': ('image',),
    'SaveImage': ('filename_prefix',),
    'RPGSplitSceneInputs': tuple('enable_' + s for s in 'abcdef') + ('enable_sketch',),
}

def snapshot_graph(prompt):
    if not isinstance(prompt, dict):
        return {'status': 'API prompt unavailable'}
    nodes = {str(k): v for k, v in prompt.items() if isinstance(v, dict)}
    def is_link(value):
        return isinstance(value, list) and len(value) == 2 and str(value[0]) in nodes and isinstance(value[1], int)
    def describe(value, depth=0):
        if is_link(value):
            node_id, slot = str(value[0]), value[1]
            node = nodes[node_id]
            kind = node.get('class_type', '')
            src = node.get('inputs', {})
            # Resolve only known scalar primitive types, never execute a node.
            if depth < 8 and kind == 'Primitive boolean [Crystools]' and 'boolean' in src:
                return describe(src['boolean'], depth + 1)
            if kind == 'LoadImage' and isinstance(src.get('image'), str):
                return {'node': node_id, 'output': slot, 'type': kind, 'image': src['image']}
            return {'node': node_id, 'output': slot, 'type': kind}
        if value is None or isinstance(value, (str, bool, int, float)):
            return value
        return '[non-scalar omitted]'
    rows = []
    for nid, node in nodes.items():
        kind = node.get('class_type')
        if kind not in FIELDS:
            continue
        inputs = node.get('inputs', {})
        row = {'node': nid, 'type': kind, 'inputs': {key: describe(inputs[key]) for key in FIELDS[kind] if key in inputs}}
        title = node.get('_meta', {}).get('title')
        if isinstance(title, str):
            row['title'] = title
        if kind == 'RPGOptionalControlNet':
            config = None
            p = inputs.get('preset')
            if is_link(p) and nodes[str(p[0])].get('class_type') == 'RPGControlPreset' and 0 <= p[1] < len(KINDS):
                try:
                    config = preset_config(nodes[str(p[0])]['inputs']['preset'], KINDS[p[1]])
                except (KeyError, ValueError, TypeError):
                    pass
            if 'preset' not in inputs or config is not None:
                e, s, a, b = effective_config(*(row['inputs'].get(k) for k in ('enabled', 'strength', 'start_percent', 'end_percent')), preset=config)
                row['effective_submitted'] = dict(enabled=e, strength=s, start_percent=a, end_percent=b)
                if config:
                    row['preset'] = config['preset']
                    row['kind'] = config['kind']
            else:
                row['effective_submitted'] = 'unresolved preset connection'
        rows.append(row)
    return {'status': 'Submitted API prompt only; cached, bypassed or unexecuted nodes are possible. Linked nonprimitive values are references, not measured values. Actual ControlNet applications appear in the ComfyUI console.', 'nodes': rows}
