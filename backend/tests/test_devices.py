from conftest import wait_status

TEMPLATE = {"name": "sablon", "android_version": "13.0.0", "ram_mb": 2048, "cpus": 1.0}


def test_bulk_create_120_profiles_uses_no_resources(client):
    r = client.post("/api/devices/bulk", json={"prefix": "test", "count": 120, "template": TEMPLATE})
    assert r.status_code == 201 and r.json()["created"] == 120
    stats = client.get("/api/system/stats").json()
    assert stats["devices"]["total"] == 120
    assert stats["devices"]["running"] == 0
    assert stats["committed"]["ram_mb"] == 0


def test_invalid_android_version_rejected(client):
    r = client.post("/api/devices", json={**TEMPLATE, "android_version": "99"})
    assert r.status_code == 422


def test_lifecycle_start_screenshot_input_stop_delete(client):
    d = client.post("/api/devices", json={**TEMPLATE, "name": "tel-1"}).json()
    assert client.post(f"/api/devices/{d['id']}/start").status_code == 200
    d2 = wait_status(client, d["id"], "running")
    assert d2["simulated"] is True  # simülasyon açıkça işaretli
    png = client.get(f"/api/devices/{d['id']}/screenshot")
    assert png.status_code == 200 and png.content[:4] == b"\x89PNG"
    assert client.post(f"/api/devices/{d['id']}/input", json={"kind": "tap", "x": 0.5, "y": 0.5}).status_code == 200
    assert client.post(f"/api/devices/{d['id']}/input", json={"kind": "tap", "x": 5, "y": 0.5}).status_code == 400
    assert client.post(f"/api/devices/{d['id']}/start").status_code == 409  # zaten çalışıyor
    assert client.delete(f"/api/devices/{d['id']}").status_code == 409  # çalışırken silinmez
    client.post(f"/api/devices/{d['id']}/stop")
    wait_status(client, d["id"], "stopped")
    assert client.delete(f"/api/devices/{d['id']}").status_code == 200


def test_capacity_refuses_start(client, monkeypatch):
    from app.services import capacity

    def tiny():
        return capacity.HostResources(cpu_count=2, cpu_percent=5, ram_total_mb=3000, ram_available_mb=2500,
                                      disk_total_gb=100, disk_free_gb=50, load_avg_1m=0.1)

    monkeypatch.setattr(capacity, "host_resources", tiny)
    d = client.post("/api/devices", json={**TEMPLATE, "name": "buyuk", "ram_mb": 4096}).json()
    r = client.post(f"/api/devices/{d['id']}/start")
    assert r.status_code == 409
    assert "Yetersiz RAM" in r.json()["detail"]
    assert next(x for x in client.get("/api/devices").json() if x["id"] == d["id"])["status"] == "stopped"


def test_bulk_start_stops_when_capacity_ends(client, monkeypatch):
    from app.services import capacity

    def small():
        return capacity.HostResources(cpu_count=8, cpu_percent=5, ram_total_mb=6000, ram_available_mb=6000,
                                      disk_total_gb=100, disk_free_gb=50, load_avg_1m=0.1)

    monkeypatch.setattr(capacity, "host_resources", small)
    client.post("/api/devices/bulk", json={"prefix": "k", "count": 5, "template": TEMPLATE})
    ids = [d["id"] for d in client.get("/api/devices").json()]
    r = client.post("/api/devices/bulk-action", json={"ids": ids, "action": "start"}).json()
    # 6000 MB / (2048+350) ≈ 2 cihaz
    assert len(r["ok"]) == 2
    assert len(r["failed"]) == 3


def test_incompatible_host_refuses_real_start(client, monkeypatch):
    """Gerçek (redroid) modda uyumsuz sistem sahte başarı göstermemeli."""
    from app.services import devices, hostcheck, runtime

    class NoDocker(runtime.RedroidRuntime):
        pass

    runtime.set_runtime(NoDocker(client=object()))
    devices.reset_host_cache()
    rep = hostcheck.HostReport(compatible=False, runtime="redroid", simulated=False, kernel="x", arch="x86_64",
                               is_wsl=False, checks=[hostcheck.Check("binder", "Binder", "fail", "Binder bulunamadı.")])
    monkeypatch.setattr(devices, "run_host_check", lambda: rep)
    d = client.post("/api/devices", json={**TEMPLATE, "name": "gercek"}).json()
    r = client.post(f"/api/devices/{d['id']}/start")
    assert r.status_code == 412
    assert "Binder" in r.json()["detail"]
    stats = client.get("/api/system/stats").json()
    assert stats["server"]["compatible"] is False


def test_groups(client):
    g = client.post("/api/groups", json={"name": "Oyun", "color": "#112233"}).json()
    d = client.post("/api/devices", json={**TEMPLATE, "name": "g1"}).json()
    client.post("/api/devices/bulk-action", json={"ids": [d["id"]], "action": "group", "group_id": g["id"]})
    assert client.get("/api/devices").json()[0]["group_id"] == g["id"]


def test_hardware_change_blocked_while_running(client):
    d = client.post("/api/devices", json={**TEMPLATE, "name": "hw"}).json()
    client.post(f"/api/devices/{d['id']}/start")
    wait_status(client, d["id"], "running")
    assert client.patch(f"/api/devices/{d['id']}", json={"ram_mb": 4096}).status_code == 409
    assert client.patch(f"/api/devices/{d['id']}", json={"name": "yeni-ad"}).status_code == 200


def test_screen_websocket(client):
    d = client.post("/api/devices", json={**TEMPLATE, "name": "ws"}).json()
    client.post(f"/api/devices/{d['id']}/start")
    wait_status(client, d["id"], "running")
    token = client.headers["Authorization"].split()[1]
    with client.websocket_connect(f"/ws/screen/{d['id']}?mode=grid") as ws:
        ws.send_json({"token": token})
        meta = ws.receive_json()
        assert meta["simulated"] is True
        frame = ws.receive_bytes()
        assert frame[:2] == b"\xff\xd8"  # JPEG


def test_screen_websocket_requires_token(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/screen/1") as ws:
            ws.send_json({"token": "bad"})
            ws.receive_json()
