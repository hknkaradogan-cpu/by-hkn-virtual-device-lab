"""ADB sarmalayıcısı. Tüm komutlar argüman listesiyle çalışır (kabuk enjeksiyonu yok)."""
from __future__ import annotations

import re
import shlex
import subprocess
from pathlib import Path

from ..config import get_settings


class AdbError(RuntimeError):
    pass


_SAFE_PKG = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
_SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9_.]+/[A-Za-z0-9_.$]+$")


def safe_package(pkg: str) -> str:
    if not _SAFE_PKG.match(pkg or ""):
        raise AdbError(f"Geçersiz paket adı: {pkg!r}")
    return pkg


class Adb:
    def __init__(self, serial: str):
        self.serial = serial
        self.bin = get_settings().adb_path

    def _run(self, args: list[str], timeout: float = 30, binary: bool = False, check: bool = True):
        cmd = [self.bin, "-s", self.serial, *args]
        try:
            p = subprocess.run(cmd, capture_output=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            raise AdbError(f"ADB komutu zaman aşımına uğradı: {' '.join(args[:3])}")
        except FileNotFoundError:
            raise AdbError("adb bulunamadı.")
        if check and p.returncode != 0:
            raise AdbError((p.stderr or p.stdout).decode(errors="replace").strip()[:500] or f"adb çıkış kodu {p.returncode}")
        return p.stdout if binary else p.stdout.decode(errors="replace")

    # Bağlantı
    @staticmethod
    def connect(addr: str, timeout: float = 10) -> bool:
        bin_ = get_settings().adb_path
        try:
            out = subprocess.run([bin_, "connect", addr], capture_output=True, text=True, timeout=timeout).stdout
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False
        return "connected" in out and "cannot" not in out

    @staticmethod
    def disconnect(addr: str) -> None:
        try:
            subprocess.run([get_settings().adb_path, "disconnect", addr], capture_output=True, timeout=10)
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass

    def shell(self, cmd: list[str], timeout: float = 30, check: bool = True) -> str:
        # adb shell argümanları cihazda kabukla birleştirilir; her birini tırnakla
        return self._run(["shell", " ".join(shlex.quote(c) for c in cmd)], timeout=timeout, check=check)

    def boot_completed(self) -> bool:
        try:
            return self.shell(["getprop", "sys.boot_completed"], timeout=8).strip() == "1"
        except AdbError:
            return False

    # Ekran
    def screencap_png(self) -> bytes:
        data = self._run(["exec-out", "screencap", "-p"], timeout=15, binary=True)
        if not data.startswith(b"\x89PNG"):
            raise AdbError("Ekran görüntüsü alınamadı.")
        return data

    def tap(self, x: int, y: int) -> None:
        self.shell(["input", "tap", str(int(x)), str(int(y))])

    def swipe(self, x1: int, y1: int, x2: int, y2: int, ms: int = 300) -> None:
        self.shell(["input", "swipe", *map(str, map(int, (x1, y1, x2, y2, ms)))])

    def text(self, value: str) -> None:
        # input text boşlukları %s ile ister
        clean = value.replace(" ", "%s")
        self.shell(["input", "text", clean])

    def keyevent(self, key: str | int) -> None:
        k = str(key)
        if not re.match(r"^(KEYCODE_[A-Z0-9_]+|\d{1,3})$", k):
            raise AdbError(f"Geçersiz tuş kodu: {k}")
        self.shell(["input", "keyevent", k])

    def screenrecord(self, seconds: int, dest: Path) -> Path:
        seconds = max(1, min(int(seconds), 180))
        remote = "/sdcard/byhkn_rec.mp4"
        self.shell(["screenrecord", "--time-limit", str(seconds), remote], timeout=seconds + 20)
        self._run(["pull", remote, str(dest)], timeout=60)
        self.shell(["rm", "-f", remote], check=False)
        return dest

    # Uygulamalar
    def install(self, apk: Path) -> str:
        return self._run(["install", "-r", "-g", str(apk)], timeout=300)

    def uninstall(self, pkg: str) -> str:
        return self._run(["uninstall", safe_package(pkg)], timeout=60, check=False)

    def packages(self, third_party: bool = True) -> list[str]:
        out = self.shell(["pm", "list", "packages", *(["-3"] if third_party else [])])
        return sorted(line.split(":", 1)[1].strip() for line in out.splitlines() if line.startswith("package:"))

    def launch(self, pkg: str, activity: str = "") -> str:
        safe_package(pkg)
        if activity:
            comp = activity if "/" in activity else f"{pkg}/{activity}"
            if not _SAFE_COMPONENT.match(comp):
                raise AdbError("Geçersiz aktivite adı.")
            return self.shell(["am", "start", "-W", "-n", comp], timeout=60)
        return self.shell(["monkey", "-p", pkg, "-c", "android.intent.category.LAUNCHER", "1"], timeout=60)

    def force_stop(self, pkg: str) -> None:
        self.shell(["am", "force-stop", safe_package(pkg)], check=False)

    def pidof(self, pkg: str) -> str:
        return self.shell(["pidof", safe_package(pkg)], check=False).strip()

    def monkey(self, pkg: str, events: int = 200, seed: int = 42) -> str:
        events = max(1, min(int(events), 5000))
        return self.shell(["monkey", "-p", safe_package(pkg), "-s", str(int(seed)), "--throttle", "100",
                           "--pct-syskeys", "0", "-v", str(events)], timeout=events * 0.5 + 60, check=False)

    def logcat_clear(self) -> None:
        self._run(["logcat", "-c"], timeout=15, check=False)

    def logcat_dump(self) -> str:
        return self._run(["logcat", "-d", "-v", "threadtime"], timeout=30, check=False)

    def ui_dump(self) -> str:
        self.shell(["uiautomator", "dump", "/sdcard/byhkn_ui.xml"], timeout=30, check=False)
        return self.shell(["cat", "/sdcard/byhkn_ui.xml"], timeout=15, check=False)

    def getprop(self, name: str) -> str:
        return self.shell(["getprop", name], check=False).strip()


def find_crashes(logcat: str, pkg: str = "") -> list[str]:
    """Logcat içinde çökme/ANR bloklarını bulur."""
    findings: list[str] = []
    lines = logcat.splitlines()
    for i, line in enumerate(lines):
        hit = ("FATAL EXCEPTION" in line) or (" ANR in " in line) or ("Fatal signal" in line)
        if not hit:
            continue
        block = "\n".join(lines[i : i + 15])
        if pkg and pkg not in block:
            continue
        findings.append(block)
    return findings
