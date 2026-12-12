import io
import zipfile

import pytest
from conftest import wait_run, wait_status

TEMPLATE = {"name": "t", "android_version": "13.0.0", "ram_mb": 2048, "cpus": 1.0}


def fake_apk_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("AndroidManifest.xml", b"\x03\x00\x08\x00fake")
        z.writestr("classes.dex", b"dex\n035\x00")
    return buf.getvalue()


@pytest.fixture()
def setup(client, monkeypatch):
    from app.routers import testing
    from app.services import runtime

    info = {"package_name": "com.byhkn.ornek", "version_name": "1.0", "min_sdk": "24", "launch_activity": "",
            "permissions": ["android.permission.CAMERA"], "risk_notes": ["CAMERA: Kamera kullanabilir"]}
    monkeypatch.setattr(testing, "inspect_apk", lambda p: dict(info))
    import app.services.apk as apkmod

    monkeypatch.setattr(apkmod, "inspect_apk", lambda p: dict(info))
    c = client.post("/api/customers", json={"name": "Müşteri A", "email": "a@ornek.com"}).json()
    p = client.post("/api/projects", json={"customer_id": c["id"], "name": "Oyun Testi"}).json()
    apk = client.post("/api/apks", data={"customer_id": c["id"], "project_id": p["id"]},
                      files={"file": ("oyun.apk", fake_apk_bytes(), "application/vnd.android.package-archive")})
    assert apk.status_code == 201, apk.text
    d = client.post("/api/devices", json={**TEMPLATE, "name": "test-cihaz"}).json()
    client.post(f"/api/devices/{d['id']}/start")
    wait_status(client, d["id"], "running")
    assert runtime.get_runtime().simulated
    return {"customer": c, "project": p, "apk": apk.json(), "device": d}


def test_apk_rejects_non_apk(client):
    c = client.post("/api/customers", json={"name": "X"}).json()
    r = client.post("/api/apks", data={"customer_id": c["id"]}, files={"file": ("a.apk", b"merhaba", "application/octet-stream")})
    assert r.status_code == 400 and "APK" in r.json()["detail"]
    r = client.post("/api/apks", data={"customer_id": c["id"]}, files={"file": ("a.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 400


def test_apk_without_dex_rejected(client):
    c = client.post("/api/customers", json={"name": "X"}).json()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("AndroidManifest.xml", b"x")
    r = client.post("/api/apks", data={"customer_id": c["id"]}, files={"file": ("a.apk", buf.getvalue(), "x")})
    assert r.status_code == 400 and "classes.dex" in r.json()["detail"]


def test_apk_stored_per_customer(setup):
    from app.db import SessionLocal
    from app.models import ApkFile

    with SessionLocal() as db:
        a = db.get(ApkFile, setup["apk"]["id"])
        assert f"musteri-{setup['customer']['id']}" in a.stored_path
    assert setup["apk"]["risk_notes"]


def test_install_launch_uninstall(client, setup):
    did = setup["device"]["id"]
    assert client.post(f"/api/apks/{setup['apk']['id']}/install", json={"device_id": did}).status_code == 200
    assert "com.byhkn.ornek" in client.get(f"/api/devices/{did}/packages").json()
    assert client.post("/api/apps/launch", json={"device_id": did, "package": "com.byhkn.ornek"}).status_code == 200
    assert client.post("/api/apps/launch", json={"device_id": did, "package": "; rm -rf /"}).status_code == 400
    assert client.post("/api/apps/uninstall", json={"device_id": did, "package": "com.byhkn.ornek"}).json()["ok"]


def test_report_refused_without_runs(client, setup):
    r = client.get(f"/api/projects/{setup['project']['id']}/report.pdf")
    assert r.status_code == 409
    assert "gerçek test kayıtlarından" in r.json()["detail"]


def test_run_marked_simulated_and_report(client, setup):
    r = client.post("/api/test-runs", json={"project_id": setup["project"]["id"], "apk_id": setup["apk"]["id"],
                                            "device_ids": [setup["device"]["id"]]})
    assert r.status_code == 202, r.text
    run = wait_run(client, r.json()["run_ids"][0])
    assert run["simulated"] is True
    assert "SİMÜLASYON" in run["summary"]
    assert run["status"] == "passed"
    assert len(run["step_results"]) > 0 and all(s["ok"] for s in run["step_results"])
    assert any(a["kind"] == "screenshot" for a in run["artifacts"])
    pdf = client.get(f"/api/projects/{setup['project']['id']}/report.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"


def test_custom_scenario_failure_is_reported(client, setup):
    sc = client.post("/api/scenarios", json={"project_id": setup["project"]["id"], "name": "Başarısız",
                                             "steps": [{"type": "launch"}]}).json()
    # Paket kurulmadan başlatma: başarısız olmalı (sahte başarı yok)
    r = client.post("/api/test-runs", json={"project_id": setup["project"]["id"], "apk_id": setup["apk"]["id"],
                                            "device_ids": [setup["device"]["id"]], "scenario_id": sc["id"]})
    run = wait_run(client, r.json()["run_ids"][0])
    assert run["status"] == "failed"
    assert run["step_results"][0]["ok"] is False


def test_invalid_scenario_rejected(client, setup):
    r = client.post("/api/scenarios", json={"project_id": setup["project"]["id"], "name": "x",
                                            "steps": [{"type": "rm -rf"}]})
    assert r.status_code == 400


def test_customer_isolation(client, setup):
    other = client.post("/api/customers", json={"name": "Müşteri B"}).json()
    did = setup["device"]["id"]
    client.post(f"/api/devices/{did}/stop")
    wait_status(client, did, "stopped")
    assert client.patch(f"/api/devices/{did}", json={"customer_id": other["id"]}).status_code == 200
    client.post(f"/api/devices/{did}/start")
    wait_status(client, did, "running")
    # A müşterisinin APK'sı B'ye atanmış cihaza kurulamaz
    r = client.post(f"/api/apks/{setup['apk']['id']}/install", json={"device_id": did})
    assert r.status_code == 403
    r = client.post("/api/test-runs", json={"project_id": setup["project"]["id"], "apk_id": setup["apk"]["id"],
                                            "device_ids": [did]})
    assert r.status_code == 409
    # APK başka müşterinin projesine bağlanamaz
    p2 = client.post("/api/projects", json={"customer_id": other["id"], "name": "B projesi"}).json()
    r = client.post("/api/test-runs", json={"project_id": p2["id"], "apk_id": setup["apk"]["id"], "device_ids": [did]})
    assert r.status_code == 400


def test_bugs_and_tasks(client, setup):
    pid = setup["project"]["id"]
    b = client.post("/api/bugs", json={"project_id": pid, "title": "Menü donuyor", "severity": "yuksek"})
    assert b.status_code == 201
    assert client.post("/api/bugs", json={"project_id": pid, "title": "x", "severity": "felaket"}).status_code == 400
    t = client.post(f"/api/projects/{pid}/tasks", json={"title": "Android 11 testi"}).json()
    assert client.put(f"/api/tasks/{t['id']}", json={"title": "Android 11 testi", "status": "bitti"}).json()["status"] == "bitti"
