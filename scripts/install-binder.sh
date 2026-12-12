#!/usr/bin/env bash
# Ubuntu/Debian: Redroid için binder çekirdek modülünü yükler ve açılışta kalıcı yapar.
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "sudo ile çalıştırın: sudo $0"; exit 1; }
if ! modinfo binder_linux >/dev/null 2>&1; then
  echo "binder_linux modülü bulunamadı, linux-modules-extra kuruluyor…"
  apt-get update && apt-get install -y "linux-modules-extra-$(uname -r)" || {
    echo "Kurulamadı. Çekirdeğiniz binder içermiyor olabilir (bkz. docs/SORUN-GIDERME.md)."; exit 1; }
fi
modprobe binder_linux devices="binder,hwbinder,vndbinder"
echo "binder_linux" > /etc/modules-load.d/byhkn-binder.conf
echo 'options binder_linux devices=binder,hwbinder,vndbinder' > /etc/modprobe.d/byhkn-binder.conf
ls -l /dev/binder* 2>/dev/null || true
echo "Tamam: binder yüklendi ve açılışta otomatik yüklenecek."
