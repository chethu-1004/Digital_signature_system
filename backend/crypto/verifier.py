"""RSA-PSS signature verification over a precomputed SHA-256 digest."""

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, utils


def verify_digest(public_key, digest_bytes, signature):
    """Return false for a bad signature while allowing programming errors to surface."""
    if len(digest_bytes) != 32:
        return False
    try:
        public_key.verify(
            signature,
            digest_bytes,
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
            utils.Prehashed(hashes.SHA256()),
        )
        return True
    except InvalidSignature:
        return False
