"""Local ComfyUI helper for fantasy illustration scene inputs."""
import torch
import torch.nn.functional as F

SLOTS = 'abcdef'

class RPGSceneInputs:
    @classmethod
    def INPUT_TYPES(cls):
        required = {
            **{f'enable_{s}': ('BOOLEAN', {'default': s == 'a', 'forceInput': True}) for s in SLOTS},
            'enable_sketch': ('BOOLEAN', {'default': False, 'forceInput': True}),
            'narrative': ('STRING', {'default': '', 'multiline': True}),
            'art_direction': ('STRING', {'default': '', 'multiline': True}),
            'image_size': ('INT', {'default': 512, 'min': 256, 'max': 1024, 'step': 32}),
        }
        optional = {
            **{f'image_{s}': ('IMAGE', {'lazy': True}) for s in SLOTS},
            'image_sketch': ('IMAGE', {'lazy': True}),
            **{f'trigger_{s}': ('STRING', {'forceInput': True}) for s in SLOTS},
            'interaction_triggers': ('STRING', {'forceInput': True}),
            'style_triggers': ('STRING', {'forceInput': True}),
            **{f'description_{s}': ('STRING', {'forceInput': True}) for s in SLOTS},
            **{f'character_name_{s}': ('STRING', {'forceInput': True}) for s in SLOTS},
        }
        return {'required': required, 'optional': optional}

    RETURN_TYPES = ('IMAGE', 'STRING', 'INT', 'STRING', 'RPG_SCENE')
    RETURN_NAMES = ('images', 'prompt', 'character_count', 'image_roles', 'scene')
    FUNCTION = 'assemble'
    CATEGORY = 'RPG Illustration'
    DESCRIPTION = 'Selects active character references, literary names and sketch, creates a letterboxed image batch and a matching Ollama prompt. No images returns None; connect images only to a consumer that accepts None.'

    def check_lazy_status(self, **kw):
        return [f'image_{s}' for s in (*SLOTS, 'sketch')
                if kw[f'enable_{s}'] and f'image_{s}' in kw and kw[f'image_{s}'] is None]

    @staticmethod
    def fit(image, size):
        if image is None or image.ndim != 4 or image.shape[0] != 1 or image.shape[-1] != 3:
            raise ValueError('Each active reference must contain exactly one RGB IMAGE.')
        x = image.detach().to(device='cpu', dtype=torch.float32).permute(0, 3, 1, 2)
        h, w = x.shape[-2:]
        if min(h, w) <= 0:
            raise ValueError('Empty reference image.')
        scale = min(size / h, size / w)
        nh, nw = max(1, round(h * scale)), max(1, round(w * scale))
        x = F.interpolate(x, size=(nh, nw), mode='bilinear', align_corners=False, antialias=True)
        left, top = (size - nw) // 2, (size - nh) // 2
        x = F.pad(x, (left, size - nw - left, top, size - nh - top), value=1.0)
        return x.permute(0, 2, 3, 1).clamp(0, 1).contiguous()

    def assemble(self, **kw):
        active = [s for s in SLOTS if kw[f'enable_{s}']]
        sketch = kw['enable_sketch']
        names = {s: (kw.get(f'character_name_{s}') or '').strip() for s in SLOTS}
        images, roles = [], []
        for s in (*active, *(['sketch'] if sketch else [])):
            image = kw.get(f'image_{s}')
            if image is None:
                if s == 'sketch':
                    raise ValueError('Sketch analysis is enabled but no sketch is connected.')
                continue
            images.append(self.fit(image, kw['image_size']))
            label = 'Composition Sketch' if s == 'sketch' else f'Character {s.upper()}'
            if s != 'sketch' and names[s]:
                label += f' ({names[s]})'
            roles.append(f'Image {len(images)}: {label}')
        roles_text = '\n'.join(roles) if roles else 'No images supplied.'
        lines = [f'Character {s.upper()} Enabled: {str(s in active).lower()}' for s in SLOTS]
        lines += [f'Composition Sketch Enabled: {str(sketch).lower()}',
                  f'Active Character Count: {len(active)}',
                  f'Image roles:\n{roles_text}',
                  'White margins added to reference images are padding, not scene content.',
                  f'Narrative:\n{kw["narrative"]}', f'Art Direction:\n{kw["art_direction"]}']
        for s in active:
            if names[s]:
                lines.append(f'Character {s.upper()} Name:\n{names[s]}')
            description = kw.get(f'description_{s}', '')
            if description and description.strip():
                lines.append(f'Character {s.upper()} Description:\n{description}')
            trigger = kw.get(f'trigger_{s}', '')
            if trigger and trigger.strip():
                lines.append(f'Character {s.upper()} Trigger Words:\n{trigger}')
        for key, label in [('interaction_triggers', 'Interaction LoRA Trigger Words'), ('style_triggers', 'Style LoRA Trigger Words')]:
            value = kw.get(key, '')
            if value and value.strip():
                lines.append(f'{label}:\n{value}')
        scene = {'active': tuple(active), 'names': names, 'triggers': {s: kw.get(f'trigger_{s}', '') or '' for s in SLOTS},
                 'interaction_triggers': kw.get('interaction_triggers', '') or '',
                 'style_triggers': kw.get('style_triggers', '') or ''}
        return (torch.cat(images, dim=0) if images else None, '\n\n'.join(lines), len(active), roles_text, scene)

