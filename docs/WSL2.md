# BY-HKN — WSL2 Kurulumu ve Android (Binder) Çekirdeği

## Neden özel çekirdek?
Redroid, Android'in süreçler arası iletişim sistemi olan **binder**'a ihtiyaç duyar. Microsoft'un varsayılan WSL2 çekirdeğinde `CONFIG_ANDROID_BINDER_IPC` kapalıdır. Bu yüzden WSL2'de gerçek Android cihazı çalıştırmak için binder açık bir çekirdek derlemeniz gerekir. Bu işlem bir kez yapılır.

> BY-HKN bunu sizin yerinize gizlemez: binder yoksa panelde **"Sistem uyumsuz"** yazar ve cihaz başlatma reddedilir.

## Ön koşullar
- Windows 11, WSL2, Ubuntu 24.04 ([WINDOWS11.md](WINDOWS11.md) adım 1–3)
- ~15 GB geçici disk alanı, 30–60 dakika

## Özel çekirdek derleme (Ubuntu içinde)

```bash
# 1) Derleme araçları
sudo apt update
sudo apt install -y build-essential flex bison dwarves libssl-dev libelf-dev bc python3 pahole cpio git

# 2) Kullandığınız WSL çekirdeğinin kaynak kodu
uname -r          # ör. 6.6.87.2-microsoft-standard-WSL2
VER=$(uname -r | cut -d- -f1)
git clone --depth 1 -b linux-msft-wsl-$VER https://github.com/microsoft/WSL2-Linux-Kernel.git
cd WSL2-Linux-Kernel
#  (Etiket bulunamazsa: git clone --depth 1 https://github.com/microsoft/WSL2-Linux-Kernel.git)

# 3) Binder'ı aç
cp Microsoft/config-wsl .config
./scripts/config --enable CONFIG_ANDROID
./scripts/config --enable CONFIG_ANDROID_BINDER_IPC
./scripts/config --enable CONFIG_ANDROID_BINDERFS
./scripts/config --set-str CONFIG_ANDROID_BINDER_DEVICES "binder,hwbinder,vndbinder"
./scripts/config --set-str CONFIG_LOCALVERSION "-byhkn-android"
make olddefconfig

# 4) Derle (çekirdek sayısına göre 15-60 dk)
make -j$(nproc)

# 5) Modülleri Ubuntu'ya kur (ZORUNLU — Docker ağı bunlara ihtiyaç duyar)
#    Özel çekirdekte iptables/nat gibi özellikler modül (=m) olarak gelir; Microsoft'un
#    modül diski bu çekirdekle eşleşmez. Bu adım atlanırsa Docker şu hatayla açılmaz:
#    "Extension addrtype revision 0 not supported, missing kernel module?"
sudo make modules_install
sudo tee /etc/modules-load.d/byhkn-docker.conf >/dev/null <<'EOF'
overlay
br_netfilter
bridge
veth
nf_tables
nf_nat
nf_conntrack
ip_tables
iptable_nat
iptable_filter
xt_addrtype
xt_conntrack
xt_MASQUERADE
xt_nat
nft_chain_nat
nft_compat
ip6_tables
ip6table_nat
ip6table_filter
EOF

# 6) Windows tarafına kopyala
WINUSER=$(cmd.exe /c "echo %USERNAME%" 2>/dev/null | tr -d '\r')
mkdir -p /mnt/c/Users/$WINUSER/wsl-kernel
cp arch/x86/boot/bzImage /mnt/c/Users/$WINUSER/wsl-kernel/bzImage-byhkn
```

> `CONFIG_ANDROID_BINDER_DEVICES` mutlaka `"binder,hwbinder,vndbinder"` olmalı. Boş bırakılırsa Redroid açılmaz (BY-HKN kontrolü bunu ayrıca yakalar).

## Windows'a yeni çekirdeği tanıtma
`C:\Users\KULLANICI_ADINIZ\.wslconfig` dosyasına ekleyin (çift ters bölü önemli):
```ini
[wsl2]
memory=12GB
processors=6
kernel=C:\\Users\\KULLANICI_ADINIZ\\wsl-kernel\\bzImage-byhkn
vmIdleTimeout=-1

[general]
instanceIdleTimeout=-1
```
> `processors` değeri işlemcinizin çekirdek sayısını geçmemeli. Son iki ayar, Ubuntu penceresi kapalıyken de panelin çalışmaya devam etmesini sağlar.
PowerShell'de:
```powershell
wsl --shutdown
```
Ubuntu'yu tekrar açın ve doğrulayın:
```bash
uname -r                        # ...-byhkn-android görmelisiniz
ls -l /dev/binder* 2>/dev/null || grep binder /proc/filesystems
cd ~/by-hkn-virtual-device-lab && ./scripts/check-host.sh
```

## Geri alma
`.wslconfig` içindeki `kernel=` satırını silip `wsl --shutdown` yapmanız yeterlidir.

## WSL2'ye özgü notlar
- **Bellek:** WSL2 `memory=` değerinden fazlasını kullanamaz. BY-HKN kapasite hesabı WSL içinden görülen RAM'e göre yapılır.
- **Disk:** WSL sanal diski (`ext4.vhdx`) zamanla büyür, kendiliğinden küçülmez.
- **Ağ:** Yerel ağdan erişim için `networkingMode=mirrored` (Windows 11 22H2+).
- **Docker Desktop:** Kendi WSL dağıtımını kullanır; özel çekirdek tüm WSL dağıtımlarına uygulanır ama Ubuntu içine doğrudan Docker Engine kurmak daha öngörülebilirdir.
