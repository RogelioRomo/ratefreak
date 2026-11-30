#!/usr/bin/env python3
"""One-time read-only hosted build measurement; never a release capacity profile."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import shutil
import subprocess
import sys
import time

WORKFLOW = '.github/workflows/release-measurement.yml'
RESERVE = 2 * 1024**3
PHASES = {'initial', 'verification', 'context', 'source-archive', 'cleanup', 'finished', 'unknown'} | {'build-'+role for role in ('api', 'web', 'tools', 'postgres', 'caddy')} | {'save-'+role for role in ('api', 'web', 'tools', 'postgres', 'caddy')}


def filesystems(paths):
    result = {}
    for path in paths:
        path = Path(path).resolve(strict=True)
        result.setdefault(str(path.stat().st_dev), path)
    return result


class DiskTracker:
    def __init__(self, paths, *, usage=shutil.disk_usage):
        self.paths, self.usage, self.records = paths, usage, {}

    def sample(self, phase):
        phase = phase if phase in PHASES else 'unknown'
        minimum = None
        for name, path in self.paths.items():
            usage = self.usage(path)
            row = self.records.setdefault(name, {'path': str(path), 'total_bytes': usage.total, 'initial_free_bytes': usage.free, 'minimum_free_bytes': usage.free, 'peak_growth_bytes': 0, 'samples': 0, 'phases': {}})
            row['samples'] += 1
            row['minimum_free_bytes'] = min(row['minimum_free_bytes'], usage.free)
            row['peak_growth_bytes'] = max(0, row['initial_free_bytes'] - row['minimum_free_bytes'])
            entry = row['phases'].setdefault(phase, {'minimum_free_bytes': usage.free, 'samples': 0})
            entry['samples'] += 1
            entry['minimum_free_bytes'] = min(entry['minimum_free_bytes'], usage.free)
            minimum = usage.free if minimum is None else min(minimum, usage.free)
        if minimum is None:
            raise ValueError('At least one filesystem must be measured.')
        return minimum


def write_report(path, report):
    data = json.dumps(report, sort_keys=True, indent=2)+'\n'
    if len(data.encode()) > 32768:
        raise ValueError('Measurement report exceeds 32 KiB.')
    temporary = path.with_suffix('.tmp')
    temporary.write_text(data)
    temporary.replace(path)


def stop_worker(process):
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


@contextmanager
def measurement_session():
    from registry_workflow import docker_credentials, cleanup_job
    with docker_credentials(anonymous=True):
        try:
            yield
        finally:
            # Aborted workers cannot run their own finally block. Buildx's named
            # builder registration is in this config, so remove it before exit.
            cleanup_job()


def supervise(command, paths, report_path, phase_path, *, reserve=RESERVE, timeout=80*60, interval=1, usage=shutil.disk_usage):
    tracker = DiskTracker(paths, usage=usage)
    started = time.monotonic()
    report = {'format': 1, 'status': 'running', 'measured_at': datetime.now(timezone.utc).isoformat(), 'method': 'filesystem free-space sampling; peaks are sampled lower bounds', 'sample_interval_seconds': interval, 'reserve_bytes': reserve, 'complete_capacity_profile': False, 'unmeasured': ['reviewed source expansion and final packaging', 'published baseline extraction and operational acceptance', 'brief peaks between samples'], 'filesystems': tracker.records}
    process = None
    try:
        if tracker.sample('initial') < reserve:
            report['status'] = 'insufficient-space'
        else:
            process = subprocess.Popen(command, start_new_session=True)
            while True:
                phase = phase_path.read_text() if phase_path.is_file() and phase_path.stat().st_size < 100 else 'unknown'
                free = tracker.sample(phase)
                code = process.poll()
                if free < reserve:
                    report['status'] = 'insufficient-space'; break
                if code is not None:
                    report.update(status='success' if code == 0 else 'failed', worker_exit_code=code); break
                if time.monotonic()-started >= timeout:
                    report['status'] = 'timeout'; break
                report['elapsed_seconds'] = round(time.monotonic()-started, 3)
                write_report(report_path, report)
                time.sleep(interval)
    finally:
        if process is not None and process.poll() is None:
            stop_worker(process)
        if report['status'] == 'running':
            report['status'] = 'interrupted'
        tracker.sample('finished')
        report['elapsed_seconds'] = round(time.monotonic()-started, 3)
        write_report(report_path, report)
    return report


def worker(root, phase_path, details_path):
    from prepare import SERVICES, REFERENCE_SERVICES, export_context, build_command, save_image, source_archive
    from runner_storage import disposable_builder
    from versioning import read_identity
    identity = read_identity(root)
    identity['official'] = False
    details = {'revision': identity['revision'], 'version': identity['version'], 'official': False, 'archives': {}}
    def phase(name):
        phase_path.write_text(name)
    with disposable_builder() as (builder, scratch):
        phase('verification')
        subprocess.run([sys.executable, str(root/'deploy/release/verify.py'), '--report-directory', str(scratch/'raw'), '--public-report-directory', str(scratch/'reports')], cwd=root, check=True)
        phase('context')
        context = scratch/'source'; export_context(root, identity['revision'], context)
        (context/'.build-identity.json').write_text(json.dumps(identity)+'\n')
        for role in (*SERVICES, *REFERENCE_SERVICES):
            # Measurement tags and labels can never be mistaken for accepted release images.
            image = 'ratefreak-measurement-'+role+':'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
            phase('build-'+role)
            command = build_command(context, role, image, identity, builder)
            command = ['RATEFREAK_OFFICIAL=false' if item == 'RATEFREAK_OFFICIAL=true' else item for item in command]
            subprocess.run(command, cwd=context, check=True)
            phase('save-'+role)
            archive = scratch/(role+'.tar.gz'); save_image(image, archive)
            details['archives'][role] = archive.stat().st_size
        phase('source-archive')
        source_archive(root, scratch/'installation.tar.gz')
        details['installation_source_bytes'] = (scratch/'installation.tar.gz').stat().st_size
        write_report(details_path, details)
        phase('cleanup')


def main(command):
    from registry_workflow import GitHub, context
    root = Path(__file__).resolve().parents[2]
    if command == 'guard':
        context(GitHub(os.environ['GITHUB_TOKEN']), workflow_path=WORKFLOW)
        return 0
    report_path = Path(os.environ['RUNNER_TEMP'])/'ratefreak-storage-measurement.json'
    if command == 'summary':
        if not report_path.is_file():
            print('No measurement report was produced. Check the preceding failure.'); return 0
        if report_path.stat().st_size > 32768:
            raise ValueError('Oversized measurement report.')
        data = report_path.read_text(); json.loads(data)
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as summary:
            summary.write('## Build storage measurement\n\nSampled build evidence only; this is not a complete release capacity profile.\n\n```json\n'+data+'```\n')
        return 0
    if os.environ.get('GITHUB_ACTIONS') != 'true' or os.environ.get('GITHUB_REPOSITORY') != 'RogelioRomo/ratefreak':
        raise ValueError('Measurement builds run only in the authorized hosted workflow.')
    phase_path = Path(os.environ['RUNNER_TEMP'])/'ratefreak-measurement-phase'
    details_path = Path(os.environ['RUNNER_TEMP'])/'ratefreak-storage-details.json'
    if command == 'worker':
        worker(root, phase_path, details_path); return 0
    from versioning import git
    if git(root, 'rev-parse', 'HEAD') != os.environ['GITHUB_SHA']:
        raise ValueError('Measurement checkout differs from the dispatched revision.')
    docker_root = subprocess.check_output(['docker', 'info', '--format', '{{.DockerRootDir}}'], text=True).strip()
    paths = filesystems([root, Path(os.environ['RUNNER_TEMP']), Path(docker_root)])
    report = None
    try:
        with measurement_session():
            report = supervise([sys.executable, str(Path(__file__).resolve()), 'worker'], paths, report_path, phase_path)
    except BaseException:
        if report is not None:
            report['status'] = 'cleanup-failed'
            write_report(report_path, report)
        raise
    report.update(revision=os.environ['GITHUB_SHA'], run_id=os.environ['GITHUB_RUN_ID'], run_attempt=os.environ['GITHUB_RUN_ATTEMPT'])
    if report['status'] == 'success' and details_path.is_file() and details_path.stat().st_size <= 32768:
        report['build'] = json.loads(details_path.read_text())
    write_report(report_path, report)
    return 0 if report['status'] == 'success' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['guard', 'measure', 'worker', 'summary'])
    sys.exit(main(parser.parse_args().command))
