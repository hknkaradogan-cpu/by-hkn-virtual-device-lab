#!/usr/bin/env bash
# BY-HKN Virtual Device Lab — tek komutla durdur
# Çalışan Android cihaz konteynerlerini de durdurur. Cihaz verileri korunur.
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== BY-HKN durduruluyor =="
ids=$(docker ps -q --filter "label=byhkn.device_id" || true)
if [ -n "$ids" ]; then
  echo "• $(echo "$ids" | wc -w) Android cihaz konteyneri durduruluyor…"
  docker stop -t 20 $ids >/dev/null
fi
docker compose down
echo "Durduruldu. Veriler 'data/' klasöründe ve Docker birimlerinde korunur."
echo "Tüm cihaz verilerini SİLMEK için: ./scripts/stop.sh && docker volume ls -q --filter name=byhkn-dev- | xargs -r docker volume rm"
