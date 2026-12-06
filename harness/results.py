"""Atomic artifacts with stable identifiers for offline reuse."""
import csv
import json
from pathlib import Path


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
    temporary.replace(path)


def write_results(directory: Path, rows: list[dict], manifest: dict) -> None:
    write_json(directory / 'results.json', rows)
    write_json(directory / 'manifest.json', manifest)
    temporary = directory / 'results.csv.tmp'
    with temporary.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else [])
        writer.writeheader()
        writer.writerows({k: json.dumps(v) if isinstance(v,(dict,list)) else v for k,v in row.items()} for row in rows)
    temporary.replace(directory / 'results.csv')
