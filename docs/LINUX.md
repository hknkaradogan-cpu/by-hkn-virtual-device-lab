# BY-HKN — Linux Sunucu Kurulumu

En güvenilir kurulum yoludur. Ubuntu 22.04 / 24.04 (x86_64 veya ARM64) üzerinde anlatılmıştır; Debian benzer şekilde çalışır.

## 1. Sistemi hazırlayın
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git curl ca-certificates
```

## 2. Docker
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
# Oturumu kapatıp açın (veya: newgrp docker)
docker run --rm hello-world
```

## 3. Android çekirdek desteği (binder)
```bash
git clone https://github.com/hknkaradogan-cpu/by-hkn-virtual-device-lab.git
cd by-hkn-virtual-device-lab
sudo ./scripts/install-binder.sh
./scripts/check-host.sh
```
`install-binder.sh`, `linux-modules-extra-$(uname -r)` paketini kurar, `binder_linux` modülünü yükler ve açılışta otomatik yüklenmesini sağlar.

> **Bulut sunucularda dikkat:** Bazı sağlayıcıların özel çekirdeklerinde (`-aws`, `-azure`, `-gcp`, `-kvm`) binder modülü bulunmayabilir. `check-host.sh` ✗ verirse genel çekirdeğe geçin: `sudo apt install linux-generic` → yeniden başlatın.
>
> **OpenVZ/LXC tabanlı VPS'lerde çalışmaz** (çekirdek modülü yüklenemez). KVM tabanlı sunucu veya fiziksel makine gerekir.

## 4. Başlatın
```bash
./scripts/start.sh
```
- `.env` dosyası otomatik oluşturulur (rastgele gizli anahtar ile).
- Panel varsayılan olarak yalnızca **127.0.0.1:8080** üzerinde dinler.
- İlk parola: `cat data/initial-admin-password.txt`

## 5. Uzaktan erişim (güvenli)
Sunucu uzaktaysa paneli internete açmak yerine SSH tüneli kullanın:
```bash
# Kendi bilgisayarınızda:
ssh -L 8080:127.0.0.1:8080 kullanici@sunucu-ip
# Tarayıcı: http://localhost:8080
```
Yerel ağda paylaşmak için `.env` içinde `BYHKN_BIND=0.0.0.0`. İnternete açacaksanız önüne HTTPS'li bir ters vekil (Caddy/Nginx + Let's Encrypt) koyun ve güvenlik duvarında yalnızca 443'ü açın.

## 6. Gerçek cihaz doğrulaması
```bash
BYHKN_PASS='panel-parolaniz' ./scripts/verify-real-device.sh
```
Bu betik bir cihaz oluşturur, başlatır, Android'in açılmasını bekler, ekran görüntüsü alır, ADB komutu gönderir ve cihazı siler. **"SONUÇ: GERÇEK Android cihazı başlatıldı"** satırını görmeden kurulumu tamam saymayın.

## 7. Kapasite testi
Panel → **Sistem & Kapasite** → **Gerçek kapasite testi**. Sunucunuzda kaç cihazın kararlı çalıştığını ölçer.

## PostgreSQL (isteğe bağlı)
Varsayılan SQLite tek sunucu için yeterlidir. PostgreSQL için:
1. `backend/requirements.txt` sonuna `psycopg[binary]>=3.1` ekleyin.
2. `.env`: `BYHKN_DATABASE_URL=postgresql+psycopg://byhkn:parola@db:5432/byhkn`
3. `docker-compose.yml`'e bir `postgres:16` servisi ekleyin ve `./scripts/start.sh`.
> Not: Şema `create_all` ile oluşturulur; SQLite'tan veri taşıma aracı henüz yoktur.

## Yedekleme
```bash
./scripts/stop.sh
tar czf byhkn-yedek-$(date +%F).tgz data .env
```
Cihaz verileri Docker birimlerindedir (`docker volume ls | grep byhkn-dev-`).
