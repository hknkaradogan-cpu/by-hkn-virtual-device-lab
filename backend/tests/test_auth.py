def test_requires_login(app_client):
    assert app_client.get("/api/devices").status_code == 401
    assert app_client.get("/api/system/health").status_code == 200


def test_wrong_password_and_lockout(app_client):
    for _ in range(5):
        r = app_client.post("/api/auth/login", json={"username": "yonetici", "password": "yanlis"})
        assert r.status_code == 401
    r = app_client.post("/api/auth/login", json={"username": "yonetici", "password": "Guclu-Parola-2026"})
    assert r.status_code == 429  # doğru parola bile kilit süresince reddedilir


def test_login_me_logout(client):
    assert client.get("/api/auth/me").json()["username"] == "yonetici"
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401  # oturum iptal edildi


def test_password_hash_not_plaintext(client):
    from app.db import SessionLocal
    from app.models import User

    with SessionLocal() as db:
        u = db.query(User).first()
        assert u.password_hash.startswith("$2") and "Guclu" not in u.password_hash


def test_change_password_strength(client):
    r = client.post("/api/auth/change-password", json={"current_password": "Guclu-Parola-2026", "new_password": "kisa"})
    assert r.status_code == 400
    r = client.post("/api/auth/change-password",
                    json={"current_password": "Guclu-Parola-2026", "new_password": "Yeni-Cok-Guclu-99"})
    assert r.status_code == 200


def test_audit_log_records_login(client):
    rows = client.get("/api/system/audit").json()
    assert any(r["action"] == "giris" for r in rows)


def test_tampered_token_rejected(app_client):
    app_client.headers["Authorization"] = "Bearer abc.def.ghi"
    assert app_client.get("/api/devices").status_code == 401
