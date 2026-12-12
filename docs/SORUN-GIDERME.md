# BY-HKN — Sorun Giderme

Önce her zaman: `./scripts/check-host.sh` ve panelde **Sistem & Kapasite** sayfası.
API kayıtları: `docker compose logs -f api` · Cihaz konteyneri kayıtları: `docker logs byhkn-dev-<ID>`

## Kurulum (WSL2)
| Belirti | Çözüm |
|---|---|
| `wsl --install`: `HCS_E_HYPERV_NOT_INSTALLED` / "Sanallaştırma etkinleştirilmediği için" | BIOS'ta sanallaştırmayı açın (Intel: VT-x/VTx, AMD: SVM). Yeniden başlatmak tek başına çözmez. HP: F10 → Security → System Security |
| Ubuntu ilk kurulumunda parolalar eşleşmedi, kurulum yarıda kaldı (`id: ... no such user`) | PowerShell: `wsl -d Ubuntu-24.04 -u root useradd -m -s /bin/bash -G sudo KULLANICI`, sonra `wsl -d Ubuntu-24.04 -u root passwd KULLANICI`. `/etc/wsl.conf` içine `[user]` altına `default=KULLANICI` yazıp `wsl --shutdown` |
| Docker açılmıyor: `Extension addrtype revision 0 not supported, missing kernel module?` | Özel çekirdeğin modülleri kurulmamış/yüklenmemiş: [WSL2.md](WSL2.md) adım 5 (`make modules_install` + `/etc/modules-load.d/byhkn-docker.conf`), sonra `sudo systemctl restart docker` |

## Panel açılmıyor
| Belirti | Çözüm |
|---|---|
| `localhost:8080` yanıt vermiyor | `docker compose ps` — iki servis `running` olmalı. Değilse `docker compose logs web api` |
| "Sunucuya bağlanılamadı" | API çökmüş olabilir: `docker compose restart api` |
| Parolayı bilmiyorum | `cat data/initial-admin-password.txt` ("Permission denied" alırsanız eski sürümdür: `sudo cat data/initial-admin-password.txt`). Dosya yoksa ve parolayı unuttuysanız: `./scripts/stop.sh`, `.env` içinde `BYHKN_ADMIN_PASSWORD` ayarlayın, `data/byhkn.db` dosyasını **yedekleyip** silin (tüm kayıtlar sıfırlanır) |
| "Çok fazla hatalı deneme" | 15 dakika bekleyin (giriş kilidi) |
| WSL2: Ubuntu penceresini kapatınca panel kapanıyor / `502 Bad Gateway` | WSL boşta kalan Ubuntu'yu kapatıyor. `.wslconfig` içinde `[wsl2]` altına `vmIdleTimeout=-1`, `[general]` altına `instanceIdleTimeout=-1` ekleyin, sonra `wsl --shutdown` (bkz. [WINDOWS11.md](WINDOWS11.md) adım 3) |

## Cihaz başlamıyor
| Panel mesajı | Anlamı / çözüm |
|---|---|
| "Bu sistem gerçek Android cihazı çalıştıramıyor: Binder…" | Çekirdekte binder yok. Linux: `sudo ./scripts/install-binder.sh`. WSL2: [WSL2.md](WSL2.md) |
| `binderfs var ama CONFIG_ANDROID_BINDER_DEVICES=""` | Çekirdeğiniz binderfs'i boş aygıt listesiyle derlenmiş; Redroid bu düzende açılmaz. Farklı çekirdek kullanın |
| "Docker'a bağlanılamadı" | Docker çalışmıyor veya `/var/run/docker.sock` API konteynerine bağlı değil: `sudo systemctl start docker` |
| "Güvenlik nedeniyle başlatma reddedildi. Yetersiz RAM…" | **Bu bir hata değil, koruma.** Başka cihazları durdurun, cihaz RAM'ini düşürün veya `BYHKN_RESERVE_RAM_MB` değerini (dikkatle) azaltın |
| "Sunucu CPU kullanımı… çok yüksek" | Önyüklenen cihazlar bitene kadar bekleyin (önyükleme en yoğun andır) |
| "Önyükleme 240 sn içinde tamamlanmadı" | İlk açılış yavaştır; imaj indiriliyor olabilir. `BYHKN_BOOT_TIMEOUT_SECONDS=600` deneyin. Yavaş diskte (HDD) uzun sürer |
| "Konteyner önyükleme sırasında kapandı" | Mesajdaki son kayıtlara bakın. Sık neden: binder, SELinux/AppArmor kısıtı, yetersiz bellek (OOM). `dmesg | tail` |
| İlk başlatma çok uzun sürüyor | Redroid imajı (~1 GB) indiriliyor. `docker pull redroid/redroid:13.0.0-latest` ile önceden indirebilirsiniz |

## Ekran görünmüyor / yavaş
- Izgarada ekranlar 1 kare/sn civarındadır; bu bilinçli bir sınırdır. Büyütülen cihaz ~4 kare/sn akar.
- "Akış sınırı doldu": aynı anda en fazla `BYHKN_STREAM_MAX_ACTIVE` (16) akış açılır. Sayfa başına daha az ekran seçin.
- Sunucu CPU'su %70'i geçince kare hızı otomatik yarıya, %85'i geçince üçte birine düşer.

## APK sorunları
| Mesaj | Çözüm |
|---|---|
| "Bu dosya geçerli bir APK (ZIP) değil" | Dosya bozuk veya APK değil. `.xapk`/`.apks` paketlerini açıp ana APK'yı yükleyin |
| `INSTALL_FAILED_NO_MATCHING_ABIS` | APK yalnızca ARM kodu içeriyor ve sunucunuz x86_64. Bkz. [BILINEN-EKSIKLER.md](BILINEN-EKSIKLER.md) → native bridge |
| `INSTALL_FAILED_OLDER_SDK` | APK'nın minSdk değeri cihazın Android sürümünden yüksek. Daha yeni Android sürümlü cihaz kullanın |
| "Bu cihaz başka bir müşteriye atanmış" | Müşteri izolasyonu. Cihazın müşteri atamasını değiştirin (veri silinir) |

## Test sonuçları
- **"Uygulama çalışmıyor"**: uygulama çökmüş veya kapanmış olabilir; test ayrıntısındaki logcat'i indirin.
- **Rapor indirilemiyor — "tamamlanmış test kaydı yok"**: Rapor yalnızca gerçek test kayıtlarından üretilir. Önce test çalıştırın.

## Tam sıfırlama (DİKKAT: tüm veriler silinir)
```bash
./scripts/stop.sh
docker ps -aq --filter label=byhkn.device_id | xargs -r docker rm -f
docker volume ls -q --filter name=byhkn-dev- | xargs -r docker volume rm
rm -rf data
./scripts/start.sh
```
