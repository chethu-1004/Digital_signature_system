import hashlib
import tempfile
import unittest
from pathlib import Path

from backend.crypto.hashing import sha256_file


class HashingTests(unittest.TestCase):
    def test_sha256_file_matches_standard_digest(self):
        contents = b"SignSecure streaming hash test\n" * 9000
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.bin"
            path.write_bytes(contents)
            self.assertEqual(sha256_file(path, chunk_size=113), hashlib.sha256(contents).hexdigest())


if __name__ == "__main__":
    unittest.main()
