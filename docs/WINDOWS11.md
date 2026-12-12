# BY-HKN — Windows 11 Kurulum Rehberi (Başlangıç Seviyesi)

Bu rehber, daha önce sunucu kurmamış birinin adım adım ilerleyebileceği şekilde yazıldı.

## Önce bilmeniz gereken tek şey

Android sanal cihazları Linux çekirdeğinin **binder** adlı bir özelliğine ihtiyaç duyar. Windows 11'de Linux, **WSL2** ile çalışır; ancak WSL2'nin Microsoft'un verdiği hazır çekirdeğinde binder **yoktur**. Bu yüzden iki yol var:

| Yol | Zorluk | Önerilen |
|---|---|---|
| **A) Ayrı bir Linux makine / sunucu** (eski bir PC'ye Ubuntu kurmak veya kiralık sunucu) | Kolay | ✅ En güvenilir |
| **B) Windows 11 + WSL2 + özel çekirdek** | Orta | Bu rehber + [WSL2.md](WSL2.md) |

Paneli Windows'tan, telefonunuzdan veya tabletinizden tarayıcıyla açabilirsiniz; cihazlar hangi makinede çalışıyorsa orada kaynak harcar.

---

## Yol B: Windows 11 üzerinde kurulum

### 1. Sistem gereksinimlerini kontrol edin
- Windows 11 (64 bit), **en az 16 GB RAM önerilir** (8 GB ile yalnızca 1–2 cihaz)
- En az 40 GB boş disk
- BIOS'ta **sanallaştırma açık** olmalı (Görev Yöneticisi → Performans → CPU → "Sanallaştırma: Etkin")
  - Kapalıysa `wsl --install` şu hatayı verir: `HCS_E_HYPERV_NOT_INSTALLED`. Yeniden başlatmak çözmez; BIOS'ta açmanız gerekir.
  - HP iş bilgisayarları (ProDesk/EliteDesk): açılışta **F10** → **Security → System Security → Virtualization Technology (VTx) = Enable** → F10 → File → Save Changes and Exit.
- Kurulum sırasında parola iki kez eşleşmezse ve kurulum yarıda kalırsa kullanıcı oluşmaz. Çözüm: [SORUN-GIDERME.md](SORUN-GIDERME.md) → "Kurulum".

### 2. WSL2 ve Ubuntu'yu kurun
1. Başlat menüsüne **PowerShell** yazın → sağ tık → **Yönetici olarak çalıştır**.
2. Şunu yazın ve Enter'a basın:
   ```powershell
   wsl --install -d Ubuntu-24.04
   ```
3. Bilgisayarı yeniden başlatın.
4. Açılan Ubuntu penceresinde bir kullanıcı adı ve parola belirleyin (bu parolayı unutmayın).

### 3. WSL2'ye yeterli kaynak verin
Not Defteri'ni açın, aşağıdakini yazın ve `C:\Users\KULLANICI_ADINIZ\.wslconfig` olarak kaydedin (dosya türü: "Tüm dosyalar"):
```ini
[wsl2]
memory=12GB
processors=6
swap=4GB
vmIdleTimeout=-1

[general]
instanceIdleTimeout=-1
```
> 16 GB RAM'li bilgisayarda `memory=10GB`–`12GB` makuldür. Windows'a en az 4 GB bırakın. `processors` değerini işlemcinizin çekirdek sayısından büyük yazmayın.
>
> **`instanceIdleTimeout=-1` / `vmIdleTimeout=-1` önemlidir:** Bunlar olmadan WSL, açık Ubuntu penceresi kalmayınca Ubuntu'yu birkaç saniye içinde kapatır; panel ve çalışan cihazlar da onunla birlikte kapanır (tarayıcıda `502` görürsünüz).
>
> **Windows 10 (22H2, 19045)** de aynı adımlarla çalışır; ilk gerçek doğrulama Windows 10 Pro'da yapıldı (bkz. [TEST-RAPORU.md](TEST-RAPORU.md)).

### 4. Android için özel çekirdeği kurun
[WSL2.md](WSL2.md) dosyasındaki **"Özel çekirdek"** bölümünü uygulayın. (Yaklaşık 30–60 dakika sürer, bir kez yapılır.)

### 5. Docker'ı Ubuntu içine kurun
Ubuntu penceresinde sırayla:
```bash
sudo apt update && sudo apt install -y ca-certificates curl git
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
```
Ubuntu penceresini kapatın, PowerShell'de `wsl --shutdown` yazın, Ubuntu'yu tekrar açın.

> Docker Desktop yerine WSL içine doğrudan Docker kurmanızı öneririz; çünkü Docker Desktop kendi ayrı WSL dağıtımını kullanır ve özel çekirdek ayarını orada doğrulamak zordur.

### 6. BY-HKN'yi indirin ve başlatın
```bash
cd ~
git clone https://github.com/hknkaradogan-cpu/by-hkn-virtual-device-lab.git
cd by-hkn-virtual-device-lab
./scripts/check-host.sh
./scripts/start.sh
```

`check-host.sh` kırmızı ✗ gösteriyorsa **cihazlar başlamaz** — panel bunu dürüstçe gösterir. Çözüm için [SORUN-GIDERME.md](SORUN-GIDERME.md).

### 7. Paneli açın
Windows'ta tarayıcıda **http://localhost:8080** adresine gidin.
İlk parola için Ubuntu'da:
```bash
cat data/initial-admin-password.txt
```
Giriş yaptıktan sonra **Hesap** sayfasından parolanızı değiştirin.

### 8. Telefonunuzdan erişmek isterseniz (aynı Wi-Fi)
1. `.env` dosyasında `BYHKN_BIND=0.0.0.0` yapın, `./scripts/stop.sh && ./scripts/start.sh` çalıştırın.
2. WSL2 yerel ağdan doğrudan erişilemeyebilir; Windows 11 22H2+ için `.wslconfig` içine `networkingMode=mirrored` ekleyip `wsl --shutdown` yapın.
3. Telefondan `http://BILGISAYAR_IP:8080` adresine gidin. (IP için PowerShell: `ipconfig`)
4. Windows Güvenlik Duvarı izin isterse yalnızca **Özel ağ** için izin verin.

> ⚠️ Paneli internete açmayın (modem port yönlendirmesi yapmayın). Uzaktan erişim gerekiyorsa VPN (ör. WireGuard, Tailscale ücretsiz katmanı) kullanın.

## Günlük kullanım
| İşlem | Komut (Ubuntu penceresinde, proje klasöründe) |
|---|---|
| Başlat | `./scripts/start.sh` |
| Durdur | `./scripts/stop.sh` |
| Durum | `docker compose ps` |
| Kayıtlar | `docker compose logs -f api` |
| Güncelle | `git pull && ./scripts/start.sh` |
