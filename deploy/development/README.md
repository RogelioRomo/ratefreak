# Phone development certificate renewal

The local launcher `.local/phone-dev/manage.py` checks the certificate on startup
using `renew_certificate.py`. It renews a leaf certificate when fewer than 14 days
remain or the requested IP address changes. Each new certificate lasts 90 days.
The existing CA and phone trust remain in place. Restart the web server to load a
renewed certificate; an already running process retains its loaded certificate.

For an explicit check before restarting development:

```sh
python3 deploy/development/renew_certificate.py \
  --directory .local/phone-dev/tls --host 192.168.0.101
```

The utility requires an existing CA and private key. It never replaces the CA.
It refuses issuance when the CA has fewer than 90 days left. Before that point,
create and install replacement CA trust on the phone as a separate operation.
Keep the CA directory private and back it up securely; never commit private keys.
The current CA expires on 2028-12-10. Startup checks do not provide unattended
renewal for a server that runs continuously for months: restart development
within each certificate lifetime or run this check and restart the web process.

Renewal is serialized with a file lock. New certificates are verified before
replacement, and renewal reuses the existing server key. Tests create independent
disposable CAs and cover reuse, host changes, expiry, missing CA keys and leaf/key
mismatch. Run the tests inside the security-check sandbox.
