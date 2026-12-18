"""Opt-in local Markdown export of existing VLM diagnostics."""
from datetime import datetime
from pathlib import Path
import os
import io
import zipfile
import json
from .graphics_debug import snapshot_graph
import re
import tempfile
from uuid import uuid4


SECTIONS = (
    ('identity_analysis', 'Identity Analysis', 'json'),
    ('identity_report', 'Identity Report / Cache', 'text'),
    ('sketch_analysis', 'Sketch Analysis', 'json'),
    ('sketch_report', 'Sketch Report', 'text'),
    ('synthesis_details', 'Synthesis Details', 'json'),
    ('synthesis_report', 'Synthesis Report', 'text'),
    ('validated_json', 'Validated JSON', 'json'),
    ('validation_report', 'Validation Report', 'text'),
    ('regional_prompts', 'Final Regional Positive Prompts', 'text'),
)

DETAIL_SECTIONS = (
    ('resolution_report', 'Adaptive Resolution', 'json'),
    ('anatomical_assignment_report', 'AA1 Body-to-Slot Assignment', 'json'),
    ('face_protection_report', 'Face Protection Report', 'json'),
    ('hand_report', 'Hand Detection Report', 'json'),
    ('hand_mask_report', 'Hand Mask Report', 'json'),
    ('hand_detail_report', 'Hand Detailer Report', 'json'),
    ('face_report', 'Face Detection Report', 'json'),
    ('face_mask_report', 'Face Mask Report', 'json'),
    ('face_detail_report', 'Face Detailer Report', 'json'),
)


IMAGE_KEYS = ('generation_base', 'final_image', 'face_detection', 'face_masks', 'hand_detection', 'hand_masks')


def render_report(fields, created, include_detailers=False):
    missing = [key for key, _, _ in SECTIONS if not isinstance(fields.get(key), str)]
    if missing:
        raise ValueError('RPG Debug Markdown: connect all diagnostic inputs: ' + ', '.join(missing))
    lines = ['# RPG Illustration Engine — Debug report', '',
             f'Generated: {created.isoformat(timespec="seconds")}', '',
             'Text diagnostics only. Reports can include cached upstream results.',
             'No image, workflow, or model weights are embedded.', '']
    for key, title, language in SECTIONS + (DETAIL_SECTIONS if include_detailers else ()):
        if key not in fields or not isinstance(fields[key], str):
            continue
        value = fields[key]
        # Preserve multiline content and literal fences from upstream text.
        fence = '`' * max(3, 1 + max((len(m.group()) for m in re.finditer(r'`+', value)), default=0))
        lines.extend([f'## {title}', '', fence + language, value, fence, ''])
    return '\n'.join(lines) + '\n'


class RPGDebugMarkdown:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'enable_debug': ('BOOLEAN', {'default': False})},
                'optional': {'include_detailers': ('BOOLEAN', {'default': False}),
                              'export_zip': ('BOOLEAN', {'default': False}),
                             **{key: ('IMAGE', {'lazy': True}) for key in IMAGE_KEYS},
                             **{key: ('STRING', {'forceInput': True, 'lazy': True})
                                for key, _, _ in SECTIONS + DETAIL_SECTIONS}}, 'hidden': {'prompt': 'PROMPT'}}

    RETURN_TYPES = ('STRING',)
    RETURN_NAMES = ('report_path',)
    FUNCTION = 'save'
    CATEGORY = 'RPG Illustration/Debug'
    OUTPUT_NODE = True
    DESCRIPTION = 'When enabled, save existing text diagnostics and submitted graphical settings in a new local Markdown report. Detailer reports are separately opt-in and may request upstream rendering or sampling.'

    @classmethod
    def IS_CHANGED(cls, enable_debug, **fields):
        return float('nan') if enable_debug else 'disabled'

    def check_lazy_status(self, enable_debug, include_detailers=False, export_zip=False, **fields):
        sections = SECTIONS + (DETAIL_SECTIONS if include_detailers or export_zip else ())
        return [key for key in [*(k for k, _, _ in sections), *(IMAGE_KEYS if export_zip else ())] if key in fields and fields[key] is None] if enable_debug else []

    def save(self, enable_debug, prompt=None, include_detailers=False, export_zip=False, **fields):
        if not enable_debug:
            return ('',)
        created = datetime.now().astimezone()
        report = render_report(fields, created, include_detailers or export_zip)
        if prompt is not None:
            value = json.dumps(snapshot_graph(prompt), ensure_ascii=False, indent=2)
            fence = '`' * max(3, 1 + max((len(m.group()) for m in re.finditer(r'`+', value)), default=0))
            report += '## Graphics configuration (submitted)\n\n' + fence + 'json\n' + value + '\n' + fence + '\n'
        import folder_paths
        root = Path(folder_paths.get_output_directory()).resolve()
        directory = root / 'RPG_Debug'
        directory.mkdir(parents=True, exist_ok=True)
        if directory.resolve().parent != root:
            raise ValueError('RPG Debug Markdown: output subfolder must stay inside the ComfyUI output directory.')
        filename = f'RPG_Debug_{created:%Y%m%d_%H%M%S}_{uuid4().hex}.md'
        target = directory / filename
        if export_zip:
            from PIL import Image
            target = target.with_suffix('.zip')
            temp = None
            try:
                with tempfile.NamedTemporaryFile(dir=directory, suffix='.tmp', delete=False) as handle:
                    temp = Path(handle.name)
                with zipfile.ZipFile(temp, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
                    report += '\n## Image attachments\n\n'
                    for key in IMAGE_KEYS:
                        tensor = fields.get(key)
                        if tensor is None:
                            report += f'- {key}: not connected or unavailable\n'
                            continue
                        for index, frame in enumerate(tensor):
                            name = key + (f'_{index+1}' if len(tensor)>1 else '') + '.png'
                            buf = io.BytesIO()
                            Image.fromarray((frame.detach().cpu().clamp(0,1)*255).round().byte().numpy()).save(buf, format='PNG')
                            archive.writestr(name, buf.getvalue())
                            report += f'- {name}: {frame.shape[1]} × {frame.shape[0]}\n'
                    archive.writestr('RAPPORT.md', report.encode('utf-8'))
                os.replace(temp, target)
            finally:
                if temp is not None:
                    temp.unlink(missing_ok=True)
            return (str(target),)
        temp = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                             dir=directory, suffix='.tmp', delete=False) as handle:
                temp = Path(handle.name)
                handle.write(report)
            os.replace(temp, target)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
        print(f'[RPG Debug Markdown] Saved {target}')
        return (str(target),)
