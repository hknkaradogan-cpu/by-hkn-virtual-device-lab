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
    """Redroid /dev/binder (veya binderfs içinde binder, hwbinder, vndbinder) bekler.

    Not: Yalnızca binderfs olup CONFIG_ANDROID_BINDER_DEVICES="" ile derlenmiş çekirdeklerde
    Redroid açılmaz (bkz. redroid-doc #44, #859). Bu durum 'fail' sayılır.
    """
    title = "Android Binder çekirdek desteği"
    fix = (
        "Çekirdekte binder desteği gerekiyor. Ubuntu: 'sudo apt install linux-modules-extra-$(uname -r)' ve "
        "'sudo ./scripts/install-binder.sh'. WSL2 için docs/WSL2.md içindeki özel çekirdek adımlarına bakın."
    )
    devs = [p for p in ("/dev/binder", "/dev/binderfs/binder", "/dev/hwbinder") if os.path.exists(p)]
    try:
        has_binderfs = "binder" in Path("/proc/filesystems").read_text()
    except OSError:
        has_binderfs = False
    cfg = _kernel_config()
    binder_cfg = cfg.get("CONFIG_ANDROID_BINDER_IPC")
    devices_cfg = cfg.get("CONFIG_ANDROID_BINDER_DEVICES")
    if devs:
        return Check("binder", title, "ok", f"Binder aygıtı bulundu: {', '.join(devs)}.")
    if has_binderfs:
        if devices_cfg in ('""', ""):
            return Check("binder", title, "fail",
                         'binderfs var ama çekirdek CONFIG_ANDROID_BINDER_DEVICES="" ile derlenmiş; Redroid bu çekirdekte açılmaz.',
                         'Çekirdeği CONFIG_ANDROID_BINDER_DEVICES="binder,hwbinder,vndbinder" ile derleyin veya farklı çekirdek kullanın.')
        return Check("binder", title, "warn",
                     "binderfs dosya sistemi mevcut, /dev/binder aygıtı yok. Redroid çoğu dağıtımda bu düzende çalışır; "
                     "kesin sonuç için scripts/verify-real-device.sh ile gerçek önyükleme testi yapın.",
                     "Sorun olursa: sudo ./scripts/install-binder.sh")
    if binder_cfg in ("y", "m"):
        return Check("binder", title, "fail",
                     f"Çekirdek binder ile derlenmiş (CONFIG_ANDROID_BINDER_IPC={binder_cfg}) ama modül yüklü değil.",
                     "sudo ./scripts/install-binder.sh")
    detail = "Binder bulunamadı."
    if binder_cfg == "n":
        detail += " Çekirdek yapılandırmasında CONFIG_ANDROID_BINDER_IPC kapalı."
    return Check("binder", title, "fail", detail, fix)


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
    # 'warn' gerçek başlatmayı engellemez; gerçek sonuç önyükleme denemesiyle ölçülür ve hata olarak raporlanır.
    rep.compatible = all(c.status != "fail" for c in rep.checks)
    return rep
