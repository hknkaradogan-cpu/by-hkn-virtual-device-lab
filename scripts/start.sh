#!/usr/bin/env bash
# BY-HKN Virtual Device Lab — tek komutla başlat
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== BY-HKN Virtual Device Lab başlatılıyor =="
command -v docker >/dev/null || { echo "Docker kurulu değil. docs/LINUX.md veya docs/WINDOWS11.md'ye bakın."; exit 1; }
docker info >/dev/null 2>&1 || { echo "Docker servisi çalışmıyor veya yetkiniz yok (sudo usermod -aG docker \$USER)."; exit 1; }

if [ ! -f .env ]; then
  cp .env.example .env
  secret=$(head -c 48 /dev/urandom | base64 | tr -d '/+=\n' | head -c 64)
  sed -i "s|^BYHKN_SECRET_KEY=.*|BYHKN_SECRET_KEY=${secret}|" .env
  echo "• .env oluşturuldu (rastgele gizli anahtar ile)."
fi
mkdir -p data

runtime=$(grep -E '^BYHKN_RUNTIME=' .env | cut -d= -f2 || echo redroid)
if [ "${runtime}" != "simulated" ]; then
  if ! ./scripts/check-host.sh; then
    echo
    echo "UYARI: Sistem gerçek Android cihazı çalıştırmaya uygun değil."
    echo "Panel yine de açılacak, ancak cihaz başlatma güvenli şekilde REDDEDİLECEK."
    echo "Sorunu çözmek için docs/SORUN-GIDERME.md dosyasına bakın."
    echo
  fi
fi

docker compose up -d --build
port=$(grep -E '^BYHKN_PORT=' .env | cut -d= -f2); port=${port:-8080}

echo -n "• Servisler bekleniyor"
for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:${port}/api/system/health" >/dev/null 2>&1; then echo " hazır."; break; fi
  echo -n "."; sleep 2
done

echo
echo "Panel adresi: http://localhost:${port}"
if [ -r data/initial-admin-password.txt ]; then
  echo "İlk giriş bilgileri (data/initial-admin-password.txt):"
  sed 's/^/   /' data/initial-admin-password.txt
elif [ -f data/initial-admin-password.txt ]; then
  # Eski sürümler dosyayı root sahipliğinde yazıyordu.
  echo "İlk giriş bilgileri için: sudo cat data/initial-admin-password.txt"
fi
echo "Durdurmak için: ./scripts/stop.sh"
