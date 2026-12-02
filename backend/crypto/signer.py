"""RSA-PSS signing over a precomputed SHA-256 digest."""

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding, utils


def sign_digest(private_key, digest_bytes):
    """Sign a 32-byte SHA-256 digest once using RSA-PSS and maximum salt length."""
    if len(digest_bytes) != 32:
        raise ValueError("SHA-256 digest must contain exactly 32 bytes.")
    return private_key.sign(
        digest_bytes,
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH),
        utils.Prehashed(hashes.SHA256()),
    )
