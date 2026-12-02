import base64
import io
import json
import tempfile
import unittest
from pathlib import Path

from backend import create_app
from backend.crypto.key_manager import generate_key_pair


class VerificationApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.paths = {name: base / name for name in ("data", "keys", "signatures", "reports", "uploads")}
        config = {
            "TESTING": True,
            "DATA_DIR": self.paths["data"],
            "DATABASE": self.paths["data"] / "test.db",
            "KEYS_DIR": self.paths["keys"],
            "PRIVATE_KEY_PATH": self.paths["keys"] / "private_key.pem",
            "PUBLIC_KEY_PATH": self.paths["keys"] / "public_key.pem",
            "SIGNATURES_DIR": self.paths["signatures"],
            "REPORTS_DIR": self.paths["reports"],
            "UPLOADS_DIR": self.paths["uploads"],
            "MAX_UPLOAD_BYTES": 2 * 1024 * 1024,
        }
        self.app = create_app(config)
        self.client = self.app.test_client()
        self.document = b"This document will be signed for an API test.\n"

    def tearDown(self):
        self.temp.cleanup()

    def _generate_pair(self):
        generate_key_pair(self.paths["keys"] / "private_key.pem", self.paths["keys"] / "public_key.pem")

    def _sign(self):
        result = self.client.post("/api/sign", data={"file": (io.BytesIO(self.document), "sample.txt")}, content_type="multipart/form-data")
        self.assertEqual(result.status_code, 201, result.get_json())
        body = result.get_json()
        signature_path = self.paths["signatures"] / body["signature_file"]
        return body, signature_path.read_bytes()

    def _verify(self, document, signature_bytes, signature_name="sample.sig"):
        return self.client.post("/api/verify", data={
            "file": (io.BytesIO(document), "sample.txt"),
            "signature": (io.BytesIO(signature_bytes), signature_name),
        }, content_type="multipart/form-data")

    def test_sign_then_verify_valid_signature_and_history(self):
        self._generate_pair()
        signed, signature = self._sign()
        response = self._verify(self.document, signature, signed["signature_file"])
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertTrue(response.get_json()["valid"])
        self.assertTrue(response.get_json()["hash_match"])
        history = self.client.get("/api/history").get_json()["items"]
        self.assertEqual(history[0]["last_verification_status"], "valid")
        stats = self.client.get("/api/dashboard/stats").get_json()
        self.assertEqual(stats["total_signatures"], 1)
        self.assertEqual(stats["valid_signatures"], 1)
        self.assertEqual(stats["verification_checks"], 1)
        report_result = self.client.post("/api/reports/generate", json={"verification_id": response.get_json()["verification_id"]})
        self.assertEqual(report_result.status_code, 201, report_result.get_json())
        report_body = report_result.get_json()
        self.assertEqual(report_body["report"]["verification_result"], "VALID")
        json_response = self.client.get(report_body["json_url"])
        text_response = self.client.get(report_body["text_url"])
        self.assertEqual(json_response.status_code, 200)
        self.assertEqual(text_response.status_code, 200)
        json_response.close()
        text_response.close()

    def test_health_frontend_assets_and_public_key_endpoints(self):
        self.assertEqual(self.client.get("/api/health").get_json()["status"], "ok")
        unsupported_method = self.client.post("/api/health")
        self.assertEqual(unsupported_method.status_code, 405)
        self.assertFalse(unsupported_method.get_json()["success"])
        home_response = self.client.get("/")
        self.assertIn(b"SignSecure", home_response.data)
        home_response.close()
        asset_response = self.client.get("/assets/js/app.js")
        self.assertEqual(asset_response.status_code, 200)
        asset_response.close()
        self._generate_pair()
        self.assertTrue(self.client.get("/api/keys/status").get_json()["pair_valid"])
        self.assertIn("BEGIN PUBLIC KEY", self.client.get("/api/keys/public").get_json()["public_key"])
        public_download = self.client.get("/api/keys/public/download")
        self.assertEqual(public_download.status_code, 200)
        public_download.close()

    def test_modified_file_is_detected(self):
        self._generate_pair()
        signed, signature = self._sign()
        changed = self.document + b"modified"
        result = self._verify(changed, signature, signed["signature_file"]).get_json()
        self.assertFalse(result["valid"])
        self.assertFalse(result["hash_match"])
        self.assertTrue(result["signature_valid"])

    def test_corrupted_signature_is_invalid_without_crashing(self):
        self._generate_pair()
        _signed, signature = self._sign()
        payload = json.loads(signature)
        payload["signature"] = base64.b64encode(bytes(256)).decode("ascii")
        response = self._verify(self.document, json.dumps(payload).encode(), "corrupted.sig")
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertFalse(response.get_json()["valid"])
        self.assertFalse(response.get_json()["signature_valid"])

    def test_corrupt_metadata_returns_friendly_client_error(self):
        self._generate_pair()
        _signed, signature = self._sign()
        payload = json.loads(signature)
        del payload["signature"]
        response = self._verify(self.document, json.dumps(payload).encode(), "corrupted.sig")
        self.assertEqual(response.status_code, 400)
        self.assertIn("missing required fields", response.get_json()["error"])

    def test_missing_key_handling(self):
        sign_result = self.client.post("/api/sign", data={"file": (io.BytesIO(self.document), "sample.txt")}, content_type="multipart/form-data")
        self.assertEqual(sign_result.status_code, 409)
        self._generate_pair()
        _signed, signature = self._sign()
        (self.paths["keys"] / "public_key.pem").unlink()
        response = self._verify(self.document, signature)
        self.assertEqual(response.status_code, 409)
        self.assertIn("Public key not found", response.get_json()["error"])


if __name__ == "__main__":
    unittest.main()
