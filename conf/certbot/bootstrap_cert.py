"""Create a short-lived self-signed certificate so nginx can start before Let's Encrypt.

Runs once per `docker compose up` in the certbot-init service (the certbot image
already ships Python and `cryptography`). It does nothing when a certificate is
already in place, whether a real Let's Encrypt lineage or an earlier bootstrap one.
The certbot service swaps it for a trusted certificate as soon as validation succeeds.
"""
import datetime
import os
import sys
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

LIVE = Path('/etc/letsencrypt/live/cyberarena')


def main():
    domain = os.environ.get('DOMAIN', '').strip()
    if not domain:
        sys.exit('DOMAIN is not set; it must be the public name of the site.')

    fullchain, privkey = LIVE / 'fullchain.pem', LIVE / 'privkey.pem'
    marker = LIVE / 'SELF_SIGNED'
    # A Let's Encrypt lineage uses symlinks; never write through them.
    if any(path.is_symlink() for path in (fullchain, privkey)):
        print(f'Let\'s Encrypt certificate present in {LIVE}; leaving it alone.')
        return
    if fullchain.exists() and privkey.exists():
        if not marker.exists():
            print(f'Certificate already present in {LIVE}; leaving it alone.')
            return
        existing = x509.load_pem_x509_certificate(fullchain.read_bytes())
        remaining = existing.not_valid_after_utc - datetime.datetime.now(datetime.timezone.utc)
        if remaining > datetime.timedelta(days=1):
            print('Temporary self-signed certificate still valid; leaving it alone.')
            return

    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, domain)])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=7))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(domain)]), critical=False)
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )

    LIVE.mkdir(parents=True, exist_ok=True, mode=0o755)
    old_umask = os.umask(0o077)
    try:
        privkey.write_bytes(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ))
    finally:
        os.umask(old_umask)
    fullchain.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (LIVE / 'SELF_SIGNED').write_text('Temporary bootstrap certificate; certbot replaces it.\n')
    print(f'Created a temporary self-signed certificate for {domain}.')


if __name__ == '__main__':
    main()
