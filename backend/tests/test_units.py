"""Servis birim testleri (ağ, Docker veya Android gerektirmez)."""
import pytest


def test_find_crashes():
    from app.services.adb import find_crashes

    log = "\n".join([
        "12-01 10:00:00.000 1 1 I Foo: ok",
        "12-01 10:00:01.000 2 2 E AndroidRuntime: FATAL EXCEPTION: main",
        "12-01 10:00:01.000 2 2 E AndroidRuntime: Process: com.byhkn.oyun, PID: 2",
        "12-01 10:00:02.000 3 3 E ActivityManager: ANR in com.baska.app",
    ])
    assert len(find_crashes(log)) == 2
    assert len(find_crashes(log, "com.byhkn.oyun")) == 1


def test_safe_package():
    from app.services.adb import AdbError, safe_package

    assert safe_package("com.ornek.app") == "com.ornek.app"
    for bad in ("com", "com.x; reboot", "../etc", "com.x`id`"):
        with pytest.raises(AdbError):
            safe_package(bad)


def test_capacity_estimate(monkeypatch, tmp_path):
    monkeypatch.setenv("BYHKN_DATA_DIR", str(tmp_path))
    from app import config
    from app.services import capacity

    config.get_settings.cache_clear()
    res = capacity.HostResources(cpu_count=16, cpu_percent=10, ram_total_mb=65536, ram_available_mb=60000,
                                 disk_total_gb=1000, disk_free_gb=800, load_avg_1m=1)
    n = capacity.estimate_max_concurrent(res, 2048, 1.0)
    # (65536-2048) / (2048+350) = 26
    assert n == 26
    dec = capacity.can_start(2048, 1.0, [(2048, 1.0)] * 26, res)
    assert not dec.allowed and "RAM" in dec.reason
    config.get_settings.cache_clear()


def test_stream_params_adapt():
    from app.routers.ws import stream_params

    w, q, fps_low = stream_params("grid", 32, 10)
    _, _, fps_hot = stream_params("grid", 4, 90)
    fw, fq, ffps = stream_params("focus", 1, 10)
    assert w < fw and q < fq
    assert fps_low < 1.0 and fps_hot < 1.0 and ffps > 1.0


def test_redroid_container_has_no_published_ports(monkeypatch, tmp_path):
    monkeypatch.setenv("BYHKN_DATA_DIR", str(tmp_path))
    from app import config
    from app.services.runtime import DeviceSpec, RedroidRuntime

    config.get_settings.cache_clear()
    rt = RedroidRuntime(client=object())
    kw = rt.container_kwargs(DeviceSpec(7, "a", "13.0.0", 720, 1280, 320, 2048, 1.5))
    assert "ports" not in kw  # ADB internete/ana makineye açılmaz
    assert kw["network"] == "byhkn-devices"
    assert kw["mem_limit"] == "2304m" and kw["nano_cpus"] == 1_500_000_000
    assert kw["image"] == "redroid/redroid:13.0.0-latest"
    assert "androidboot.redroid_width=720" in kw["command"]
    with pytest.raises(ValueError):
        rt.image("4.4")
    config.get_settings.cache_clear()


def test_hostcheck_never_fakes_success(monkeypatch, tmp_path):
    monkeypatch.setenv("BYHKN_DATA_DIR", str(tmp_path))
    from app import config
    from app.services import hostcheck

    config.get_settings.cache_clear()
    monkeypatch.setattr(hostcheck, "_binder_check",
                        lambda: hostcheck.Check("binder", "Binder", "fail", "yok"))
    rep = hostcheck.run_host_check(include_docker=False)
    assert rep.compatible is False
    config.get_settings.cache_clear()


def test_ui_text_finder():
    from app.services.testrunner import find_text_center

    xml = '<node text="Giriş Yap" resource-id="x" bounds="[100,200][300,260]"/>'
    assert find_text_center(xml, "giriş") == (200, 230)
    assert find_text_center(xml, "Kayıt") is None


def test_validate_steps():
    from app.services.testrunner import validate_steps

    with pytest.raises(ValueError):
        validate_steps([])
    with pytest.raises(ValueError):
        validate_steps([{"type": "wait", "seconds": 9999}])
    assert validate_steps([{"type": "tap", "x": 1, "y": 2}])


def test_binderfs_with_empty_devices_fails(monkeypatch):
    from app.services import hostcheck

    monkeypatch.setattr(hostcheck.os.path, "exists", lambda p: False)
    monkeypatch.setattr(hostcheck, "_kernel_config", lambda: {"CONFIG_ANDROID_BINDER_IPC": "y", "CONFIG_ANDROID_BINDER_DEVICES": '""'})

    class FakePath:
        def __init__(self, *_):
            pass

        def read_text(self):
            return "nodev\tbinder\n"

    monkeypatch.setattr(hostcheck, "Path", FakePath)
    assert hostcheck._binder_check().status == "fail"


def test_arm_only_apk_warning(tmp_path):
    import zipfile

    from app.services.apk import inspect_apk

    p = tmp_path / "oyun.apk"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("AndroidManifest.xml", b"x")
        z.writestr("classes.dex", b"dex")
        z.writestr("lib/arm64-v8a/libgame.so", b"\x7fELF")
    notes = " ".join(inspect_apk(p)["risk_notes"])
    assert "ARM" in notes and "native bridge" in notes


def test_initial_password_file_given_to_data_dir_owner(monkeypatch, tmp_path):
    """Root olarak çalışan konteyner dosyayı data klasörünün sahibine devretmeli (0600 kalarak)."""
    import os
    import stat
    from types import SimpleNamespace

    from app import security

    f = tmp_path / "initial-admin-password.txt"
    f.write_text("x")
    f.chmod(0o600)
    real_stat = os.stat
    calls = []

    def fake_stat(p, *a, **k):
        r = real_stat(p, *a, **k)
        if os.fspath(p) == os.fspath(f):  # dosya "root"a ait gibi davran
            return SimpleNamespace(st_uid=0, st_gid=0, st_mode=r.st_mode)
        return SimpleNamespace(st_uid=1000, st_gid=1000, st_mode=r.st_mode)

    monkeypatch.setattr(security.Path, "stat", lambda self, *a, **k: fake_stat(self))
    monkeypatch.setattr(security.os, "chown", lambda p, u, g: calls.append((os.fspath(p), u, g)), raising=False)
    security.give_to_data_dir_owner(f)
    assert calls == [(os.fspath(f), 1000, 1000)]
    assert stat.S_IMODE(real_stat(f).st_mode) == 0o600 or os.name == "nt"


def test_initial_password_file_chown_failure_is_ignored(monkeypatch, tmp_path):
    from app import security

    f = tmp_path / "p.txt"
    f.write_text("x")

    def boom(*a):
        raise PermissionError

    monkeypatch.setattr(security.os, "chown", boom, raising=False)
    monkeypatch.setattr(security.Path, "stat", lambda self, *a, **k: type("S", (), {"st_uid": 1 if self == f else 2, "st_gid": 1})())
    security.give_to_data_dir_owner(f)  # hata fırlatmamalı
