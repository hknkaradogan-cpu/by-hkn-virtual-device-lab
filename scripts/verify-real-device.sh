#!/usr/bin/env bash
# BY-HKN — GERÇEK cihaz doğrulaması (uçtan uca).
# API üzerinden bir Redroid cihazı oluşturur, başlatır, önyüklemeyi bekler, ekran görüntüsü alır,
# ADB ile komut çalıştırır, durdurur ve siler. Simülasyon modunda çalışmayı REDDEDER.
# Kullanım: BYHKN_USER=admin BYHKN_PASS='parola' ./scripts/verify-real-device.sh [http://localhost:8080]
set -euo pipefail
BASE=${1:-http://localhost:8080}
U=${BYHKN_USER:-admin}; P=${BYHKN_PASS:?BYHKN_PASS ortam değişkeni gerekli}
VER=${BYHKN_TEST_ANDROID:-13.0.0}
command -v python3 >/dev/null || { echo "python3 gerekli"; exit 1; }
j(){ python3 -c "import sys,json;d=json.load(sys.stdin);print($1)"; }

TOKEN=$(curl -fsS -X POST "$BASE/api/auth/login" -H 'Content-Type: application/json' \
  --data "$(python3 -c 'import json,sys;print(json.dumps({"username":sys.argv[1],"password":sys.argv[2]}))' "$U" "$P")" | j 'd["access_token"]')
H="Authorization: Bearer $TOKEN"
SIM=$(curl -fsS "$BASE/api/system/health" | j 'd["simulated"]')
[ "$SIM" = "True" ] && { echo "HATA: Sunucu SİMÜLASYON modunda. Gerçek cihaz doğrulaması yapılamaz."; exit 2; }

echo "1) Uyumluluk kontrolü"
curl -fsS -H "$H" "$BASE/api/system/host-check" | python3 -c '
import sys,json;d=json.load(sys.stdin)
for c in d["checks"]: print("   ", {"ok":"✓","warn":"!","fail":"✗"}[c["status"]], c["title"], "-", c["detail"])
sys.exit(0 if d["compatible"] else 1)' || { echo "Sistem uyumsuz. Doğrulama durduruldu."; exit 1; }

NAME="dogrulama-$(date +%s)"
echo "2) Cihaz oluşturuluyor: $NAME (Android $VER)"
ID=$(curl -fsS -X POST -H "$H" -H 'Content-Type: application/json' "$BASE/api/devices" \
  --data "{\"name\":\"$NAME\",\"android_version\":\"$VER\",\"ram_mb\":2048,\"cpus\":2}" | j 'd["id"]')
cleanup(){
  curl -fsS -X POST -H "$H" "$BASE/api/devices/$ID/stop" >/dev/null 2>&1 || true
  # Cihaz durana kadar bekle; "stopping" durumunda silme 409 döner ve geride kayıt kalır.
  for _ in $(seq 1 60); do
    curl -fsS -X DELETE -H "$H" "$BASE/api/devices/$ID" >/dev/null 2>&1 && { echo "   ✓ Doğrulama cihazı silindi"; return; }
    sleep 3
  done
  echo "   ! Doğrulama cihazı ($NAME) silinemedi; panelden elle silin."
}
trap cleanup EXIT

echo "3) Başlatılıyor (ilk seferde imaj indirileceği için birkaç dakika sürebilir)"
curl -fsS -X POST -H "$H" "$BASE/api/devices/$ID/start" >/dev/null
T0=$(date +%s)
while true; do
  ST=$(curl -fsS -H "$H" "$BASE/api/devices" | python3 -c "import sys,json;d=[x for x in json.load(sys.stdin) if x['id']==$ID][0];print(d['status']+'|'+d['status_message'].replace(chr(10),' ')[:300])")
  case "${ST%%|*}" in
    running) echo "   ✓ Android önyüklendi ($(( $(date +%s)-T0 )) sn)"; break;;
    error) echo "   ✗ Başlatılamadı: ${ST#*|}"; exit 1;;
  esac
  [ $(( $(date +%s)-T0 )) -gt 900 ] && { echo "   ✗ 15 dk içinde açılmadı"; exit 1; }
  sleep 5
done

echo "4) Ekran görüntüsü"
curl -fsS -H "$H" "$BASE/api/devices/$ID/screenshot" -o "/tmp/$NAME.png"
head -c 4 "/tmp/$NAME.png" | grep -q PNG && echo "   ✓ /tmp/$NAME.png ($(stat -c %s /tmp/$NAME.png) bayt)" || { echo "   ✗ PNG alınamadı"; exit 1; }

echo "5) ADB ile giriş ve paket listesi"
curl -fsS -X POST -H "$H" -H 'Content-Type: application/json' "$BASE/api/devices/$ID/input" --data '{"kind":"key","key":"KEYCODE_HOME"}' >/dev/null && echo "   ✓ Tuş gönderildi"
curl -fsS -H "$H" "$BASE/api/devices/$ID/packages" >/dev/null && echo "   ✓ Paket listesi alındı"

echo
echo "SONUÇ: GERÇEK Android cihazı başlatıldı, kontrol edildi ve kapatılıyor. ✓"
