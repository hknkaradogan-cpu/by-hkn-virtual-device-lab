"""Test ortamı.

ÖNEMLİ: Bu testler SİMÜLASYON çalışma zamanıyla çalışır ve API/iş mantığını doğrular.
Gerçek Android önyüklemesini DOĞRULAMAZ. Gerçek cihaz doğrulaması için:
    scripts/verify-real-device.sh
"""
from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    monkeypatch.setenv("BYHKN_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BYHKN_RUNTIME", "simulated")
    monkeypatch.setenv("BYHKN_ADMIN_USERNAME", "yonetici")
    monkeypatch.setenv("BYHKN_ADMIN_PASSWORD", "Guclu-Parola-2026")
    monkeypatch.setenv("BYHKN_RESERVE_RAM_MB", "0")
    monkeypatch.setenv("BYHKN_MIN_FREE_DISK_GB_PER_DEVICE", "0.01")

    from app import config, db, security
    from app.services import devices, runtime

    config.get_settings.cache_clear()
    db.reset_engine()
    security._secret_cache = None
    runtime.set_runtime(runtime.SimulatedRuntime(boot_delay=0.05))
    runtime.SimulatedRuntime._state.clear()
    runtime.SimulatedRuntime.installed.clear()
    devices.reset_host_cache()
    # Testlerde gerçek ana makine yükü kararları etkilemesin
    from app.services import capacity

    real = capacity.host_resources

    def fake_res():
        r = real()
        r.cpu_percent = 10.0
        r.ram_total_mb = 64000
        r.ram_available_mb = 60000
        r.cpu_count = 16
        r.disk_free_gb = 500
        return r

    monkeypatch.setattr(capacity, "host_resources", fake_res)

    from app.main import create_app

    app = create_app(start_reconciler=False)
    with TestClient(app) as c:
        yield c
    runtime.set_runtime(None)
    db.reset_engine()
    config.get_settings.cache_clear()


@pytest.fixture()
def client(app_client):
    r = app_client.post("/api/auth/login", json={"username": "yonetici", "password": "Guclu-Parola-2026"})
    assert r.status_code == 200, r.text
    app_client.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    return app_client


def wait_status(client, did: int, want: str, timeout: float = 10) -> dict:
    end = time.time() + timeout
    d = {}
    while time.time() < end:
        d = next(x for x in client.get("/api/devices").json() if x["id"] == did)
        if d["status"] == want:
            return d
        time.sleep(0.05)
    raise AssertionError(f"Cihaz {did} '{want}' durumuna gelmedi: {d}")


def wait_run(client, rid: int, timeout: float = 15) -> dict:
    end = time.time() + timeout
    r = {}
    while time.time() < end:
        r = client.get(f"/api/test-runs/{rid}").json()
        if r["status"] in ("passed", "failed", "error"):
            return r
        time.sleep(0.1)
    raise AssertionError(f"Test {rid} bitmedi: {r}")
