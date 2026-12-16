import hashlib
from pathlib import Path
import tempfile
import unittest
from renew_certificate import openssl, renew


class CertificateRenewalTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.tls = Path(self.temporary.name)
        openssl('req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', 365, '-subj', '/CN=Disposable test CA', '-addext', 'basicConstraints=critical,CA:TRUE', '-keyout', self.tls / 'ca-key.pem', '-out', self.tls / 'ca.pem')
        self.ca_hash = hashlib.sha256((self.tls / 'ca.pem').read_bytes()).hexdigest()

    def test_issue_reuse_and_host_change_preserve_ca(self):
        self.assertTrue(renew(self.tls, '192.0.2.1'))
        original = (self.tls / 'server.pem').read_bytes()
        self.assertFalse(renew(self.tls, '192.0.2.1'))
        self.assertEqual(original, (self.tls / 'server.pem').read_bytes())
        self.assertTrue(renew(self.tls, '192.0.2.2'))
        self.assertTrue(openssl('verify', '-CAfile', self.tls / 'ca.pem', '-verify_ip', '192.0.2.2', self.tls / 'server.pem'))
        self.assertEqual(self.ca_hash, hashlib.sha256((self.tls / 'ca.pem').read_bytes()).hexdigest())
        self.assertEqual(0o600, (self.tls / 'server-key.pem').stat().st_mode & 0o777)

    def test_short_lived_leaf_is_renewed(self):
        renew(self.tls, '192.0.2.1')
        openssl('req', '-new', '-key', self.tls / 'server-key.pem', '-subj', '/CN=expiring', '-out', self.tls / 'short.csr')
        openssl('x509', '-req', '-in', self.tls / 'short.csr', '-CA', self.tls / 'ca.pem', '-CAkey', self.tls / 'ca-key.pem', '-set_serial', 42, '-days', 1, '-out', self.tls / 'server.pem')
        self.assertTrue(renew(self.tls, '192.0.2.1'))
        self.assertTrue(openssl('x509', '-in', self.tls / 'server.pem', '-checkend', 14 * 86400, '-noout'))

    def test_missing_ca_is_not_replaced(self):
        (self.tls / 'ca-key.pem').unlink()
        with self.assertRaises(RuntimeError):
            renew(self.tls, '192.0.2.1')
        self.assertFalse((self.tls / 'ca-key.pem').exists())

    def test_expiring_ca_refuses_issuance(self):
        openssl('req', '-x509', '-key', self.tls / 'ca-key.pem', '-days', 1, '-subj', '/CN=Expiring test CA', '-out', self.tls / 'ca.pem')
        with self.assertRaises(RuntimeError):
            renew(self.tls, '192.0.2.1')
        self.assertFalse((self.tls / 'server.pem').exists())

    def test_mismatched_leaf_key_is_repaired(self):
        renew(self.tls, '192.0.2.1')
        openssl('genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048', '-out', self.tls / 'server-key.pem')
        self.assertTrue(renew(self.tls, '192.0.2.1'))


if __name__ == '__main__':
    unittest.main()
