"""
AI-OS Doctor - Authentication & Device Enrollment Test Suite
Verifies operator registration, bcrypt hashing, JWT issuance & validation,
device enrollment, cryptographic API key issuance, and device-authenticated ingestion.
"""

import sys
import uuid
import unittest
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.database.session import init_db, SessionLocal
from backend.app.core.security import hash_api_key
from backend.app.models import Device, User
from agent.agent import OSMonitoringAgent
from agent.config import AgentConfig


class TestAuthAndEnrollment(unittest.TestCase):
    """Integration test suite for JWT authentication and device enrollment."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)
        cls.unique_suffix = str(uuid.uuid4())[:8]
        cls.test_email = f"operator_{cls.unique_suffix}@aios-doctor.edu"
        cls.test_password = "SecureCapstonePassword2026!"
        cls.test_full_name = "Alex Mercer, Lead Architect"

    def test_01_user_registration(self):
        """Verifies registering a new operator account returns HTTP 201 and JWT token."""
        payload = {
            "email": self.test_email,
            "password": self.test_password,
            "full_name": self.test_full_name,
        }
        res = self.client.post("/api/v1/auth/register", json=payload)
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["token_type"], "bearer")
        self.assertEqual(data["email"], self.test_email)
        self.assertEqual(data["full_name"], self.test_full_name)

    def test_02_duplicate_registration_rejected(self):
        """Verifies duplicate registration with the same email returns HTTP 409 Conflict."""
        payload = {
            "email": self.test_email,
            "password": "AnotherPassword123!",
            "full_name": "Duplicate Operator",
        }
        res = self.client.post("/api/v1/auth/register", json=payload)
        self.assertEqual(res.status_code, 409)
        self.assertIn("already exists", res.json()["detail"])

    def test_03_user_login_success(self):
        """Verifies valid operator login returns signed JWT access token."""
        payload = {
            "email": self.test_email,
            "password": self.test_password,
        }
        res = self.client.post("/api/v1/auth/login", json=payload)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertIn("access_token", data)
        self.assertEqual(data["token_type"], "bearer")
        self.assertEqual(data["email"], self.test_email)

    def test_04_user_login_invalid_password_rejected(self):
        """Verifies login with wrong password returns HTTP 401 Unauthorized."""
        payload = {
            "email": self.test_email,
            "password": "CompletelyWrongPassword!",
        }
        res = self.client.post("/api/v1/auth/login", json=payload)
        self.assertEqual(res.status_code, 401)
        self.assertIn("Invalid email or password", res.json()["detail"])

    def test_05_auth_me_profile_retrieval(self):
        """Verifies GET /api/v1/auth/me resolves user profile from Bearer JWT."""
        # 1. Login to obtain fresh token
        login_res = self.client.post(
            "/api/v1/auth/login",
            json={"email": self.test_email, "password": self.test_password},
        )
        token = login_res.json()["access_token"]

        # 2. Query profile with Bearer header
        headers = {"Authorization": f"Bearer {token}"}
        me_res = self.client.get("/api/v1/auth/me", headers=headers)
        self.assertEqual(me_res.status_code, 200)
        profile = me_res.json()
        self.assertEqual(profile["email"], self.test_email)
        self.assertEqual(profile["full_name"], self.test_full_name)

        # 3. Query without Bearer header - should be 401
        unauth_res = self.client.get("/api/v1/auth/me")
        self.assertEqual(unauth_res.status_code, 401)

    def test_06_device_enrollment_and_api_key_generation(self):
        """Verifies enrolling a device returns unique ID and plaintext API key."""
        # 1. Login
        login_res = self.client.post(
            "/api/v1/auth/login",
            json={"email": self.test_email, "password": self.test_password},
        )
        token = login_res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Enroll device
        enroll_payload = {
            "device_name": "Lab-Workstation-01",
            "hostname": "workstation-alpha",
            "os_type": "Windows",
            "os_version": "11 Pro",
            "architecture": "AMD64",
            "processor": "Intel Core i7-13700H",
        }
        enroll_res = self.client.post("/api/v1/devices/enroll", json=enroll_payload, headers=headers)
        self.assertEqual(enroll_res.status_code, 201)
        data = enroll_res.json()
        self.assertEqual(data["status"], "success")
        self.assertIn("device_id", data)
        self.assertIn("api_key", data)
        self.assertTrue(data["api_key"].startswith("aios_live_"))

        dev_id = data["device_id"]
        plain_key = data["api_key"]

        # 3. Verify hash in database matches SHA-256 of plaintext key
        with SessionLocal() as db:
            dev = db.query(Device).filter(Device.id == dev_id).first()
            self.assertIsNotNone(dev)
            self.assertEqual(dev.api_key_hash, hash_api_key(plain_key))
            self.assertEqual(dev.device_name, "Lab-Workstation-01")

        # 4. List user devices
        list_res = self.client.get("/api/v1/devices", headers=headers)
        self.assertEqual(list_res.status_code, 200)
        devs = list_res.json()
        self.assertGreaterEqual(len(devs), 1)
        self.assertTrue(any(d["id"] == dev_id for d in devs))

        # 5. Ingest telemetry using the enrolled device-specific API key!
        agent = OSMonitoringAgent(AgentConfig())
        live_payload = agent.sample_all()
        live_payload["device_id"] = dev_id

        agent_headers = {"X-Device-Key": plain_key}
        ingest_res = self.client.post("/api/v1/metrics/ingest", json=live_payload, headers=agent_headers)
        self.assertEqual(ingest_res.status_code, 201)
        self.assertEqual(ingest_res.json()["status"], "success")


if __name__ == "__main__":
    unittest.main()

