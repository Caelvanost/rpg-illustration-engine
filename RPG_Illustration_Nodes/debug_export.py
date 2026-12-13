"""Opt-in local Markdown export of existing VLM diagnostics."""
from datetime import datetime
from pathlib import Path
import os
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
    ('face_report', 'Face Detection Report', 'json'),
    ('face_mask_report', 'Face Mask Report', 'json'),
    ('face_detail_report', 'Face Detailer Report', 'json'),
)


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

    def check_lazy_status(self, enable_debug, include_detailers=False, **fields):
        sections = SECTIONS + (DETAIL_SECTIONS if include_detailers else ())
        return [key for key, _, _ in sections if key in fields and fields[key] is None] if enable_debug else []

    def save(self, enable_debug, prompt=None, include_detailers=False, **fields):
        if not enable_debug:
            return ('',)
        created = datetime.now().astimezone()
        report = render_report(fields, created, include_detailers)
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
