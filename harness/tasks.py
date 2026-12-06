"""Task loading and public-only prompts shared by all three experiments."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ('math', 'code', 'digest')


def load_tasks(path: Path | None = None) -> list[dict]:
    """Load the versioned, original benchmark, including private references."""
    source = path or os.environ.get('TASK_SUITE')
    if not source:
        raise SystemExit('Set TASK_SUITE to the original task suite JSONL file.')
    source = Path(source)
    tasks = [json.loads(line) for line in source.read_text().splitlines() if line.strip()]
    if len({t['id'] for t in tasks}) != len(tasks):
        raise ValueError('Duplicate task IDs')
    return tasks


def select_tasks(tasks: list[dict], categories: list[str], limit: int | None) -> list[dict]:
    """Interleave categories so a three-task smoke test covers all categories."""
    groups = [[t for t in tasks if t['category'] == c] for c in categories]
    ordered = [group[i] for i in range(max(map(len, groups), default=0))
               for group in groups if i < len(group)]
    return ordered if limit is None else ordered[:limit]


def build_messages(task: dict) -> list[dict]:
    """Never expose references, hidden tests, or expected numeric answers."""
    prompt = task['prompt']
    if task['category'] == 'math':
        prompt += '\nFinish with a line: Answer: <number> (decimal, no units).'
    elif task['category'] == 'code':
        prompt += '\nSignature: ' + task['signature'] + '\nDocstring: ' + task['docstring']
        prompt += '\nPublic examples:\n' + '\n'.join(
            f"{task['function']}(*{test['args']!r}) == {test['expected']!r}"
            for test in task['public_tests'])
        prompt += '\nReturn the complete function in one Python code block. Use only the standard library.'
    else:
        prompt += '\nFictional news items:\n' + '\n'.join(task['items'])
        prompt += '\nConstraints (all required):\n' + '\n'.join(task['constraint_text'])
        prompt += '\nReturn only the JSON object, without Markdown fences or commentary.'
    return [{'role': 'system', 'content': 'Solve the task carefully and follow the output requirements.'},
            {'role': 'user', 'content': prompt}]
