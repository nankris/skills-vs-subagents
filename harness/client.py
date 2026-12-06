"""OpenAI-compatible client with durable, parameter-complete JSONL caching."""
import hashlib
import json
import os
from pathlib import Path
import time

import requests

DEFAULT_BACKENDS = {
    'cheap': {'base_url': 'http://127.0.0.1:8081/v1', 'model': os.environ.get('CHEAP_MODEL', 'qwen3-0.6b')},
    'strong': {'base_url': 'http://127.0.0.1:8082/v1', 'model': os.environ.get('STRONG_MODEL', 'qwen3-4b')},
}


def canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def fingerprint(value: object) -> str:
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class ModelClient:
    """One serial writer per cache; use separate caches for parallel runners."""

    def __init__(self, base_url: str, model: str, cache: Path, timeout: float = 300, retries: int = 2):
        self.base_url, self.model = base_url.rstrip('/'), model
        self.cache, self.timeout, self.retries = Path(cache), timeout, retries
        self.entries = {}
        self.cache.parent.mkdir(parents=True, exist_ok=True)
        if self.cache.exists():
            # A crash can leave a partial final line. Repair only that tail.
            data = self.cache.read_bytes()
            offset = 0
            for index, line in enumerate(data.splitlines(keepends=True)):
                try:
                    item = json.loads(line)
                    self.entries[item['key']] = item
                except (ValueError, KeyError):
                    if offset + len(line) != len(data):
                        raise ValueError(f'Corrupt cache record {index + 1} in {cache}')
                    with self.cache.open('r+b') as stream:
                        stream.truncate(offset)
                    break
                offset += len(line)
            else:
                if data and not data.endswith(b'\n'):
                    with self.cache.open('ab') as stream:
                        stream.write(b'\n')
        # Ignore ambient proxy/credential settings: local requests need neither.
        self.session = requests.Session()
        self.session.trust_env = False

    def complete(self, messages: list[dict], params: dict) -> dict:
        request = dict(base_url=self.base_url, model=self.model, messages=messages, params=params)
        key = fingerprint(request)
        if key in self.entries:
            return {**self.entries[key], 'cache_hit': True}
        started = time.perf_counter()
        for attempt in range(self.retries + 1):
            call_start = time.perf_counter()
            try:
                response = self.session.post(self.base_url + '/chat/completions',
                            json={'model': self.model, 'messages': messages, **params}, timeout=self.timeout)
                response.raise_for_status()
                data = response.json()
                content = data['choices'][0]['message']['content']
                if not isinstance(content, str):
                    raise ValueError('Completion content must be text')
                item = dict(key=key, request=request, response=data, output=content,
                    latency_s=time.perf_counter()-started,
                    successful_attempt_latency_s=time.perf_counter()-call_start,
                    attempts=attempt+1, cache_hit=False)
                # Commit inference before verification/result writing for cheap crash recovery.
                with self.cache.open('a') as stream:
                    stream.write(canonical(item)+'\n'); stream.flush(); os.fsync(stream.fileno())
                self.entries[key] = item
                return item
            except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
                retryable = not isinstance(exc, requests.HTTPError) or response.status_code in (408,429) or response.status_code >= 500
                if attempt == self.retries or not retryable:
                    raise RuntimeError(f'Inference failed after {attempt + 1} attempt(s): {exc}') from exc
                time.sleep(2 ** attempt)
        raise AssertionError('Unreachable')
