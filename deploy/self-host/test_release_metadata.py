"""Online metadata readers remain usable without any image archive loader."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class MetadataBoundaryTests(unittest.TestCase):
    def test_neutral_reader_runs_in_isolation_and_rejects_duplicate_or_linked_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            module = ROOT / 'deploy/self-host/release_metadata.py'
            self.assertTrue(module.is_file(), 'Online readers need a neutral metadata module')
            shutil.copyfile(module, root / module.name)
            program = '''from pathlib import Path
from release_metadata import read_manifest, regular_file, VERSION
root = Path('.')
assert read_manifest(root/'good.json') == {'format': 2}
assert regular_file(root, 'good.json') == root/'good.json'
assert VERSION.fullmatch('0.1.2')
for name in ['duplicate.json', 'linked.json', 'array.json']:
    try: read_manifest(root/name)
    except ValueError: pass
    else: raise AssertionError('accepted unsafe metadata: '+name)
for name in ['../good.json', '/good.json', 'sub/good.json']:
    try: regular_file(root, name)
    except ValueError: pass
    else: raise AssertionError('accepted unsafe artifact path')
'''
            (root / 'good.json').write_text('{"format":2}')
            (root / 'duplicate.json').write_text('{"format":2,"format":1}')
            (root / 'array.json').write_text('[]')
            (root / 'linked.json').symlink_to(root / 'good.json')
            result = subprocess.run([sys.executable, '-B', '-c', program], cwd=root,
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_operator_refuses_retired_loader_before_any_instance_access(self):
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'deploy/self-host/ratefreak.py'),
            '--instance-dir', '/nonexistent-instance', 'load-release', '--help'],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn('invalid choice', result.stderr)

    def test_verifier_refuses_retired_installation_commands(self):
        for command in ['verify', 'verify-release', 'verify-publication']:
            with self.subTest(command=command):
                result = subprocess.run([sys.executable, '-B', str(ROOT / 'deploy/release/bundle.py'),
                    command, '--help'], capture_output=True, text=True)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn('invalid choice', result.stderr)


if __name__ == '__main__':
    unittest.main()
