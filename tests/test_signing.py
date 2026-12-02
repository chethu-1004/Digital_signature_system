import base64
import hashlib
import tempfile
import unittest
from pathlib import Path

from backend.crypto.key_manager import generate_key_pair
from backend.crypto.signer import sign_digest
from backend.crypto.verifier import verify_digest


class SigningTests(unittest.TestCase):
    def test_rsa_pss_sign_and_verify_digest(self):
        with tempfile.TemporaryDirectory() as directory:
            private_path, public_path = Path(directory) / "private.pem", Path(directory) / "public.pem"
            private_key, public_key = generate_key_pair(private_path, public_path)
            digest = hashlib.sha256(b"signed document").digest()
            signature = sign_digest(private_key, digest)
            self.assertEqual(len(base64.b64encode(signature)), 344)
            self.assertTrue(verify_digest(public_key, digest, signature))
            self.assertFalse(verify_digest(public_key, hashlib.sha256(b"changed document").digest(), signature))
            self.assertFalse(verify_digest(public_key, digest, bytes(len(signature))))


if __name__ == "__main__":
    unittest.main()
