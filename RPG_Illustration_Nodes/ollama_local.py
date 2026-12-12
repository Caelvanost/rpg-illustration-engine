"""Loopback-only Ollama client and strict flat-string schemas. No extra dependencies."""
import base64
import io
import json
import urllib.request
import urllib.error
from urllib.parse import urlsplit
from PIL import Image
from .prompts import parse_object


def schema_for(keys):
    return {'type': 'object', 'properties': {k: {'type': 'string'} for k in keys},
            'required': list(keys), 'additionalProperties': False}


def check_object(raw, keys):
    obj = parse_object(raw)
    if set(obj) != set(keys) or any(not isinstance(v, str) for v in obj.values()):
        missing = sorted(set(keys) - set(obj))
        extra = sorted(set(obj) - set(keys))
        raise ValueError(f'Schema mismatch: missing={missing}, extra={extra}; all values must be strings.')
    return obj


def image_bytes(image):
    if image.ndim != 4 or image.shape[0] != 1 or image.shape[-1] != 3:
        raise ValueError('Expected one RGB IMAGE tensor.')
    arr = (image[0].detach().cpu().float().clamp(0, 1) * 255).round().byte().numpy()
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format='PNG')
    return buf.getvalue()


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def endpoint(url):
    p = urlsplit(url.strip())
    if (p.scheme != 'http' or p.hostname not in ('127.0.0.1', 'localhost', '::1')
            or p.username or p.password or p.query or p.fragment or p.path not in ('', '/')):
        raise ValueError('RPG Ollama: use a local HTTP server, e.g. http://127.0.0.1:11434.')
    return url.strip().rstrip('/') + '/api/generate'


def post(config, payload):
    request = urllib.request.Request(endpoint(config['url']), data=json.dumps(payload).encode('utf-8'),
                                     headers={'Content-Type': 'application/json'}, method='POST')
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=config['timeout_seconds']) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'Ollama HTTP {e.code}: {e.read(1024).decode("utf-8", "replace")}') from e
    except (OSError, urllib.error.URLError, ValueError) as e:
        raise RuntimeError(f'Ollama local request failed: {e}') from e


def generate(config, system, prompt, keys, images=(), stage='Ollama'):
    """Returns a verified object and statistics; bounded retries, no silent repairs."""
    schema = schema_for(keys)
    model = config['model'].strip()
    endpoint(config['url'])
    if not model or model.lower().endswith(('-cloud', ':cloud')):
        raise ValueError('RPG Ollama: select an installed local model, not a cloud model.')
    encoded = [base64.b64encode(x).decode('ascii') for x in images]
    lines = []
    last_error = ''
    for i in range(config['max_retries'] + 1):
        # Retry with a changed seed and a larger output budget only on truncation.
        opts = {'num_ctx': config['num_ctx'], 'num_predict': config['num_predict'],
                'temperature': config['temperature'] if i == 0 else 0.1,
                'top_p': config['top_p'], 'seed': (config['seed'] + i) % 2147483648}
        if i and 'length' in last_error:
            opts['num_predict'] = min(config['num_ctx'] // 2, config['num_predict'] * 2)
            opts['num_predict'] = max(opts['num_predict'], config['num_predict'])
        payload = {'model': model, 'system': system, 'prompt': prompt + '\nReturn exactly these string keys: ' + ', '.join(keys)
                   + ('\nPrevious response failed validation. Return a complete concise object.' if i else ''),
                   'format': schema, 'stream': False, 'think': False, 'keep_alive': 0, 'options': opts}
        if encoded:
            payload['images'] = encoded
        try:
            r = post(config, payload)
            if not isinstance(r, dict):
                raise ValueError('Unexpected Ollama response type.')
            reason = r.get('done_reason', 'unknown')
            lines.append(f'{stage} attempt {i+1}: images={len(encoded)}, done_reason={reason}, '
                         f'input_tokens={r.get("prompt_eval_count", "?")}, output_tokens={r.get("eval_count", "?")}, '
                         f'num_ctx={opts["num_ctx"]}, num_predict={opts["num_predict"]}, '
                         f'seconds={r.get("total_duration", 0)/1e9:.2f}')
            counts = (r.get('prompt_eval_count'), r.get('eval_count'))
            if all(isinstance(v, int) for v in counts) and sum(counts) >= .9 * opts['num_ctx']:
                lines.append(f'{stage}: reported token count approaches context capacity; inspect num_ctx. This is not proof of truncation.')
            if not r.get('done') or reason == 'length':
                raise ValueError(f'Incomplete Ollama response (done_reason={reason}).')
            obj = check_object(r.get('response', ''), keys)
            return obj, '\n'.join(lines)
        except (ValueError, RuntimeError, TypeError, AttributeError) as e:
            last_error = str(e)
            lines.append(f'{stage} attempt {i+1} rejected: {last_error}')
    raise ValueError('RPG Ollama: no valid response.\n' + '\n'.join(lines))


class RPGOllamaSettings:
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {
            'url': ('STRING', {'default': 'http://127.0.0.1:11434'}),
            'model': ('STRING', {'default': 'qwen3-vl:8b-instruct'}),
            'num_ctx': ('INT', {'default': 16384, 'min': 2048, 'max': 65536, 'step': 1024}),
            'num_predict': ('INT', {'default': 4096, 'min': 256, 'max': 16384, 'step': 256}),
            'temperature': ('FLOAT', {'default': .1, 'min': 0., 'max': 1., 'step': .05}),
            'top_p': ('FLOAT', {'default': .9, 'min': 0., 'max': 1., 'step': .05}),
            'vlm_seed': ('INT', {'default': 42, 'min': 0, 'max': 2147483647}),
            'max_retries': ('INT', {'default': 2, 'min': 0, 'max': 4}),
            'timeout_seconds': ('INT', {'default': 300, 'min': 30, 'max': 1800, 'step': 30}),
        }}
    RETURN_TYPES = ('RPG_OLLAMA_CONFIG',)
    RETURN_NAMES = ('config',)
    FUNCTION = 'settings'
    CATEGORY = 'RPG Illustration/VLM'
    def settings(self, **kw):
        endpoint(kw['url'])
        if kw['num_predict'] >= kw['num_ctx']:
            raise ValueError('num_predict must be smaller than num_ctx.')
        return ({**kw, 'seed': kw['vlm_seed']},)


class RPGOllamaGenerate:
    """Optional standalone helper; specialized analyzers call the same client."""
    @classmethod
    def INPUT_TYPES(cls):
        return {'required': {'config': ('RPG_OLLAMA_CONFIG',),
                             'system': ('STRING', {'multiline': True, 'default': ''}),
                             'prompt': ('STRING', {'multiline': True, 'default': ''}),
                             'keys': ('STRING', {'default': 'description'})},
                'optional': {'images': ('IMAGE',)}}
    RETURN_TYPES = ('STRING', 'STRING')
    RETURN_NAMES = ('json', 'report')
    FUNCTION = 'run'
    CATEGORY = 'RPG Illustration/VLM'
    def run(self, config, system, prompt, keys, images=None):
        keys = [x.strip() for x in keys.split(',') if x.strip()]
        if not keys or len(set(keys)) != len(keys):
            raise ValueError('Supply unique comma-separated JSON keys.')
        imgs = [] if images is None else [image_bytes(x.unsqueeze(0)) for x in images]
        result, report = generate(config, system, prompt, keys, imgs)
        return json.dumps(result, ensure_ascii=False, indent=2), report
