"""Deterministic JSON normalization and prompt assembly."""
import json
import re
import unicodedata
from .scene import SLOTS

CHAR_KEYS = tuple('character_' + s for s in SLOTS)
GLOBAL_KEYS = ('interaction', 'environment', 'composition', 'style')
KEYS = CHAR_KEYS + GLOBAL_KEYS + ('negative_style',)
ABSENCE_TAGS = frozenset(('none', 'none visible', 'not visible', 'unknown', 'not specified', 'not applicable', 'n/a'))


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold())
                   if not unicodedata.combining(c)).strip()


def is_absence(text):
    """Only standalone absence markers; never remove meaningful occlusion clauses."""
    return normalized(text).rstrip('.!?') in ABSENCE_TAGS


def tags(text):
    """Split comma/newline-separated tags, retaining commas in weighted groups."""
    result, current, depth = [], [], 0
    for c in text:
        if c in '([{':
            depth += 1
        elif c in ')]}':
            depth = max(0, depth - 1)
        if c in ',\n' and depth == 0:
            if ''.join(current).strip():
                result.append(''.join(current).strip())
            current = []
        else:
            current.append(c)
    if ''.join(current).strip():
        result.append(''.join(current).strip())
    return result


def unique(items):
    seen, out = set(), []
    for item in items:
        k = normalized(item)
        if k and k not in seen:
            seen.add(k)
            out.append(item)
    return out


def parse_object(raw):
    raw = raw.strip().lstrip('\ufeff').strip()
    m = re.fullmatch(r'```(?:json)?\s*(.*?)\s*```', raw, re.S | re.I)
    if m:
        raw = m.group(1)
    def no_duplicates(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ValueError(f'Duplicate JSON key: {k}')
            out[k] = v
        return out
    try:
        data = json.loads(raw, object_pairs_hook=no_duplicates)
    except (ValueError, TypeError) as e:
        raise ValueError(f'RPG Prompt Validator: invalid JSON; regenerate the VLM output. {e}') from e
    if not isinstance(data, dict):
        raise ValueError('RPG Prompt Validator: expected a JSON object.')
    return data



def without_accents(text):
    """Remove combining marks from ordinary text, retaining case and punctuation."""
    return ''.join(c for c in unicodedata.normalize('NFKD', text)
                   if not unicodedata.combining(c))


class IdentityRules:
    """Literal name/trigger matching; no visual or spatial inference."""
    def __init__(self, scene):
        self.active = set(scene['active'])
        self.visual_roles = scene.get('visual_roles')
        self.expected = {f'character_{s}': list(dict.fromkeys(tags(scene['triggers'].get(s, ''))))
                         if s in self.active else [] for s in SLOTS}
        self.expected['interaction'] = list(dict.fromkeys(tags(scene.get('interaction_triggers', ''))))
        self.expected['style'] = list(dict.fromkeys(tags(scene.get('style_triggers', ''))))
        owners = {}
        def add(value, owner):
            key = normalized(value)
            if not key:
                return
            prior = owners.get(key)
            if prior is not None and prior != owner:
                raise ValueError(f'RPG Prompt Validator: ambiguous name/trigger {value!r} in {prior} and {owner}. Use distinct identifiers.')
            owners[key] = owner
        for slot in SLOTS:
            owner = 'character_' + slot
            add(scene.get('names', {}).get(slot, '') or '', owner)
            for t in tags(scene['triggers'].get(slot, '')):
                add(t, owner)
        for k in ('interaction', 'style'):
            for t in self.expected[k]:
                add(t, k)
        self.owners = owners
        # The folded string is used for classification; replacements are applied
        # to accent-normalized text, without lowercasing ordinary words.
        ordered = sorted(owners, key=lambda x: (-len(x), x))
        self.pattern = re.compile(r'(?<!\w)(?:' + '|'.join(re.escape(x) for x in ordered) + r')(?!\w)', re.I) if ordered else None

    def clean_tags(self, value, field, report):
        clean = []
        own = self.expected.get(field, [])
        for original in tags(value):
            tag = without_accents(original).replace('\u2019', "'")
            candidate = re.sub(r'^LoRA\s*:\s*', '', tag, flags=re.I)
            # Also remove simple weighted identifier-only tags, e.g. (Name:1.2).
            candidate = re.sub(r'^\((.+?)(?::[+-]?\d+(?:\.\d+)?)?\)$', r'\1', candidate)
            owner = self.owners.get(normalized(candidate))
            if owner:
                if original not in own:
                    report.append(f'{field}: removed standalone identifier {original!r} ({owner})')
                continue
            if is_absence(tag):
                report.append(f'{field}: removed standalone absence marker {original!r}')
                continue
            matches = list(self.pattern.finditer(tag)) if self.pattern else []
            if matches:
                found = {self.owners.get(normalized(m.group())) for m in matches}
                found.discard(None)
                if field in CHAR_KEYS:
                    if found - {field}:
                        report.append(f'{field}: dropped mixed-identity/trigger tag {original!r}')
                        continue
                    # An own identifier embedded in a tag is removed, with its
                    # exact trigger reintroduced as a standalone prefix below.
                    tag = self.pattern.sub('', tag)
                    tag = re.sub(r"^\s*LoRA\s*:\s*", '', tag, flags=re.I)
                    tag = re.sub(r"^\s*['’]s\b", '', tag, flags=re.I)
                    tag = re.sub(r"\s+", ' ', tag).strip(" ,;:-")
                    report.append(f'{field}: removed own identifier inside tag {original!r}')
                elif field in ('interaction', 'composition') and all(
                        o in CHAR_KEYS and o[-1] in self.active for o in found):
                    def replace(m):
                        owner = self.owners.get(normalized(m.group()))
                        if not owner:
                            return m.group()
                        tail = tag[m.end():]
                        if re.match(r'\s+(?:on|at|to|in)\s+(?:the\s+)?(?:left|right|cent(?:er|re)|foreground|background)\b', tail, re.I):
                            return 'figure'
                        if self.visual_roles is not None and self.visual_roles.get(owner[-1]):
                            return self.visual_roles[owner[-1]]
                        return 'character ' + owner[-1].upper()
                    tag = self.pattern.sub(replace, tag)
                    report.append(f'{field}: replaced identity mention in {original!r}; review spatial meaning')
                else:
                    report.append(f'{field}: dropped misplaced identifier tag {original!r}')
                    continue
            elif tag != original:
                report.append(f'{field}: normalized accents/punctuation in {original!r}')
            if self.visual_roles is not None and field in ('interaction', 'composition'):
                def replace_slot(m):
                    slot = m.group(1).lower()
                    role = self.visual_roles.get(slot)
                    report.append(f'{field}: resolved slot {slot.upper()} as {role or "figure"}; review spatial meaning')
                    return role or 'figure'
                tag = re.sub(r'\b(?:character|slot|person|figure)\s+([A-F])\b', replace_slot, tag, flags=re.I)
            if tag.strip():
                clean.append(tag.strip())
        return unique(clean)

    def field(self, value, field, report):
        clean = self.clean_tags(value, field, report)
        own = self.expected.get(field, [])
        for t in own:
            if t not in tags(value):
                report.append(f'{field}: inserted exact trigger {t!r}')
        if field in CHAR_KEYS and not clean:
            report.append(f'WARNING: {field} has no visual description; review VLM output.')
        return ', '.join(own + clean)


class RPGPromptValidator:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'raw_json': ('STRING', {'forceInput': True}), 'scene': ('RPG_SCENE',)}}
    RETURN_TYPES = ('STRING', 'STRING')
    RETURN_NAMES = ('validated_json', 'report')
    FUNCTION = 'validate'
    CATEGORY = 'RPG Illustration'

    def validate(self, raw_json, scene):
        data = parse_object(raw_json)
        rules = IdentityRules(scene)
        report, result = [], {}
        for k in sorted(data.keys() - set(KEYS)):
            report.append(f'Removed unknown key: {k}')
        for k in KEYS:
            if k not in data:
                report.append(f'Added missing key: {k}')
            value = data.get(k, '')
            if not isinstance(value, str):
                report.append(f'{k}: non-string value replaced with empty string')
                value = ''
            if k in CHAR_KEYS and k[-1] not in rules.active:
                if value.strip():
                    report.append(f'{k}: cleared disabled character')
                result[k] = ''
                continue
            result[k] = rules.field(value, k, report)
        report.append('11 string fields; active slots: ' + (', '.join(s.upper() for s in SLOTS if s in rules.active) or 'none'))
        report.append('Known names/triggers checked as literal identifiers. Semantic identity, pose, English wording and unlisted aliases are not validated.')
        return (json.dumps(result, ensure_ascii=False, indent=2), '\n'.join(report))


class RPGPromptBuilder:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'validated_json': ('STRING', {'forceInput': True}), 'scene': ('RPG_SCENE',),
                            'base_negative': ('STRING', {'multiline': True, 'default': 'worst quality, low quality, bad anatomy, blurry, watermark'})}}
    RETURN_TYPES = ('STRING',) * 8
    RETURN_NAMES = ('global_positive', 'global_negative') + tuple(f'positive_{s}' for s in SLOTS)
    FUNCTION = 'build'
    CATEGORY = 'RPG Illustration'

    def build(self, validated_json, scene, base_negative):
        data = parse_object(validated_json)
        if set(data) != set(KEYS) or any(not isinstance(v, str) for v in data.values()):
            raise ValueError('RPG Prompt Builder: connect validated_json from RPG Prompt Validator.')
        active = set(scene['active'])
        rules = IdentityRules(scene)
        # Recheck validated fields defensively; preserve configured exact trigger tags.
        data = {k: rules.field(data[k], k, []) if k not in CHAR_KEYS or k[-1] in active else '' for k in KEYS}
        protected = {t for values in rules.expected.values() for t in values}
        def merge(items):
            seen, out = set(), []
            for t in items:
                key = ('exact', t) if t in protected else ('ordinary', normalized(t))
                if key not in seen:
                    seen.add(key)
                    out.append(t)
            return out
        global_tags = merge([t for k in GLOBAL_KEYS for t in tags(data[k])])
        if not active:
            global_tags = merge(['no people', 'empty scene'] + global_tags)
        negative = rules.clean_tags(base_negative, 'base_negative', []) + tags(data['negative_style'])
        if not active:
            negative += ['people', 'person', 'crowd']
        global_pos = ', '.join(global_tags)
        return (global_pos, ', '.join(unique(negative)), *(
            ', '.join(merge(tags(data[f'character_{s}']) + global_tags)) if s in active else '' for s in SLOTS))
