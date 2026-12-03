from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULES = {
    'authentication': 'test_authentication.py',
    'buckets': 'test_buckets.py',
    'objects': 'test_objects.py',
    'unsupported_s3': 'test_unsupported_s3.py',
}

def run_rest(selection=None):
    requested = [item.strip() for item in selection.split(',')] if selection else list(MODULES)
    unknown = sorted(set(requested) - set(MODULES))
    if unknown:
        raise ValueError(f'Unknown REST module(s): {", ".join(unknown)}. Valid: {", ".join(MODULES)}')
    reports = ROOT / 'reports' / 'rest'
    reports.mkdir(parents=True, exist_ok=True)
    paths = [str(ROOT / 'rest_automation' / 'test_cases' / MODULES[item]) for item in requested]
    return subprocess.run([sys.executable, '-m', 'pytest', '-v', '--junitxml=' + str(reports / 'results.xml'), *paths], cwd=ROOT).returncode
