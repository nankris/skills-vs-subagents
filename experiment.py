"""Compound task construction, four treatment arms, and harness integration."""
import json
from pathlib import Path
import re
import sys
import time

ROOT = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
from harness.client import ModelClient, DEFAULT_BACKENDS, fingerprint
from harness.tasks import load_tasks, build_messages, CATEGORIES
from harness import verifiers
from harness.verifiers import strip_thinking
from harness.results import write_json, write_results

CAPS = dict(math=400, code=600, digest=500)
ARMS = ('A', 'B', 'C', 'D')
SECTIONS = 'Return three sections headed exactly ### Part 1, ### Part 2, and ### Part 3.'


def skills():
    return {c: (ROOT / 'skills' / c / 'SKILL.md').read_text() for c in CATEGORIES}


def skill_index():
    return '\n'.join(f'{c}: ' + re.search(r'^description: (.+)$', s, re.M)[1] for c, s in skills().items())


def compound_tasks(source=None, n=20):
    tasks = load_tasks(source)
    if n > 20:  # v2: 20 extra math/code/digest parts (tasks/suite_v2_extra.jsonl)
        tasks = tasks + load_tasks(ROOT / 'tasks' / 'suite_v2_extra.jsonl')
    by_id = {t['id']: t for t in tasks}
    result = []
    for i in range(1, n + 1):
        parts = [by_id[f'{c}_{i:02d}'] for c in CATEGORIES]
        prompts = [build_messages(p)[1]['content'] for p in parts]
        result.append(dict(id=f'compound_{i:02d}', parts=parts,
                           prompt="Today's jobs:\n" + '\n\n'.join(f'({n}) {p}' for n, p in enumerate(prompts, 1))))
    return result


def parse_sections(text):
    """Ignore headings inside fences; ambiguous duplicate sections fail closed."""
    sections, current, fence, buffer, duplicate = {}, None, None, [], set()
    def save():
        if current is not None:
            if current in sections:
                duplicate.add(current)
            sections[current] = '\n'.join(buffer).strip()
    for line in strip_thinking(text).splitlines():
        marker = re.match(r'^\s*(`{3,}|~{3,})', line)
        if marker:
            if fence is None:
                fence = marker[1][0]
            elif marker[1][0] == fence:
                fence = None
        match = None if fence else re.match(r'^\s*#{1,6}\s+Part\s+([123])\b[^\n]*$', line, re.I)
        if match:
            save()
            current, buffer = int(match[1]), []
        elif current is not None:
            buffer.append(line)
    save()
    for n in duplicate:
        sections.pop(n, None)
    return sections


def json_list(text):
    text = strip_thinking(text)
    text = re.sub(r'^```(?:json)?\s*\n(.*?)\n```\s*$', r'\1', text, flags=re.S | re.I)
    try:
        value = json.loads(text)
        return value if isinstance(value, list) else None
    except ValueError:
        return None


def grade(task, output):
    sections = parse_sections(output)
    return {p['category']: verifiers.verify(p, sections[i]) if sections.get(i) else
            {'pass': False, 'score': 0, 'checks': {'section_present': False}}
            for i, p in enumerate(task['parts'], 1)}


def execute(task, arm, client, model, sampling=None):
    calls, diagnostics = [], {}
    started = time.perf_counter()
    def call(stage, system, user, cap):
        params = dict(temperature=0, max_tokens=cap, chat_template_kwargs={'enable_thinking': False})
        if sampling:  # v2 sampled runs, e.g. {'temperature': 0.7, 'seed': 1}
            params.update(sampling)
        response = client.complete([{'role': 'system', 'content': system}, {'role': 'user', 'content': user}], params)
        usage = response['response'].get('usage', {})
        if 'prompt_tokens' not in usage or 'completion_tokens' not in usage:
            raise ValueError('Server omitted token usage; cannot report costs accurately')
        calls.append(dict(stage=stage, key=response['key'], prompt_tokens=usage['prompt_tokens'],
                          completion_tokens=usage['completion_tokens'], latency_s=response['latency_s'],
                          successful_attempt_latency_s=response['successful_attempt_latency_s'],
                          attempts=response['attempts'], cache_hit=response['cache_hit'],
                          output=response['output'], finish_reason=response['response']['choices'][0].get('finish_reason')))
        return response['output']
    generic = 'Solve the tasks carefully and follow the output requirements. ' + SECTIONS
    if arm == 'A':
        output = call('answer', generic, task['prompt'], 1400)
    elif arm == 'B':
        selected = call('select', 'Select skills to load. Return only a JSON list of skill names.\n' + skill_index(), task['prompt'], 400)
        requested = json_list(selected)
        # Lenient: accept 'math' or 'math: description' (small models echo the index line).
        names = [x.split(':')[0].strip().lower() if isinstance(x, str) else x for x in (requested or [])]
        loaded = list(dict.fromkeys(x for x in names if isinstance(x, str) and x in skills()))
        diagnostics.update(requested_skills=requested, loaded_skills=loaded, selection_parse_error=requested is None,
                           unknown_skills=[x for x in names if not isinstance(x, str) or x not in skills()])
        output = call('answer', generic + '\n\n' + '\n\n'.join(skills()[s] for s in loaded), task['prompt'], 1400)
    elif arm in ('C', 'D'):
        split = call('split', 'Split the request into exactly three tasks. Return only a JSON list of {"part": 1, "type": "math", "prompt": "complete standalone task"}. Use parts 1,2,3 and types math,code,digest respectively. Preserve all task details.', task['prompt'], 1200)
        parsed = json_list(split)
        valid, errors = {}, []
        for item in parsed or []:
            if not isinstance(item, dict) or type(item.get('part')) is not int or item['part'] not in (1,2,3):
                errors.append('invalid item'); continue
            n = item['part']
            if n in valid:
                errors.append(f'duplicate part {n}'); valid[n] = None; continue
            if item.get('type') != CATEGORIES[n-1] or not isinstance(item.get('prompt'), str) or not item['prompt'].strip():
                errors.append(f'invalid part {n}'); valid[n] = None; continue
            valid[n] = item
        diagnostics.update(split=parsed, split_errors=errors, split_parse_error=parsed is None)
        outputs = {}
        for n, category in enumerate(CATEGORIES, 1):
            item = valid.get(n)
            # No silent repair with the original prompt: split failures are measured.
            if item:
                outputs[n] = call(f'subagent_{n}', skills()[category], item['prompt'], CAPS[category])
        merged = '\n\n'.join(f'### Part {n}\n{outputs[n]}' for n in sorted(outputs))
        diagnostics.update(subagent_outputs=outputs, premerge_grades=grade(task, merged))
        output = call('merge', 'Merge the supplied subagent results into the final answer to the original request. '
                      'You may rewrite to satisfy the request. ' + SECTIONS,
                      'Original request:\n' + task['prompt'] + '\n\nSubagent results:\n' + merged, 1600) if arm == 'C' else merged
    else:
        raise ValueError(arm)
    grades = grade(task, output)
    passed = sum(g['pass'] for g in grades.values())
    return dict(task_id=task['id'], model=model, arm=arm, full_pass=passed == 3, parts_passed=passed,
                grades=grades, output=output, diagnostics=diagnostics, calls=calls, total_calls=len(calls),
                prompt_tokens=sum(c['prompt_tokens'] for c in calls), completion_tokens=sum(c['completion_tokens'] for c in calls),
                wall_seconds=sum(c['latency_s'] for c in calls), execution_wall_seconds=time.perf_counter()-started,
                cache_hits=sum(c['cache_hit'] for c in calls))
