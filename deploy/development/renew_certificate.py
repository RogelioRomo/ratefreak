#!/usr/bin/env python3
"""Renew a phone-development leaf certificate without replacing its trusted CA."""
import argparse
import fcntl
import ipaddress
import os
from pathlib import Path
import subprocess
import tempfile


def openssl(*args, required=True):
    result = subprocess.run(['openssl', *map(str, args)], capture_output=True, text=True)
    if required and result.returncode:
        raise RuntimeError('OpenSSL certificate operation failed; existing CA was preserved.')
    return result.returncode == 0


def public_key(*args):
    return subprocess.run(['openssl', *map(str, args)], check=True, capture_output=True).stdout


def renew(directory, host):
    host = str(ipaddress.IPv4Address(host))
    tls = Path(directory).resolve()
    if not all((tls / name).is_file() for name in ('ca.pem', 'ca-key.pem')):
        raise RuntimeError('Existing development CA and key are required; no replacement CA was created.')
    tls.chmod(0o700)
    (tls / 'ca-key.pem').chmod(0o600)
    with (tls / 'renew.lock').open('a') as lock:
        os.chmod(tls / 'renew.lock', 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX)
        # Refuse issuance beyond the CA lifetime. CA replacement needs phone trust setup.
        if not openssl('x509', '-in', tls / 'ca.pem', '-checkend', 90 * 86400, '-noout', required=False):
            raise RuntimeError('Development CA expires within 90 days; replace phone trust before renewing.')
        cert, key = tls / 'server.pem', tls / 'server-key.pem'
        if cert.is_file() and key.is_file():
            key.chmod(0o600)
            healthy = (
                public_key('x509', '-in', cert, '-pubkey', '-noout') == public_key('pkey', '-in', key, '-pubout')
                and
                openssl('x509', '-in', cert, '-checkend', 14 * 86400, '-noout', required=False)
                and openssl('verify', '-CAfile', tls / 'ca.pem', '-purpose', 'sslserver', '-verify_ip', host, cert, required=False)
                and openssl('x509', '-in', cert, '-checkhost', 'localhost', '-noout', required=False)
            )
            if healthy:
                return False
        with tempfile.TemporaryDirectory(prefix='renew-', dir=tls) as temporary:
            stage = Path(temporary)
            signing_key = key
            if not key.exists():
                signing_key = stage / 'key.pem'
                openssl('genpkey', '-algorithm', 'RSA', '-pkeyopt', 'rsa_keygen_bits:2048', '-out', signing_key)
                signing_key.chmod(0o600)
            extension = stage / 'extensions'
            extension.write_text('basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\nsubjectAltName=DNS:localhost,IP:127.0.0.1,IP:' + host + '\nauthorityKeyIdentifier=keyid,issuer\n')
            openssl('req', '-new', '-key', signing_key, '-subj', '/CN=RateFreak Phone Development', '-out', stage / 'request.pem')
            openssl('x509', '-req', '-in', stage / 'request.pem', '-CA', tls / 'ca.pem', '-CAkey', tls / 'ca-key.pem', '-set_serial', '0x' + os.urandom(16).hex(), '-days', 90, '-sha256', '-extfile', extension, '-out', stage / 'certificate.pem')
            openssl('verify', '-CAfile', tls / 'ca.pem', '-purpose', 'sslserver', '-verify_ip', host, stage / 'certificate.pem')
            if signing_key != key:
                os.replace(signing_key, key)
            os.replace(stage / 'certificate.pem', cert)
            (tls / 'host.txt').write_text(host)
        return True


if __name__ == '__main__':
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, required=True)
    parser.add_argument('--host', default='192.168.0.101')
    args = parser.parse_args()
    try:
        print('Certificate renewed; restart the development web server.' if renew(args.directory, args.host) else 'Certificate remains valid; no renewal needed.')
    except (RuntimeError, ValueError) as error:
        parser.exit(1, str(error) + '\n')
