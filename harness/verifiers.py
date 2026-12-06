"""Deterministic verifiers; scores count independently satisfied checks."""
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import tempfile
import time

NUMBER = r'[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d*)?(?:[eE][-+]?\d+)?|[-+]?\.\d+(?:[eE][-+]?\d+)?'


def strip_thinking(text: str) -> str:
    """Remove complete think spans and discard any unfinished thinking tail."""
    text = re.sub(r'<think>.*?</think>', '', text, flags=re.S | re.I)
    return re.sub(r'<think>.*$', '', text, flags=re.S | re.I).strip()


def extract_number(text: str) -> float | None:
    text = strip_thinking(text)
    lines = re.findall(r'^\s*Answer:\s*(.*?)\s*$', text, re.M | re.I)
    numbers = re.findall(NUMBER, lines[-1] if lines else text)
    try:
        value = float(numbers[-1].replace(',', ''))
        return value if math.isfinite(value) else None
    except (IndexError, ValueError):
        return None


def _result(checks: dict[str, bool], **extra) -> dict:
    return {'pass': bool(checks) and all(checks.values()),
            'score': sum(checks.values()) / len(checks) if checks else 0.0,
            'checks': checks, **extra}


def verify_math(task: dict, answer: str) -> dict:
    value = extract_number(answer)
    good = value is not None and math.isclose(value, task['answer'],
               rel_tol=task.get('rel_tol', 1e-9), abs_tol=task.get('abs_tol', 1e-6))
    return _result({'numeric_answer': good}, extracted_number=value)


def extract_code(answer: str) -> str:
    answer = strip_thinking(answer)
    blocks = re.findall(r'```(?:python|py)?[ \t]*\n(.*?)```', answer, re.S | re.I)
    return blocks[0].strip() if blocks else answer


def verify_code(task: dict, answer: str, timeout: float = 5.0) -> dict:
    tests = task['public_tests'] + task['hidden_tests']
    payload = {'code': extract_code(answer), 'function': task['function'], 'tests': tests,
               'preserve_inputs': task.get('preserve_inputs', False)}
    worker = Path(__file__).with_name('code_worker.py')
    error = None
    scratch = Path(__file__).resolve().parents[1] / '.scratch'
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='eval-code-', dir=scratch) as cwd:
        process = subprocess.Popen([sys.executable, '-I', str(worker)], cwd=cwd,
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                    text=True, start_new_session=True, env={'PATH': os.defpath})
        try:
            out, err = process.communicate(json.dumps(payload), timeout=timeout)
            outcomes = json.loads(out)
            if process.returncode or not isinstance(outcomes, list) or len(outcomes) != len(tests) or any(type(x) is not bool for x in outcomes):
                raise ValueError('Invalid worker response')
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.communicate()
            outcomes, error = [False] * len(tests), 'timeout'
        except (ValueError, json.JSONDecodeError):
            outcomes, error = [False] * len(tests), 'worker_error'
        finally:
            # Also stop descendants left by generated code.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
    n = len(task['public_tests'])
    return _result({f'hidden_{i + 1}': value for i, value in enumerate(outcomes[n:])},
                   public_tests_pass=all(outcomes[:n]), public_checks=outcomes[:n], error=error)


def _contains(text: str, term: str) -> bool:
    return bool(re.search(r'(?<!\w)' + re.escape(term) + r'(?!\w)', text, re.I))


def verify_digest(task: dict, answer: str) -> dict:
    """Strict JSON and explicit lexical constraints; no semantic quality claims."""
    def unique_object(pairs):
        obj = {}
        for key, value in pairs:
            if key in obj:
                raise ValueError('Duplicate JSON key')
            obj[key] = value
        return obj

    try:
        obj = json.loads(strip_thinking(answer), object_pairs_hook=unique_object,
                         parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
        valid = isinstance(obj, dict)
    except (ValueError, TypeError):
        obj, valid = {}, False
    if not valid:
        obj = {}
    title, bullets = obj.get('title'), obj.get('bullets')
    strings = isinstance(bullets, list) and all(isinstance(x, str) for x in bullets)
    body = '\n'.join(bullets) if strings else ''
    all_text = (title if isinstance(title, str) else '') + '\n' + body
    c = task['constraints']
    checks = {'valid_json': valid, 'exact_keys': set(obj) == {'title', 'bullets'},
              'title_string': isinstance(title, str) and bool(title.strip()),
              'title_length': isinstance(title, str) and len(title) <= c['title_max_chars'],
              'bullet_strings': strings and bool(bullets) and all(x.strip() for x in bullets),
              'bullet_count': strings and len(bullets) == c['bullet_count'],
              'word_limit': strings and bool(bullets) and all(len(x.split()) <= c['max_words'] for x in bullets)}
    for term in c['required_terms']:
        checks['required:' + term] = _contains(body, term)
    for term in c['forbidden_terms']:
        checks['forbidden:' + term] = not _contains(all_text, term)
    for i, term in enumerate(c.get('ordered_terms', [])):
        checks[f'position:{i + 1}:{term}'] = strings and i < len(bullets) and _contains(bullets[i], term)
    if 'title_prefix' in c:
        checks['title_prefix'] = isinstance(title, str) and title.startswith(c['title_prefix'])
    return _result(checks, runtime_checks={k: checks[k] for k in ('valid_json', 'bullet_count')})


def verify(task: dict, answer: str) -> dict:
    start = time.perf_counter()
    result = {'math': verify_math, 'code': verify_code, 'digest': verify_digest}[task['category']](task, answer)
    result['verifier_ms'] = (time.perf_counter() - start) * 1000
    return result
