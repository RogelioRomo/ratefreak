"""Measured runner capacity and disposable, job-owned BuildKit resources."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess

BUDGET_FIELDS = ('candidate_bytes', 'source_bytes', 'baseline_bytes', 'build_workspace_bytes')
OWNER_PATTERN = r'ratefreak-release-[1-9][0-9]*-[1-9][0-9]*-[a-f0-9]{12}'


def check_capacity(path: Path, required_bytes: int) -> dict:
    if type(required_bytes) is not int or required_bytes <= 0:
        raise ValueError('A positive measured capacity budget is required.')
    available = shutil.disk_usage(path).free
    receipt = {'available_bytes': available, 'required_bytes': required_bytes}
    if available < required_bytes:
        raise ValueError(f'Insufficient runner capacity: {available} available, {required_bytes} required bytes.')
    return receipt


class CapacityPolicy:
    """A measured peak envelope, applied conservatively at each boundary."""
    def __init__(self, profile: Path, receipt: Path):
        data = json.loads(profile.read_text())
        if not isinstance(data, dict) or set(data) != {'format', 'measurement', *BUDGET_FIELDS} or type(data['format']) is not int or data['format'] != 1:
            raise ValueError('Invalid measured capacity profile.')
        measurement = data['measurement']
        if not isinstance(measurement, dict) or set(measurement) != {'revision', 'method', 'measured_at'} or not all(isinstance(v,str) and 0 < len(v) <= 200 for v in measurement.values()) or not re.fullmatch('[a-f0-9]{40}',measurement['revision']):
            raise ValueError('Capacity profile requires a measurement method, date and full source revision.')
        if any(type(data[k]) is not int or data[k] < 0 for k in BUDGET_FIELDS) or not all(data[k] > 0 for k in ('candidate_bytes','build_workspace_bytes')):
            raise ValueError('Invalid measured capacity components.')
        self.record = {'format': 1, 'measurements': data, 'required_bytes': (sum(data[k] for k in BUDGET_FIELDS)*6+4)//5, 'checks': []}
        self.receipt = receipt

    def check(self, phase: str, path: Path) -> dict:
        if phase not in {'build','finalization','baseline'}:
            raise ValueError('Unknown capacity boundary.')
        available = shutil.disk_usage(path).free
        required = self.record['required_bytes']
        row = {'phase': phase, 'available_bytes': available, 'required_bytes': required, 'sufficient': available >= required}
        self.record['checks'].append(row)
        self.receipt.parent.mkdir(parents=True,exist_ok=True)
        temporary = self.receipt.with_suffix('.tmp')
        temporary.write_text(json.dumps(self.record,sort_keys=True,indent=2)+'\n')
        temporary.replace(self.receipt)
        if not row['sufficient']:
            raise ValueError(f'Insufficient runner capacity at {phase}: {available} available, {required} required bytes.')
        return row


def _owned(builder_name: str, task_directory: Path) -> Path:
    parent = Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
    task = task_directory.absolute()
    if not re.fullmatch(OWNER_PATTERN,builder_name) or task.name != builder_name or task.parent != parent or task.is_symlink() or not task.is_dir():
        raise ValueError('Refusing cleanup of unowned runner resources.')
    marker = task/'owner.json'
    if marker.is_symlink() or not marker.is_file() or marker.stat().st_size > 1024 or json.loads(marker.read_text()) != {'builder':builder_name}:
        raise ValueError('Runner ownership receipt does not match.')
    return task


def cleanup_owned_resources(builder_name: str, task_directory: Path) -> dict:
    task = _owned(builder_name,task_directory)
    # Never prune the shared daemon or delete retained candidate/source outputs.
    subprocess.run(['docker','buildx','rm','--force',builder_name],check=True)
    shutil.rmtree(task)
    return {'builder_removed':True,'scratch_removed':True}


@contextmanager
def disposable_builder():
    run_id, attempt = os.environ['GITHUB_RUN_ID'], os.environ['GITHUB_RUN_ATTEMPT']
    name = f'ratefreak-release-{run_id}-{attempt}-{secrets.token_hex(6)}'
    if not re.fullmatch(OWNER_PATTERN,name):
        raise ValueError('Disposable builder requires a valid hosted job identity.')
    scratch = Path(os.environ['RUNNER_TEMP']).resolve(strict=True)/name
    scratch.mkdir()
    (scratch/'owner.json').write_text(json.dumps({'builder':name})+'\n')
    config = scratch/'buildkitd.toml'
    # Bounded disposable cache only; no remote cache or shared daemon GC.
    config.write_text('[worker.oci]\n  gc = true\n  reservedSpace = "512MB"\n  maxUsedSpace = "2GB"\n  minFreeSpace = "2GB"\n')
    try:
        subprocess.run(['docker','buildx','create','--name',name,'--driver','docker-container','--buildkitd-config',str(config)],check=True)
        yield name,scratch
    finally:
        cleanup_owned_resources(name,scratch)
