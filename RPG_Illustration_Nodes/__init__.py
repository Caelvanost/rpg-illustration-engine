"""Local ComfyUI helpers for RPG illustration workflows. Loopback-only Ollama client for staged analysis."""
from .scene import RPGSceneInputs
from .prompts import RPGPromptValidator, RPGPromptBuilder
from .conditioning import RPGCharacterConditioning, RPGRegionalConditioning, RPGControlNetSwitch

NODE_CLASS_MAPPINGS = {c.__name__: c for c in (RPGSceneInputs, RPGPromptValidator,
    RPGPromptBuilder, RPGCharacterConditioning, RPGRegionalConditioning, RPGControlNetSwitch)}
NODE_DISPLAY_NAME_MAPPINGS = dict(zip(NODE_CLASS_MAPPINGS, (
    'RPG Scene Inputs', 'RPG Prompt Validator', 'RPG Prompt Builder',
    'RPG Character Conditioning', 'RPG Regional Conditioning', 'RPG ControlNet Switch')))

from .ollama_local import RPGOllamaSettings, RPGOllamaGenerate
from .staged import (RPGSplitSceneInputs, RPGCharacterProfile, RPGIdentityAnalyzer,
                     RPGSketchAnalyzer, RPGPromptSynthesis, RPGPromptBuilderV4)
from .conditioning import RPGOptionalControlNet
for _cls, _name in (
    (RPGOllamaSettings, 'RPG Ollama Settings'), (RPGOllamaGenerate, 'RPG Ollama Generate'),
    (RPGSplitSceneInputs, 'RPG Scene Inputs (Split)'), (RPGCharacterProfile, 'RPG Character Profile'),
    (RPGIdentityAnalyzer, 'RPG Identity Analyzer'), (RPGSketchAnalyzer, 'RPG Sketch Analyzer'),
    (RPGPromptSynthesis, 'RPG Prompt Synthesis'), (RPGPromptBuilderV4, 'RPG Prompt Builder (Regional Debug)'),
    (RPGOptionalControlNet, 'RPG Optional ControlNet'),
):
    NODE_CLASS_MAPPINGS[_cls.__name__] = _cls
    NODE_DISPLAY_NAME_MAPPINGS[_cls.__name__] = _name

from .debug_export import RPGDebugMarkdown
NODE_CLASS_MAPPINGS['RPGDebugMarkdown'] = RPGDebugMarkdown
NODE_DISPLAY_NAME_MAPPINGS['RPGDebugMarkdown'] = 'RPG Debug Markdown'

from .control_maps import RPGControlPreset, RPGControlMap
for _cls, _name in ((RPGControlPreset, 'RPG ControlNet Preset'), (RPGControlMap, 'RPG Control Map')):
    NODE_CLASS_MAPPINGS[_cls.__name__] = _cls
    NODE_DISPLAY_NAME_MAPPINGS[_cls.__name__] = _name

from .face_regions import RPGRegionalFaceDetector
NODE_CLASS_MAPPINGS['RPGRegionalFaceDetector'] = RPGRegionalFaceDetector
NODE_DISPLAY_NAME_MAPPINGS['RPGRegionalFaceDetector'] = 'RPG Regional Face Detector'

from .face_detail import RPGRegionalFaceMaskBuilder, RPGRegionalFaceDetailer
for _cls, _name in ((RPGRegionalFaceMaskBuilder, 'RPG Regional Face Mask Builder'),
                    (RPGRegionalFaceDetailer, 'RPG Regional Face Detailer')):
    NODE_CLASS_MAPPINGS[_cls.__name__] = _cls
    NODE_DISPLAY_NAME_MAPPINGS[_cls.__name__] = _name

from .hand_regions import RPGRegionalHandDetector
NODE_CLASS_MAPPINGS['RPGRegionalHandDetector'] = RPGRegionalHandDetector
NODE_DISPLAY_NAME_MAPPINGS['RPGRegionalHandDetector'] = 'RPG Regional Hand Detector'

from .hand_masks import RPGRegionalHandMaskBuilder
NODE_CLASS_MAPPINGS['RPGRegionalHandMaskBuilder'] = RPGRegionalHandMaskBuilder
NODE_DISPLAY_NAME_MAPPINGS['RPGRegionalHandMaskBuilder'] = 'RPG Regional Hand Mask Builder'

from .hand_detail import RPGRegionalHandDetailer
NODE_CLASS_MAPPINGS['RPGRegionalHandDetailer'] = RPGRegionalHandDetailer
NODE_DISPLAY_NAME_MAPPINGS['RPGRegionalHandDetailer'] = 'RPG Regional Hand Detailer'

from .conditioning import RPGHandAnatomyConditioning
NODE_CLASS_MAPPINGS['RPGHandAnatomyConditioning'] = RPGHandAnatomyConditioning
NODE_DISPLAY_NAME_MAPPINGS['RPGHandAnatomyConditioning'] = 'RPG Hand Anatomy Conditioning'

from .geometry import RPGAdaptiveResolution, RPGAlignSpatial
for _cls, _name in ((RPGAdaptiveResolution, 'RPG Adaptive Resolution'), (RPGAlignSpatial, 'RPG Align Spatial')):
    NODE_CLASS_MAPPINGS[_cls.__name__] = _cls
    NODE_DISPLAY_NAME_MAPPINGS[_cls.__name__] = _name

from .geometry import RPGRestoreGeometry
NODE_CLASS_MAPPINGS['RPGRestoreGeometry'] = RPGRestoreGeometry
NODE_DISPLAY_NAME_MAPPINGS['RPGRestoreGeometry'] = 'RPG Restore Geometry'

from .anatomical_assignment import RPGAnatomicalAssignment
NODE_CLASS_MAPPINGS['RPGAnatomicalAssignment'] = RPGAnatomicalAssignment
NODE_DISPLAY_NAME_MAPPINGS['RPGAnatomicalAssignment'] = 'RPG Anatomical Assignment (AA1)'
