"""RSA-2048 key lifecycle and safe public-key export."""

import hashlib
import os
import uuid
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa


def generate_key_pair(private_path, public_path):
    """Create and persist an RSA-2048 pair; the private key is never encrypted or returned."""
    private_path, public_path = Path(private_path), Path(public_path)
    private_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.parent.mkdir(parents=True, exist_ok=True)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    private_tmp = private_path.with_name(f".{private_path.name}.{uuid.uuid4().hex}.tmp")
    public_tmp = public_path.with_name(f".{public_path.name}.{uuid.uuid4().hex}.tmp")
    try:
        private_tmp.write_bytes(private_pem)
        try:
            os.chmod(private_tmp, 0o600)
        except OSError:
            pass
        public_tmp.write_bytes(public_pem)
        os.replace(private_tmp, private_path)
        os.replace(public_tmp, public_path)
        try:
            os.chmod(private_path, 0o600)
        except OSError:
            pass
    finally:
        private_tmp.unlink(missing_ok=True)
        public_tmp.unlink(missing_ok=True)
    return private_key, private_key.public_key()


def load_private_key(path):
    with open(path, "rb") as key_file:
        key = serialization.load_pem_private_key(key_file.read(), password=None)
    if not isinstance(key, rsa.RSAPrivateKey) or key.key_size != 2048:
        raise ValueError("The stored private key is not RSA-2048.")
    return key


def load_public_key(path):
    with open(path, "rb") as key_file:
        key = serialization.load_pem_public_key(key_file.read())
    if not isinstance(key, rsa.RSAPublicKey) or key.key_size != 2048:
        raise ValueError("The stored public key is not RSA-2048.")
    return key


def public_key_pem(public_key):
    return public_key.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)


def key_fingerprint(public_key):
    der = public_key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return hashlib.sha256(der).hexdigest()
