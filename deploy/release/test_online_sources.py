"""Separate source operations preserve dependency packs and bind current tooling."""
import copy
import json
from pathlib import Path
import shutil
import unittest
from unittest.mock import patch
import source_delivery
from distribution import file_entry
import test_online


class OnlineSourceDeliveryTests(unittest.TestCase):
    def setUp(self):
        fixture = test_online.OnlineTests(); fixture.setUp(); self.addCleanup(fixture.doCleanups)
        fixture.package(); self.f = fixture
        self.output = fixture.root / 'source-delivery'

    def prepare(self):
        operation = getattr(source_delivery, 'prepare_online_sources', None)
        self.assertIsNotNone(operation, 'Missing separate online source-delivery operation')
        return operation(self.f.f.root, self.f.out,
                         self.f.root/'delivery-tools-source.tar.gz', self.output,
                         access_mode='authenticated-draft')

    def test_separate_operation_preserves_dependency_bytes_and_binds_operator(self):
        receipt = self.prepare()
        for name, row in self.f.f.index['files'].items():
            self.assertEqual(file_entry(self.output/name), row)
        self.assertEqual((self.output/'sources-manifest.json').read_bytes(),
                         (self.f.f.root/'sources-manifest.json').read_bytes())
        self.assertTrue(receipt['complete'])
        self.assertEqual(receipt['access_mode'], 'authenticated-draft')
        self.assertEqual(receipt['operator_sha256'], file_entry(self.f.out/'delivery-tools.json')['sha256'])
        self.assertEqual(source_delivery.validate_sources(self.output), self.f.f.index)

    def test_missing_or_changed_dependency_pack_stops_source_receipt(self):
        name = next(iter(self.f.f.index['files']))
        (self.f.f.root/name).unlink()
        with self.assertRaises((ValueError, OSError)): self.prepare()
        self.assertFalse((self.output/'source-delivery-receipt.json').exists())

    def test_tampered_or_missing_matching_tooling_source_is_refused(self):
        self.prepare()
        path = self.output/'delivery-tools-source.tar.gz'
        path.write_bytes(path.read_bytes()+b'changed')
        with self.assertRaises(ValueError): source_delivery.validate_sources(self.output)
        path.unlink()
        with self.assertRaises((ValueError, OSError)): source_delivery.validate_sources(self.output)

    def test_routine_receipt_check_never_opens_dependency_payloads(self):
        self.prepare()
        # Removing payloads must not affect a metadata-only receipt check.
        for path in self.output.glob('dependency-sources-*.tar.gz'): path.unlink()
        (self.output/'delivery-tools-source.tar.gz').unlink()
        check = getattr(source_delivery, 'validate_source_receipt', None)
        self.assertIsNotNone(check, 'Missing bounded source receipt verifier')
        with patch.object(source_delivery, 'reconstructed_sources', side_effect=AssertionError('source payload access')):
            self.assertTrue(check(self.output, self.f.out)['complete'])
        receipt = self.output/'source-delivery-receipt.json'
        value=json.loads(receipt.read_text()); value['operator_sha256']='f'*64
        receipt.write_text(json.dumps(value))
        with self.assertRaises(ValueError): check(self.output, self.f.out)

    def test_source_image_and_original_pack_hash_mismatch_fail_closed(self):
        self.prepare()
        reference=self.output/'source-reference.json'
        original=json.loads(reference.read_text())
        for mutate in [lambda x:x['candidate']['images'].update(api='sha256:'+'f'*64),
                       lambda x:next(iter(x['packs'].values())).update(sha256='f'*64)]:
            value=copy.deepcopy(original); mutate(value); reference.write_text(json.dumps(value))
            with self.assertRaises(ValueError): source_delivery.validate_sources(self.output)


class OnlineToolSourceTests(unittest.TestCase):
    def test_exact_commit_export_refuses_changed_frozen_runtime_bytes(self):
        import subprocess
        import tempfile
        import delivery_tools as tools
        build=getattr(tools, 'build_online_tools', None)
        self.assertIsNotNone(build, 'Missing online-native trusted tooling export')
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); repo=root/'repo'; repo.mkdir()
            source=Path(__file__).resolve().parents[2]
            for name in tools.ONLINE_FILES-tools.GENERATED:
                path=repo/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes((source/name).read_bytes())
            def git(*args): return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
            git('init','-q');git('add','.');git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','source')
            revision=git('rev-parse','HEAD')
            candidate={'version':'0.1.2','revision':'a'*40,'platform':'linux/amd64',
                'images':{r:{'id':'sha256:'+'1'*64} for r in ['api','web','tools']},
                'reference_images':{r:{'id':'sha256:'+'2'*64} for r in ['postgres','caddy']}}
            frozen={name:file_entry(repo/name) for name in tools.RUNTIME_FILES}
            metadata=build(repo,revision,candidate,frozen,root/'operator')
            self.assertEqual(metadata['maintainer_revision'],revision)
            self.assertEqual((root/'operator/SOURCE_REVISION').read_text().strip(),'a'*40)
            self.assertTrue((root/'delivery-tools-source.tar.gz').is_file())
            changed=copy.deepcopy(frozen); changed['deploy/self-host/entrypoint.py']['sha256']='f'*64
            with self.assertRaises(ValueError):build(repo,revision,candidate,changed,root/'bad')
            self.assertFalse((root/'bad').exists())
