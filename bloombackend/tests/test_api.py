"""Isolated API integration tests; no external AI or physical devices."""
import io
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

TEMP = tempfile.TemporaryDirectory()
os.environ.update(
    DATABASE_URL=f"sqlite:///{Path(TEMP.name) / 'test.db'}",
    SECRET_KEY="integration-test-secret-not-for-production",
    GOOGLE_API_KEY="",
    SCHEDULER_ENABLED="false",
    PHOTOS_DIR=str(Path(TEMP.name) / "photos"),
    UPLOADS_DIR=str(Path(TEMP.name) / "uploads"),
    API_ROOT_PATH="",
)
from fastapi.testclient import TestClient
from PIL import Image
from app.main import app
from app.database import SessionLocal, engine
from app.models import PlantCare
from app.services.care_service import today_local


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client_context = TestClient(app)
        cls.client = cls.client_context.__enter__()
        cls.headers = cls.register("gardener")
        cls.other = cls.register("other")
        cls.plant = cls.create_plant(cls.headers)
        cls.other_plant = cls.create_plant(cls.other)
        response = cls.client.post(f"/plants/{cls.plant}/devices", headers=cls.headers, json={"name": "ESP"})
        assert response.status_code == 201, response.text
        cls.device = response.json()["id"]
        assert "api_key" not in response.json()
        with SessionLocal() as db:
            db.add(PlantCare(
                plant_id=cls.plant, for_date=today_local(), growth_stage="Рост",
                air_temp_min_c=22, air_temp_max_c=26, air_humidity_min_pct=50,
                air_humidity_max_pct=70, soil_temp_min_c=18, soil_temp_max_c=24,
                soil_moisture_min_pct=50, soil_moisture_max_pct=80,
                light_lux_min=7000, light_lux_max=11000, notes="Тестовая рекомендация",
            ))
            db.commit()

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)
        engine.dispose()
        TEMP.cleanup()

    @classmethod
    def register(cls, username):
        response = cls.client.post("/auth/register", json={
            "username": username, "password": "password123", "password_confirm": "password123",
        })
        assert response.status_code == 201, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    @classmethod
    def create_plant(cls, headers):
        response = cls.client.post("/plants", headers=headers, json={
            "name": "Базилик", "species": "Базилик", "planted_at": "01/01/2025",
        })
        assert response.status_code == 201, response.text
        return response.json()["id"]

    def test_auth_and_isolation(self):
        self.assertEqual(self.client.get("/health").json(), {"status": "ok"})
        self.assertEqual(self.client.post("/auth/login", json={"username": "gardener", "password": "password123"}).status_code, 200)
        self.assertEqual(self.client.post("/auth/login", json={"username": "gardener", "password": "wrong"}).status_code, 401)
        self.assertIn(self.client.get("/plants").status_code, (401, 403))
        self.assertEqual(self.client.get(f"/plants/{self.plant}/care", headers=self.other).status_code, 404)
        self.assertEqual(self.client.get(f"/plants/{self.plant}/sensors/history", headers=self.other).status_code, 404)

    def test_care_without_key(self):
        result = self.client.get(f"/plants/{self.plant}/device/care")
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["air_temp_min_c"], 22)
        self.assertEqual(self.client.get(f"/plants/{self.plant}/care", headers=self.headers).json()["air_temp_max_c"], 26)
        self.assertEqual(self.client.get("/plants/999999/device/care").status_code, 404)

    def test_sensor_roundtrip_without_key(self):
        path = f"/sensors/readings?plant_id={self.plant}"
        result = self.client.post(path, json={"air_temp_c": 19, "water_level_pct": 70})
        self.assertEqual(result.status_code, 201, result.text)
        self.assertEqual(result.json()["air_temp_c"], 19)
        latest = self.client.get(f"/plants/{self.plant}/device/sensors/latest")
        self.assertEqual(latest.status_code, 200, latest.text)
        self.assertEqual(latest.json()["id"], result.json()["id"])
        history = self.client.get(f"/plants/{self.plant}/device/sensors/history?hours=1")
        self.assertEqual(history.status_code, 200)
        self.assertTrue(any(row["id"] == result.json()["id"] for row in history.json()))
        self.assertEqual(self.client.post(path, json={}).status_code, 422)
        self.assertEqual(self.client.post(path, json={"air_humidity_pct": 101}).status_code, 422)
        self.assertEqual(self.client.post(path, json={"air_temp_c": 20, "recorded_at": (datetime.now(timezone.utc)+timedelta(days=1)).isoformat()}).status_code, 422)
        self.assertEqual(self.client.post(f"/sensors/readings?plant_id={self.other_plant}&device_id={self.device}", json={"air_temp_c": 20}).status_code, 404)
        self.assertEqual(self.client.post(path+f"&device_id={self.device}", json={"air_temp_c": 24}).status_code, 201)

    def test_commands_and_actuators_without_key(self):
        query = f"plant_id={self.plant}&device_id={self.device}"
        result = self.client.post(f"/plants/{self.plant}/commands", headers=self.headers, json={"type": "fan", "action": "on", "fans": [1]})
        self.assertEqual(result.status_code, 201, result.text)
        command = result.json()["id"]
        polled = self.client.post(f"/device/commands/poll?{query}")
        self.assertEqual(polled.status_code, 200, polled.text)
        self.assertIn(command, [item["id"] for item in polled.json()])
        self.assertEqual(self.client.post(f"/device/commands/poll?{query}").json(), [])
        result = self.client.post(f"/device/commands/{command}/result?{query}", json={"status": "done"})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["status"], "done")
        result = self.client.post(f"/device/actuators/state?{query}", json={"fans": [{"number": 1, "is_on": False}]})
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["recorded"], 1)
        self.assertEqual(self.client.post(f"/device/actuators/state?{query}", json={"fans": [{"number": 1, "is_on": False}]}).json()["recorded"], 0)

    def test_photo_without_key(self):
        image = io.BytesIO()
        Image.new("RGB", (4, 4), "green").save(image, format="JPEG")
        query = f"plant_id={self.plant}&device_id={self.device}"
        result = self.client.post(f"/device/photos?{query}", content=image.getvalue(), headers={"Content-Type": "image/jpeg"})
        self.assertEqual(result.status_code, 201, result.text)
        photo = result.json()["id"]
        result = self.client.get(f"/plants/{self.plant}/photos/{photo}/image", headers=self.headers)
        self.assertEqual(result.content, image.getvalue())
        self.assertEqual(self.client.post(f"/device/photos?{query}", content=b"not an image").status_code, 415)
        self.assertEqual(self.client.post(f"/device/photos?plant_id={self.other_plant}&device_id={self.device}", content=image.getvalue()).status_code, 404)

    def test_plant_avatar_direct_and_docker_prefix(self):
        image = io.BytesIO()
        Image.new("RGB", (1920, 1080), "green").save(image, format="PNG")
        data = image.getvalue()
        endpoint = f"/plants/{self.plant}/photo"
        files = {"file": ("avatar.png", data, "image/png")}
        invalid = {"file": ("invalid.jpg", b"not an image", "image/jpeg")}

        result = self.client.post(endpoint, headers=self.headers, files=files)
        self.assertEqual(result.status_code, 200, result.text)
        original = result.json()["photo_url"]
        self.assertTrue(original.startswith("/uploads/plants/"))
        downloaded = self.client.get(original)
        self.assertEqual(downloaded.status_code, 200)
        self.assertEqual(downloaded.headers["content-type"], "image/jpeg")
        with Image.open(io.BytesIO(downloaded.content)) as saved:
            self.assertEqual(saved.size, (1600, 900))
        self.assertEqual(self.client.post(endpoint, headers=self.other, files=files).status_code, 404)
        self.assertEqual(self.client.post(endpoint, headers=self.headers, files=invalid).status_code, 400)
        self.assertEqual(self.client.get(original).status_code, 200)

        # Match Nginx's NEW contract: the full original /api path reaches FastAPI.
        # With the old strip-prefix proxy, mounted StaticFiles returns 404.
        with patch.object(app, "root_path", "/api"):
            self.assertEqual(self.client.get("/api" + original).status_code, 200)
            result = self.client.post("/api" + endpoint, headers=self.headers, files=files)
            self.assertEqual(result.status_code, 200, result.text)
            replaced = result.json()["photo_url"]
            self.assertNotEqual(original, replaced)
            self.assertEqual(self.client.get("/api" + replaced).status_code, 200)
            self.assertEqual(self.client.get("/api" + original).status_code, 404)
            plants = self.client.get("/api/plants", headers=self.headers).json()
            self.assertEqual(next(p for p in plants if p["id"] == self.plant)["photo_url"], replaced)
            self.assertEqual(self.client.get("/api/health").status_code, 200)

        self.assertEqual(self.client.get(replaced).status_code, 200)

    def test_notifications_and_chat_fallback(self):
        result = self.client.post("/notifications/test", headers=self.headers)
        self.assertEqual(result.status_code, 201)
        notif_id = result.json()["id"]
        self.assertEqual(self.client.post(f"/notifications/{notif_id}/read", headers=self.other).status_code, 404)
        self.assertTrue(self.client.post(f"/notifications/{notif_id}/read", headers=self.headers).json()["is_read"])
        self.assertEqual(self.client.delete(f"/notifications/{notif_id}", headers=self.headers).status_code, 204)
        result = self.client.post(f"/plants/{self.plant}/chat", headers=self.headers, json={"message": "Как поливать?"})
        self.assertEqual(result.status_code, 503)
        self.assertTrue(any(row["content"] == "Как поливать?" for row in self.client.get(f"/plants/{self.plant}/chat", headers=self.headers).json()))

    def test_account_delete(self):
        headers = self.register("delete-me")
        plant = self.create_plant(headers)
        result = self.client.request("DELETE", "/auth/me", headers=headers, json={"password": "wrong"})
        self.assertEqual(result.status_code, 403)
        result = self.client.request("DELETE", "/auth/me", headers=headers, json={"password": "password123"})
        self.assertEqual(result.status_code, 204)
        self.assertEqual(self.client.get(f"/plants/{plant}/device/sensors/latest").status_code, 404)
        self.assertEqual(self.client.get("/auth/me", headers=headers).status_code, 401)

    def test_openapi_no_device_key(self):
        result = self.client.get("/api/openapi.json")
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("X-Device-Key", result.text)

if __name__ == "__main__":
    unittest.main()
