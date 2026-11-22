"""LAN address selection and first-run self-signed TLS."""
import ipaddress
import socket
from pathlib import Path

def lan_ip() -> str:
    """Prefer the outbound LAN route, falling back to hostname addresses."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(('192.0.2.1', 9))
            candidate = sock.getsockname()[0]
            if not candidate.startswith(('127.', '169.254.')): return candidate
    except OSError: pass
    try:
        for candidate in socket.gethostbyname_ex(socket.gethostname())[2]:
            if not candidate.startswith(('127.', '169.254.')): return candidate
    except OSError: pass
    return '127.0.0.1'

def certificate(host: str) -> tuple[str, str]:
    """Generate/reuse a local certificate containing the selected address."""
    from datetime import datetime, timedelta, timezone
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    folder = Path('certs')
    folder.mkdir(exist_ok=True)
    cert, key = folder / f'{host}.pem', folder / f'{host}.key'
    if not cert.exists() or not key.exists():
        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'CouchPad')])
        now = datetime.now(timezone.utc)
        signed = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(private.public_key())
                  .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(minutes=5))
                  .not_valid_after(now + timedelta(days=365))
                  .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address(host)), x509.DNSName('localhost')]), critical=False)
                  .sign(private, hashes.SHA256()))
        key.write_bytes(private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        cert.write_bytes(signed.public_bytes(serialization.Encoding.PEM))
    return str(cert), str(key)
