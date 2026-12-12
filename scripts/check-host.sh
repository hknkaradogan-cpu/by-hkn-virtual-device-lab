#!/usr/bin/env bash
# BY-HKN — Ana makinenin gerçek Android (Redroid) çalıştırmaya uygunluğunu kontrol eder.
# Sahte başarı göstermez: eksik varsa çıkış kodu 1 döner.
set -u
ok=0; fail=0; warn=0
pass(){ echo -e "  \e[32m✓\e[0m $1"; ok=$((ok+1)); }
bad(){ echo -e "  \e[31m✗\e[0m $1"; [ -n "${2:-}" ] && echo -e "      → Çözüm: $2"; fail=$((fail+1)); }
wrn(){ echo -e "  \e[33m!\e[0m $1"; [ -n "${2:-}" ] && echo -e "      → $2"; warn=$((warn+1)); }

echo "BY-HKN Virtual Device Lab — sistem uyumluluk kontrolü"
echo "Çekirdek: $(uname -r)  Mimari: $(uname -m)"
[ "$(uname -s)" = "Linux" ] && pass "Linux" || bad "Linux değil" "Windows'ta WSL2 kullanın (docs/WSL2.md)"
case "$(uname -m)" in x86_64|aarch64) pass "Mimari destekleniyor";; *) bad "Mimari desteklenmiyor: $(uname -m)";; esac
if grep -qiE "microsoft|wsl" /proc/version 2>/dev/null; then wrn "WSL2 algılandı" "Varsayılan WSL çekirdeğinde binder YOKTUR. docs/WSL2.md'deki özel çekirdek adımları gerekir."; fi

if [ -e /dev/binder ] || [ -e /dev/binderfs/binder ]; then
  pass "Android Binder aygıtı mevcut"
elif grep -q binder /proc/filesystems 2>/dev/null; then
  if zcat /proc/config.gz 2>/dev/null | grep -q '^CONFIG_ANDROID_BINDER_DEVICES=""'; then
    bad 'binderfs var ama CONFIG_ANDROID_BINDER_DEVICES="" (Redroid açılmaz)' "Farklı çekirdek kullanın veya binder,hwbinder,vndbinder ile derleyin."
  else
    wrn "binderfs mevcut (/dev/binder yok)" "Çoğu sistemde çalışır; kesin sonuç: ./scripts/verify-real-device.sh"
  fi
elif lsmod 2>/dev/null | grep -q binder_linux; then
  pass "binder_linux modülü yüklü"
elif modinfo binder_linux >/dev/null 2>&1; then
  bad "binder_linux modülü var ama yüklü değil" "sudo ./scripts/install-binder.sh"
else
  bad "Binder desteği yok (Redroid çalışamaz)" "Ubuntu: sudo apt install linux-modules-extra-\$(uname -r) ve sudo ./scripts/install-binder.sh"
fi

if command -v docker >/dev/null 2>&1; then
  pass "Docker kurulu: $(docker --version | cut -d, -f1)"
  if docker info >/dev/null 2>&1; then pass "Docker servisi çalışıyor"; else bad "Docker servisine bağlanılamadı" "sudo systemctl start docker  ve  sudo usermod -aG docker \$USER (sonra oturumu kapatıp açın)"; fi
  if docker compose version >/dev/null 2>&1; then pass "Docker Compose: $(docker compose version --short)"; else bad "Docker Compose yok" "sudo apt install docker-compose-plugin"; fi
else
  bad "Docker kurulu değil" "docs/LINUX.md → Docker kurulumu"
fi

mem=$(awk '/MemTotal/{printf "%d", $2/1024}' /proc/meminfo)
cpus=$(nproc)
disk=$(df -BG --output=avail . | tail -1 | tr -dc 0-9)
echo "  • RAM: ${mem} MB  CPU: ${cpus}  Boş disk: ${disk} GB"
[ "$mem" -ge 8000 ] && pass "RAM yeterli (en az 8 GB)" || wrn "RAM düşük (${mem} MB)" "En az 8 GB önerilir; 4 GB ile yalnızca 1 cihaz çalışabilir."
[ "$disk" -ge 20 ] && pass "Disk yeterli" || wrn "Boş disk az (${disk} GB)" "Her Android imajı ~2-3 GB, her cihaz verisi 1-3 GB yer kaplar."
est=$(( (mem - 2048) / (2048 + 350) )); [ $est -lt 0 ] && est=0
echo "  • Tahmini eşzamanlı cihaz (2 GB RAM / cihaz): ${est}  (gerçek değer için panelden Kapasite Testi çalıştırın)"

echo
if [ $fail -eq 0 ]; then echo -e "\e[32mSONUÇ: Sistem gerçek Android cihazlarını çalıştırmaya uygun görünüyor.\e[0m"; exit 0
else echo -e "\e[31mSONUÇ: $fail sorun var. Gerçek Android cihazı bu haliyle ÇALIŞMAZ.\e[0m"; exit 1; fi
