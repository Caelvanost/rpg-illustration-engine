"""Compose native ComfyUI hook conditionings without evaluating disabled branches."""
from .scene import SLOTS
from .control_maps import effective_config

NONE = '(None)'

class RPGCharacterConditioning:
    @classmethod
    def INPUT_TYPES(cls):
        import folder_paths
        return {'required': {
            'clip': ('CLIP',), 'positive': ('STRING', {'forceInput': True}),
            'negative': ('STRING', {'forceInput': True}),
            'lora_name': ([NONE] + folder_paths.get_filename_list('loras'),),
            'strength_model': ('FLOAT', {'default': .85, 'min': 0., 'max': 2., 'step': .05}),
            'strength_clip': ('FLOAT', {'default': .85, 'min': 0., 'max': 2., 'step': .05}),
            'additional_negative': ('STRING', {'default': '', 'multiline': True}),
        }}
    RETURN_TYPES = ('CONDITIONING', 'CONDITIONING')
    RETURN_NAMES = ('positive', 'negative')
    FUNCTION = 'encode'
    CATEGORY = 'RPG Illustration'

    def encode(self, clip, positive, negative, lora_name, strength_model, strength_clip, additional_negative):
        from nodes import CLIPTextEncode
        from comfy_extras.nodes_hooks import CreateHookLora, SetClipHooks
        if not positive.strip():
            raise ValueError('RPG Character Conditioning: active character has empty positive prompt.')
        if lora_name != NONE and (strength_model or strength_clip):
            hooks, = CreateHookLora().create_hook(lora_name=lora_name, strength_model=strength_model, strength_clip=strength_clip)
            clip, = SetClipHooks().apply_hooks(clip=clip, apply_to_conds=True, schedule_clip=False, hooks=hooks)
        neg = ', '.join(x.strip() for x in (negative, additional_negative) if x.strip())
        return (CLIPTextEncode().encode(clip=clip, text=positive)[0], CLIPTextEncode().encode(clip=clip, text=neg)[0])


class RPGHandAnatomyConditioning:
    @classmethod
    def INPUT_TYPES(cls):
        import folder_paths
        return {'required': {
            'clip': ('CLIP',), 'positive': ('STRING', {'forceInput': True}),
            'negative': ('STRING', {'forceInput': True}),
            'lora_name': ([NONE] + folder_paths.get_filename_list('loras'),),
            'strength_model': ('FLOAT', {'default': .85, 'min': 0., 'max': 2., 'step': .05}),
            'strength_clip': ('FLOAT', {'default': .85, 'min': 0., 'max': 2., 'step': .05}),
            'additional_negative': ('STRING', {'default': '', 'multiline': True}),
            'hand_positive': ('STRING', {'default': 'anatomically correct hand, natural finger proportions, coherent knuckles and joints, natural wrist, preserve hand pose', 'multiline': True}),
            'hand_negative': ('STRING', {'default': 'extra fingers, missing fingers, fused fingers, malformed fingers, distorted hand, broken wrist, duplicated hand', 'multiline': True}),
        }}
    RETURN_TYPES = ('CONDITIONING', 'CONDITIONING')
    RETURN_NAMES = ('positive', 'negative')
    FUNCTION = 'encode'
    CATEGORY = 'RPG Illustration'

    def encode(self, clip, positive, negative, lora_name, strength_model, strength_clip, additional_negative, hand_positive, hand_negative):
        from nodes import CLIPTextEncode
        from comfy_extras.nodes_hooks import CreateHookLora, SetClipHooks
        if not positive.strip():
            raise ValueError('RPG Character Conditioning: active character has empty positive prompt.')
        if lora_name != NONE and (strength_model or strength_clip):
            hooks, = CreateHookLora().create_hook(lora_name=lora_name, strength_model=strength_model, strength_clip=strength_clip)
            clip, = SetClipHooks().apply_hooks(clip=clip, apply_to_conds=True, schedule_clip=False, hooks=hooks)
        positive = ', '.join(x.strip() for x in (positive, hand_positive) if x.strip())
        neg = ', '.join(x.strip() for x in (negative, additional_negative, hand_negative) if x.strip())
        return (CLIPTextEncode().encode(clip=clip, text=positive)[0], CLIPTextEncode().encode(clip=clip, text=neg)[0])


class RPGRegionalConditioning:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'scene': ('RPG_SCENE',), 'global_positive': ('CONDITIONING', {'lazy': True}),
                             'global_negative': ('CONDITIONING', {'lazy': True}),
                             'mask_strength': ('FLOAT', {'default': 1., 'min': .01, 'max': 2., 'step': .01}),
                             'solo_use_mask': ('BOOLEAN', {'default': False})},
                'optional': {f'{kind}_{s}': (typ, {'lazy': True}) for s in SLOTS
                             for kind, typ in [('positive','CONDITIONING'),('negative','CONDITIONING'),('mask','MASK')]}}
    RETURN_TYPES = ('CONDITIONING', 'CONDITIONING')
    RETURN_NAMES = ('positive', 'negative')
    FUNCTION = 'combine'
    CATEGORY = 'RPG Illustration'

    def _needed(self, scene, solo_use_mask):
        active = tuple(s for s in SLOTS if s in scene['active'])
        masked = len(active) > 1 or (len(active) == 1 and solo_use_mask)
        names = [f'{k}_{s}' for s in active for k in ('positive','negative')]
        if masked:
            names += [f'mask_{s}' for s in active]
        if not active or masked:
            names += ['global_positive','global_negative']
        return active, masked, names

    def check_lazy_status(self, scene, solo_use_mask, **kw):
        _, _, names = self._needed(scene, solo_use_mask)
        return [n for n in names if n in kw and kw[n] is None]

    def combine(self, scene, mask_strength, solo_use_mask, **kw):
        active, masked, names = self._needed(scene, solo_use_mask)
        for n in names:
            if kw.get(n) is None:
                raise ValueError(f'RPG Regional Conditioning: connect {n} for the current scene.')
        if not active:
            return kw['global_positive'], kw['global_negative']
        if not masked:
            s = active[0]
            return kw[f'positive_{s}'], kw[f'negative_{s}']
        import torch
        from comfy_extras.nodes_hooks import PairConditioningSetProperties, PairConditioningCombine, PairConditioningSetDefaultAndCombine
        pair = None
        for s in active:
            mask = kw[f'mask_{s}']
            if not torch.isfinite(mask).all().item() or mask.max().item() <= 0:
                raise ValueError(f'RPG Regional Conditioning: empty or invalid mask for Character {s.upper()}. Paint its silhouette.')
            p, n = PairConditioningSetProperties().set_properties(
                positive_NEW=kw[f'positive_{s}'], negative_NEW=kw[f'negative_{s}'],
                strength=mask_strength, set_cond_area='default', mask=mask)
            pair = (p,n) if pair is None else PairConditioningCombine().combine(*pair,p,n)
        return PairConditioningSetDefaultAndCombine().set_default_and_combine(
            *pair, kw['global_positive'], kw['global_negative'])


class RPGControlNetSwitch:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'enabled': ('BOOLEAN', {'default': False, 'forceInput': True}),
                             **{f'{branch}_{sign}': ('CONDITIONING', {'lazy': True})
                                for branch in ('base','controlled') for sign in ('positive','negative')}}}
    RETURN_TYPES = ('CONDITIONING', 'CONDITIONING')
    RETURN_NAMES = ('positive', 'negative')
    FUNCTION = 'select'
    CATEGORY = 'RPG Illustration'
    def check_lazy_status(self, enabled, **kw):
        branch = 'controlled' if enabled else 'base'
        return [f'{branch}_{s}' for s in ('positive','negative') if kw.get(f'{branch}_{s}') is None]
    def select(self, enabled, **kw):
        branch = 'controlled' if enabled else 'base'
        return kw[f'{branch}_positive'], kw[f'{branch}_negative']


class RPGOptionalControlNet:
    """Apply one optional native ControlNet to an existing conditioning pair."""
    @classmethod
    def INPUT_TYPES(cls):
        import folder_paths
        return {'required': {
            'positive': ('CONDITIONING',), 'negative': ('CONDITIONING',),
            'enabled': ('BOOLEAN', {'default': False}),
            'control_net_name': ([NONE] + folder_paths.get_filename_list('controlnet'),),
            'strength': ('FLOAT', {'default': .5, 'min': 0., 'max': 2., 'step': .05}),
            'start_percent': ('FLOAT', {'default': 0., 'min': 0., 'max': 1., 'step': .01}),
            'end_percent': ('FLOAT', {'default': .65, 'min': 0., 'max': 1., 'step': .01}),
        }, 'optional': {'image': ('IMAGE', {'lazy': True}), 'vae': ('VAE', {'lazy': True}), 'preset': ('RPG_CONTROL_CONFIG',)}}
    RETURN_TYPES = ('CONDITIONING','CONDITIONING')
    RETURN_NAMES = ('positive','negative')
    FUNCTION = 'apply'
    CATEGORY = 'RPG Illustration/ControlNet'
    DESCRIPTION = 'Disabled: passes conditioning through, no model load. Enabled: connect a matching prepared control map and select its SDXL model.'
    def check_lazy_status(self, enabled, strength, start_percent=0., end_percent=.65, preset=None, **kw):
        enabled, strength, _, _ = effective_config(enabled, strength, start_percent, end_percent, preset)
        if not enabled or strength == 0:
            return []
        return [k for k in ('image','vae') if k in kw and kw[k] is None]
    def apply(self, positive, negative, enabled, control_net_name, strength, start_percent, end_percent, image=None, vae=None, preset=None):
        enabled, strength, start_percent, end_percent = effective_config(enabled, strength, start_percent, end_percent, preset)
        if not enabled or strength == 0:
            return positive, negative
        if control_net_name == NONE or image is None:
            raise ValueError('RPG Optional ControlNet: select a compatible model and connect its prepared control image.')
        if start_percent >= end_percent:
            raise ValueError('ControlNet start_percent must be smaller than end_percent.')
        from nodes import ControlNetLoader, ControlNetApplyAdvanced
        model, = ControlNetLoader().load_controlnet(control_net_name)
        result = ControlNetApplyAdvanced().apply_controlnet(positive=positive, negative=negative, control_net=model,
                   image=image, strength=strength, start_percent=start_percent, end_percent=end_percent, vae=vae)
        print(f'[RPG ControlNet] applied {control_net_name}: strength={strength}, start={start_percent}, end={end_percent}, map={tuple(getattr(image, "shape", ()))}')
        return result
