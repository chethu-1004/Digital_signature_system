import tempfile
import unittest
from pathlib import Path

from backend.crypto.key_manager import generate_key_pair, key_fingerprint, load_private_key, load_public_key


class KeyTests(unittest.TestCase):
    def test_generate_and_load_rsa_2048_pair(self):
        with tempfile.TemporaryDirectory() as directory:
            private_path, public_path = Path(directory) / "private.pem", Path(directory) / "public.pem"
            private, public = generate_key_pair(private_path, public_path)
            loaded_private = load_private_key(private_path)
            loaded_public = load_public_key(public_path)
            self.assertEqual(private.key_size, 2048)
            self.assertEqual(public.key_size, 2048)
            self.assertEqual(loaded_private.public_key().public_numbers(), loaded_public.public_numbers())
            self.assertEqual(key_fingerprint(public), key_fingerprint(loaded_public))


if __name__ == "__main__":
    unittest.main()
