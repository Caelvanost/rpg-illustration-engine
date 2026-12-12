"""Independent portrait, sketch and text synthesis stages for the RPG workflow."""
from collections import OrderedDict
from threading import RLock
import hashlib
import json
import re
from .scene import RPGSceneInputs, SLOTS
from .prompts import KEYS, GLOBAL_KEYS, IdentityRules, RPGPromptBuilder, tags, unique, normalized, without_accents, parse_object, is_absence
from .ollama_local import generate, image_bytes

PROFILE_FIELDS = ('identity', 'clothing_override', 'accessories_override', 'pose_override', 'expression_override')
IDENTITY_KEYS = ('age_species', 'face', 'hair', 'eyes', 'skin', 'build', 'marks', 'essential_accessories')
SCENE_FIELDS = ('role', 'clothing', 'accessories', 'pose', 'expression')
SKETCH_EVIDENCE_FIELDS = ('visibility', 'contacts', 'uncertainty')
IDENTITY_SYSTEM = '''Analyze ONE character portrait for permanent visual identity only. Return concise English comma-separated tags in the required JSON fields. Explicit facts override visual guesses. Do not copy clothing, jewelry, weapons, temporary accessories, expression, pose, background or art style. Leave essential_accessories empty: explicitly supplied permanent accessories are already in facts. Do not describe accessories in face or other observed fields. Unknown or occluded features must be empty; do not infer eye color from closed eyes or physique from a face crop. Do not include names or LoRA triggers. Hair includes color, cut and length. Keep each field under 15 words.'''
SKETCH_SYSTEM = '''Analyze ONLY the supplied composition sketch for an ordinary fantasy illustration. You have no identity portraits. Match visible figures to active slots using explicit narrative placement, not alphabetical order. For each slot: role is a short unique visual/spatial noun phrase using image-relative coordinates, without actions, clothing describes visible garment shape, sleeves, neckline, layers and fabric; accessories only visible items; pose describes visible head orientation, limbs and joints only; expression includes eye openness and gaze. visibility identifies visible or partly hidden body parts, contacts describes observable contact and ownership only when clear, and uncertainty lists ambiguous or indeterminable details for review, not generation. Distinguish overlapping hands from interlaced fingers. Do not assume a second arm mirrors a visible arm. Distinguish natural skin texture and shading from fabric; do not identify a garment from hatching alone. Do not invent hidden limbs, clothing details, colors from monochrome art, or unseen equipment. Unknown fields are empty. Describe only observed evidence; narrative is for figure matching and context, not a reason to invent visible details. Global interaction, environment and composition describe actual visible relationships, objects and camera framing. No names or slot identifiers in the values of global fields. Use concise English tags (up to 25 words per field).'''
SYNTHESIS_SYSTEM = '''You are a fantasy digital illustration prompt engineer for SDXL. You receive text only: narrative, art direction, permanent identity facts, sketch observations and optional manual overrides. Produce concise English visual tags. Keep identities separate. For current clothing and accessories: explicit narrative or manual override wins, then visible sketch shapes and coverage, then contextually appropriate clothing; never copy portrait garments. General narrative clothing labels do not override more specific compatible sketch details. Do not invent colors from a monochrome sketch. Use scene-specific pose and expression from sketch unless narrative explicitly changes them. Treat visibility and contacts as evidence and uncertainty as a warning, never a positive generation instruction. Do not complete hidden limbs or ambiguous contacts, or invent limb ownership. Keep only supported pose details, including meaningful occlusion; explicit scene overrides remain authoritative. Do not promote portrait accessories into permanent identity; only explicit facts establish those. Preserve distinctive hair length, texture, volume, eye color, marks and physical traits. Preserve positions using image-relative coordinates. Never use literary names, slot labels, LoRA loading syntax or triggers in values. Each role is a short unambiguous visual or spatial noun phrase without action clauses, not a slot label. Keep global interaction and composition consistent with those roles; no invented extra figures unless requested. Environment only visible setting, scenery and objects. Style follows art direction (default polished semi-realistic fantasy digital RPG illustration, cinematic lighting); negative_style only unwanted rendering (default pencil sketch, paper texture, oil painting, watercolor). For zero active slots, focus on scenery/objects, unless people explicitly requested. Return every requested string field, empty where irrelevant. Keep slot fields under 25 words and global fields under 55 words. Do not repeat permanent physical traits in clothing/accessory fields.'''


def compact(*texts):
    return ', '.join(unique([t for text in texts for t in tags(text or '') if not is_absence(t)]))


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, indent=2)


class RPGCharacterProfile:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'mode': (['automatic', 'manual'],),
                             **{k: ('STRING', {'default': '', 'multiline': True}) for k in PROFILE_FIELDS}}}
    RETURN_TYPES = ('RPG_PROFILE',)
    RETURN_NAMES = ('profile',)
    FUNCTION = 'profile'
    CATEGORY = 'RPG Illustration/VLM'
    DESCRIPTION = 'Automatic: facts guide portrait analysis. Manual: identity is used directly, no portrait call. Overrides are scene-specific; use concise English tags.'
    def profile(self, mode, **kw):
        return ({'mode': mode, **{k: (kw.get(k) or '').strip() for k in PROFILE_FIELDS}},)


def profile_for(kw, s):
    p = kw.get(f'profile_{s}') or {'mode': 'automatic'}
    p = {**{k: '' for k in PROFILE_FIELDS}, **p}
    # Preserve the older optional description port as a source of facts.
    p['identity'] = compact(kw.get(f'description_{s}', ''), p['identity'])
    return p


class RPGSplitSceneInputs(RPGSceneInputs):
    @classmethod
    def INPUT_TYPES(cls):
        io = super().INPUT_TYPES()
        io['required']['sketch_image_size'] = ('INT', {'default': 1024, 'min': 256, 'max': 1536, 'step': 32})
        io['optional'].update({f'profile_{s}': ('RPG_PROFILE', {'lazy': True}) for s in SLOTS})
        return io
    RETURN_TYPES = ('RPG_VISUAL_INPUTS', 'STRING', 'INT', 'STRING', 'RPG_SCENE')
    RETURN_NAMES = ('visual_inputs', 'prompt', 'character_count', 'image_roles', 'scene')
    DESCRIPTION = 'Separate portrait and sketch images, independent sizes and optional character profiles. No mixed batch.'

    def check_lazy_status(self, **kw):
        active = [s for s in SLOTS if kw[f'enable_{s}']]
        profiles = [f'profile_{s}' for s in active if f'profile_{s}' in kw and kw[f'profile_{s}'] is None]
        if profiles:
            return profiles
        return [f'image_{s}' for s in active if profile_for(kw,s)['mode'] != 'manual'
                and f'image_{s}' in kw and kw[f'image_{s}'] is None] + (
            ['image_sketch'] if kw['enable_sketch'] and 'image_sketch' in kw and kw['image_sketch'] is None else [])

    def assemble(self, **kw):
        active = tuple(s for s in SLOTS if kw[f'enable_{s}'])
        names = {s: (kw.get(f'character_name_{s}') or '').strip() for s in SLOTS}
        profiles = {s: profile_for(kw, s) for s in active}
        refs, roles = {}, []
        for s in active:
            if profiles[s]['mode'] == 'manual':
                if not profiles[s]['identity']:
                    raise ValueError(f'Character {s.upper()}: manual profile requires identity text.')
                roles.append(f'Identity {s.upper()} ({names[s]}): manual profile; no portrait sent')
            elif kw.get(f'image_{s}') is not None:
                refs[s] = self.fit(kw[f'image_{s}'], kw['image_size'])
                roles.append(f'Identity {s.upper()} ({names[s]}): one portrait, {kw["image_size"]} px')
            else:
                roles.append(f'Identity {s.upper()} ({names[s]}): text only')
        sketch = None
        if kw['enable_sketch']:
            if kw.get('image_sketch') is None:
                raise ValueError('Sketch analysis is enabled but no sketch is connected.')
            sketch = self.fit(kw['image_sketch'], kw['sketch_image_size'])
            roles.append(f'Sketch: one image, {kw["sketch_image_size"]} px; no portraits')
        else:
            roles.append('Sketch analysis disabled')
        roles.append('Synthesis: text only')
        scene = {'active': active, 'names': names, 'triggers': {s: kw.get(f'trigger_{s}', '') or '' for s in SLOTS},
                 'interaction_triggers': kw.get('interaction_triggers') or '', 'style_triggers': kw.get('style_triggers') or '',
                 'profiles': profiles, 'narrative': kw['narrative'], 'art_direction': kw['art_direction']}
        debug = {k:v for k,v in scene.items() if k != 'triggers'}
        debug['triggers'] = {s:scene['triggers'][s] for s in active}
        return ({'portraits': refs, 'sketch': sketch}, dump(debug), len(active), '\n'.join(roles), scene)


# Process-local, bounded cache. The key includes image, permanent facts, prompt and settings.
_CACHE = OrderedDict()
_LOCK = RLock()


def identity_cache_key(config, image, facts):
    h = hashlib.sha256()
    h.update(image)
    h.update(dump({'config': config, 'facts': facts, 'system': IDENTITY_SYSTEM, 'keys': IDENTITY_KEYS}).encode('utf-8'))
    return h.hexdigest()


class RPGIdentityAnalyzer:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'visual_inputs': ('RPG_VISUAL_INPUTS',), 'scene': ('RPG_SCENE',), 'config': ('RPG_OLLAMA_CONFIG',),
                             'use_cache': ('BOOLEAN', {'default': True}),
                             'cache_revision': ('INT', {'default': 0, 'min': 0, 'max': 2147483647})}}
    RETURN_TYPES = ('STRING', 'STRING')
    RETURN_NAMES = ('identities_json', 'report')
    FUNCTION = 'analyze'
    CATEGORY = 'RPG Illustration/VLM'
    def analyze(self, visual_inputs, scene, config, use_cache, cache_revision):
        identities, report = {}, []
        for s in scene['active']:
            profile = scene['profiles'][s]
            facts = profile['identity']
            img = visual_inputs['portraits'].get(s)
            if profile['mode'] == 'manual' or img is None:
                identities[s] = {'facts': facts, 'observed': {}, 'source': 'manual' if facts else 'unknown'}
                report.append(f'Identity {s.upper()}: no Ollama call (manual/text-only).')
                continue
            img_bytes = image_bytes(img)
            key = identity_cache_key({**config, 'cache_revision': cache_revision}, img_bytes, facts)
            with _LOCK:
                cached = _CACHE.get(key) if use_cache else None
                if cached is not None:
                    _CACHE.move_to_end(key)
            if cached is None:
                result, stats = generate(config, IDENTITY_SYSTEM, 'Permanent facts (authoritative if supplied):\n' + facts,
                                         IDENTITY_KEYS, [img_bytes], stage=f'Identity {s.upper()}')
                if use_cache:
                    with _LOCK:
                        _CACHE[key] = dict(result)
                        _CACHE.move_to_end(key)
                        while len(_CACHE) > 64:
                            _CACHE.popitem(last=False)
                report.append(stats)
            else:
                result = dict(cached)
                report.append(f'Identity {s.upper()}: cache hit; no Ollama call.')
            # Facts already carry any explicitly permanent accessory. Never promote
            # an accessory guessed by the portrait model through this field.
            result = dict(result)
            if result.get('essential_accessories') and not is_absence(result['essential_accessories']):
                report.append(f'Identity {s.upper()}: ignored observed accessory; use explicit permanent facts.')
            result['essential_accessories'] = ''
            identities[s] = {'facts': facts, 'observed': result, 'source': 'portrait'}
        return dump(identities), '\n'.join(report) or 'No active character identities.'


def slot_keys(active):
    return tuple(f'{f}_{s}' for s in active for f in SCENE_FIELDS)


class RPGSketchAnalyzer:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'visual_inputs': ('RPG_VISUAL_INPUTS',), 'scene': ('RPG_SCENE',), 'config': ('RPG_OLLAMA_CONFIG',)}}
    RETURN_TYPES = ('STRING', 'STRING')
    RETURN_NAMES = ('sketch_json', 'report')
    FUNCTION = 'analyze'
    CATEGORY = 'RPG Illustration/VLM'
    def analyze(self, visual_inputs, scene, config):
        sketch = visual_inputs['sketch']
        if sketch is None:
            return '{}', 'Sketch analysis disabled; no Ollama call.'
        keys = slot_keys(scene['active']) + tuple(f'{f}_{s}' for s in scene['active'] for f in SKETCH_EVIDENCE_FIELDS) + ('interaction', 'environment', 'composition')
        prompt = dump({'active_slots': {s:scene['names'][s] for s in scene['active']}, 'narrative':scene['narrative']})
        result, report = generate(config, SKETCH_SYSTEM, prompt, keys, [image_bytes(sketch)], stage='Sketch')
        warnings = [f'Sketch {s.upper()}: review uncertainty: {result[f"uncertainty_{s}"]}'
                    for s in scene['active'] if result[f'uncertainty_{s}'].strip() and not is_absence(result[f'uncertainty_{s}'])]
        return dump(result), '\n'.join([report, *warnings])


class RPGPromptSynthesis:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'scene': ('RPG_SCENE',), 'identities_json': ('STRING', {'forceInput':True}),
                             'sketch_json': ('STRING', {'forceInput':True}), 'config': ('RPG_OLLAMA_CONFIG',)},
                'optional': {'identity_preservation': (['concise', 'strict'], {'default': 'concise'}),
                             'include_spatial_roles': ('BOOLEAN', {'default': False})}}
    RETURN_TYPES = ('STRING', 'RPG_SCENE', 'STRING', 'STRING')
    RETURN_NAMES = ('raw_json', 'resolved_scene', 'report', 'synthesis_details')
    FUNCTION = 'synthesize'
    CATEGORY = 'RPG Illustration/VLM'
    def synthesize(self, scene, identities_json, sketch_json, config,
                   identity_preservation='concise', include_spatial_roles=False):
        if identity_preservation not in ('concise', 'strict'):
            raise ValueError('Unknown identity_preservation mode.')
        identities, sketch = parse_object(identities_json), parse_object(sketch_json)
        active = scene['active']
        if set(identities) != set(active):
            raise ValueError('Identity analysis does not match active slots.')
        # identity_* is produced separately from current attire, allowing the two to be inspected.
        keys = tuple(f'identity_{s}' for s in active) + slot_keys(active) + GLOBAL_KEYS + ('negative_style',)
        prompt = dump({'active_slots': {s:scene['names'][s] for s in active}, 'identities': identities,
                       'sketch_observations': sketch, 'manual_profiles_and_overrides': scene['profiles'],
                       'identity_preservation': identity_preservation,
                       'narrative':scene['narrative'], 'art_direction':scene['art_direction']})
        system = SYNTHESIS_SYSTEM + '\nidentity_* fields: permanent physical features only; authoritative facts override observed details. No clothing, pose, temporary accessories or style in identity_*.'
        result, report = generate(config, system, prompt, keys, stage='Synthesis')
        out = {k:'' for k in KEYS}
        out.update({k:result[k] for k in (*GLOBAL_KEYS, 'negative_style')})
        resolved = {**scene, 'visual_roles':{}, 'regional_details':{},
                    'include_spatial_roles': include_spatial_roles}
        rules = IdentityRules(scene)
        notes = []
        for s in active:
            p = scene['profiles'][s]
            role = without_accents(result[f'role_{s}']).strip()
            if (not role or is_absence(role) or re.search(r'\b(?:character|slot|person|figure)\s+[A-F]\b',role,re.I)
                    or (rules.pattern and rules.pattern.search(role))):
                role = ''
                notes.append(f'Character {s.upper()}: no reliable visual role; check global references.')
            resolved['visual_roles'][s] = role
            facts = compact(p['identity'])
            generated_identity = compact(result[f'identity_{s}'])
            if p['mode'] == 'manual' or (identity_preservation == 'strict' and facts):
                identity = facts
                source = 'manual' if p['mode'] == 'manual' else 'strict canonical facts'
            else:
                identity = generated_identity or facts
                source = 'synthesis' if generated_identity else 'canonical fallback'
            notes.append(f'Character {s.upper()}: identity source = {source}. Effective identity: {identity}')
            # This is a lexical comparison, not a semantic check of paraphrases.
            missing = [t for t in tags(facts) if normalized(t).rstrip('.') not in normalized(generated_identity)]
            if missing and p['mode'] != 'manual':
                notes.append(f'Character {s.upper()}: canonical tags not found verbatim in synthesis: ' + ', '.join(missing))
            uncertainty = sketch.get(f'uncertainty_{s}', '')
            if uncertainty.strip() and not is_absence(uncertainty):
                notes.append(f'Character {s.upper()}: sketch uncertainty (review only): {uncertainty}')
            clothing = p['clothing_override'] or result[f'clothing_{s}']
            accessories = p['accessories_override'] or result[f'accessories_{s}']
            out[f'character_{s}'] = compact(identity, clothing, accessories)
            resolved['regional_details'][s] = compact(p['pose_override'] or result[f'pose_{s}'],
                                                       p['expression_override'] or result[f'expression_{s}'])
            for k in ('clothing_override','accessories_override','pose_override','expression_override'):
                if p[k]:
                    notes.append(f'Character {s.upper()}: applied {k}.')
            if not out[f'character_{s}']:
                notes.append(f'WARNING: Character {s.upper()} has no visual description.')
        # Duplicate roles cannot safely resolve identifiers; avoid guessing.
        roles = resolved['visual_roles']
        for s in list(roles):
            if roles[s] and sum(normalized(roles[s]) == normalized(v) for v in roles.values()) > 1:
                notes.append(f'Character {s.upper()}: duplicate visual role; review.')
        duplicates = {normalized(v) for v in roles.values() if v and sum(normalized(v) == normalized(w) for w in roles.values()) > 1}
        resolved['visual_roles'] = {s:('' if normalized(v) in duplicates else v) for s,v in roles.items()}
        return dump(out), resolved, '\n'.join([report,*notes]), dump(result)


class RPGPromptBuilderV4(RPGPromptBuilder):
    RETURN_TYPES = RPGPromptBuilder.RETURN_TYPES + ('STRING',)
    RETURN_NAMES = RPGPromptBuilder.RETURN_NAMES + ('regional_report',)
    DESCRIPTION = 'Adds character-specific pose/expression and reports the exact final CLIP prompts.'
    def build(self, validated_json, scene, base_negative):
        base = super().build(validated_json, scene, base_negative)
        data = parse_object(validated_json)
        rules = IdentityRules(scene)
        outputs = list(base[:2])
        notes = []
        protected = {t for v in rules.expected.values() for t in v}
        def merge(items):
            seen, result = set(), []
            for t in items:
                key = ('exact',t) if t in protected else ('ordinary',normalized(t))
                if key not in seen:
                    result.append(t); seen.add(key)
            return ', '.join(result)
        for s in SLOTS:
            if s not in scene['active']:
                outputs.append(''); continue
            details = rules.clean_tags(scene.get('regional_details',{}).get(s,''),f'character_{s}',notes)
            role = []
            if scene.get('include_spatial_roles', False):
                role = rules.clean_tags(scene.get('visual_roles', {}).get(s, ''), f'character_{s}', notes)
            outputs.append(merge(tags(rules.field(data[f'character_{s}'], f'character_{s}', notes)) + role + details + tags(base[0])))
        report = '\n\n'.join(f'Character {s.upper()} positive:\n{outputs[i+2]}' for i,s in enumerate(SLOTS) if s in scene['active'])
        report += '\n\nShared negative (additional_negative is appended in each LoRA node):\n' + base[1]
        if notes:
            report += '\n\n' + '\n'.join(notes)
        return (*outputs, report)
