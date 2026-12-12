"""Ana makinenin Redroid (Android konteyner) çalıştırmaya uygunluğunu DÜRÜSTÇE kontrol eder.

Hiçbir kontrol "varsayılan olarak başarılı" sayılmaz. Bilinmeyen durum 'bilinmiyor' olarak raporlanır
ve gerçek cihaz başlatmayı engeller.
"""
from __future__ import annotations

import gzip
import os
import platform
import shutil
import subprocess
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..config import get_settings


@dataclass
class Check:
    key: str
    title: str
    status: str  # ok, warn, fail
    detail: str
    fix: str = ""


@dataclass
class HostReport:
    compatible: bool
    runtime: str
    simulated: bool
    kernel: str
    arch: str
    is_wsl: bool
    checks: list[Check] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["summary"] = (
            "SİMÜLASYON modu: gerçek Android cihaz çalıştırılmaz."
            if self.simulated
            else ("Sistem gerçek Android cihazları çalıştırmaya uygun." if self.compatible
                  else "Sistem şu anda gerçek Android cihazı çalıştıramaz. Ayrıntılar aşağıda.")
        )
        return d


def _kernel_config() -> dict[str, str]:
    cfg: dict[str, str] = {}
    candidates = [Path("/proc/config.gz"), Path(f"/boot/config-{platform.release()}")]
    for p in candidates:
        try:
            text = gzip.open(p, "rt").read() if p.suffix == ".gz" else p.read_text()
        except OSError:
            continue
        for line in text.splitlines():
            if line.startswith("CONFIG_") and "=" in line:
                k, v = line.split("=", 1)
                cfg[k] = v
            elif line.startswith("# CONFIG_") and line.endswith(" is not set"):
                cfg[line[2:].split(" ")[0]] = "n"
        break
    return cfg


def _binder_check() -> Check:
    devs = [p for p in ("/dev/binder", "/dev/binderfs/binder", "/dev/hwbinder") if os.path.exists(p)]
    try:
        fs = Path("/proc/filesystems").read_text()
    except OSError:
        fs = ""
    has_binderfs = "binder" in fs
    cfg = _kernel_config()
    binder_cfg = cfg.get("CONFIG_ANDROID_BINDER_IPC")
    fix = (
        "Çekirdekte binder desteği gerekiyor. Ubuntu: 'sudo apt install linux-modules-extra-$(uname -r)' ve "
        "'sudo modprobe binder_linux devices=binder,hwbinder,vndbinder'. WSL2 için docs/WSL2.md içindeki "
        "özel çekirdek adımlarına bakın."
    )
    if devs or has_binderfs:
        return Check("binder", "Android Binder çekirdek desteği", "ok",
                     f"Binder bulundu ({', '.join(devs) or 'binderfs'}).")
    if binder_cfg in ("y", "m"):
        return Check("binder", "Android Binder çekirdek desteği", "warn",
                     f"Çekirdek binder ile derlenmiş (CONFIG_ANDROID_BINDER_IPC={binder_cfg}) ama modül yüklü değil.",
                     "sudo modprobe binder_linux devices=binder,hwbinder,vndbinder")
    detail = "Binder bulunamadı."
    if binder_cfg == "n":
        detail += " Çekirdek yapılandırmasında CONFIG_ANDROID_BINDER_IPC kapalı."
    return Check("binder", "Android Binder çekirdek desteği", "fail", detail, fix)


def _docker_check() -> Check:
    try:
        import docker  # noqa: PLC0415

        client = docker.from_env(timeout=5)
        info = client.info()
        return Check("docker", "Docker servisi", "ok",
                     f"Docker {info.get('ServerVersion', '?')} erişilebilir, {info.get('NCPU')} CPU, "
                     f"{round(info.get('MemTotal', 0) / 2**30, 1)} GB RAM görünüyor.")
    except Exception as e:  # noqa: BLE001
        return Check("docker", "Docker servisi", "fail", f"Docker'a bağlanılamadı: {e.__class__.__name__}: {str(e)[:200]}",
                     "Docker kurulu ve çalışıyor olmalı. Backend konteynerinde /var/run/docker.sock bağlı olmalı.")


def _adb_check() -> Check:
    adb = shutil.which(get_settings().adb_path) or (get_settings().adb_path if os.path.exists(get_settings().adb_path) else None)
    if not adb:
        return Check("adb", "ADB (Android Debug Bridge)", "fail", "adb komutu bulunamadı.",
                     "Debian/Ubuntu: sudo apt install adb (Docker imajında hazır gelir).")
    try:
        out = subprocess.run([adb, "version"], capture_output=True, text=True, timeout=10).stdout.splitlines()[0]
    except Exception as e:  # noqa: BLE001
        return Check("adb", "ADB (Android Debug Bridge)", "fail", f"adb çalıştırılamadı: {e}")
    return Check("adb", "ADB (Android Debug Bridge)", "ok", out)


def _arch_check() -> Check:
    m = platform.machine().lower()
    if m in ("x86_64", "amd64", "aarch64", "arm64"):
        return Check("arch", "İşlemci mimarisi", "ok", f"{m} destekleniyor.")
    return Check("arch", "İşlemci mimarisi", "fail", f"{m} Redroid tarafından desteklenmiyor.")


def _cgroup_check() -> Check:
    if Path("/sys/fs/cgroup/cgroup.controllers").exists():
        ctr = Path("/sys/fs/cgroup/cgroup.controllers").read_text().split()
        missing = [c for c in ("cpu", "memory") if c not in ctr]
        if missing:
            return Check("cgroup", "Kaynak sınırlama (cgroup)", "warn",
                         f"cgroup v2 var ama şu denetleyiciler eksik: {', '.join(missing)}. RAM/CPU sınırları uygulanamayabilir.")
        return Check("cgroup", "Kaynak sınırlama (cgroup)", "ok", "cgroup v2: cpu ve memory denetleyicileri mevcut.")
    if Path("/sys/fs/cgroup/memory").exists():
        return Check("cgroup", "Kaynak sınırlama (cgroup)", "ok", "cgroup v1 mevcut.")
    return Check("cgroup", "Kaynak sınırlama (cgroup)", "warn", "cgroup bilgisi okunamadı (konteyner içinde olabilir).")


def run_host_check(include_docker: bool = True) -> HostReport:
    s = get_settings()
    release = platform.release()
    is_wsl = "microsoft" in release.lower() or "wsl" in release.lower()
    rep = HostReport(compatible=False, runtime=s.runtime, simulated=s.is_simulated,
                     kernel=release, arch=platform.machine(), is_wsl=is_wsl)
    rep.checks.append(Check("os", "İşletim sistemi", "ok" if platform.system() == "Linux" else "fail",
                            f"{platform.system()} {release}" + (" (WSL2)" if is_wsl else ""),
                            "" if platform.system() == "Linux" else "Linux veya Windows 11 + WSL2 gerekir."))
    rep.checks.append(_arch_check())
    rep.checks.append(_binder_check())
    rep.checks.append(_cgroup_check())
    rep.checks.append(_adb_check())
    if include_docker:
        rep.checks.append(_docker_check())
    if is_wsl:
        rep.checks.append(Check("wsl", "WSL2 uyarısı", "warn",
                                "WSL2'nin varsayılan Microsoft çekirdeğinde binder yoktur; özel çekirdek gerekir.",
                                "docs/WSL2.md"))
    rep.compatible = all(c.status != "fail" for c in rep.checks) and not any(
        c.key == "binder" and c.status != "ok" for c in rep.checks
    )
    return rep
