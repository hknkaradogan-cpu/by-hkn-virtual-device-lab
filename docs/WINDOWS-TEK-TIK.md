# BY-HKN Windows tek tikla baslatma

Bu klasordeki iki dosya Windows'ta paneli komut yazmadan acip kapatmak icindir:

- BY-HKN-BASLAT.bat: Docker Desktop hazir degilse acmayi dener, Docker hazir olana kadar bekler, proje servislerini baslatir, saglik kontrolunu yapar ve paneli tarayicida acar.
- BY-HKN-DURDUR.bat: BY-HKN Android konteynerlerini durdurur ve Docker Compose servislerini kapatir. data klasorundeki profiller, raporlar ve veritabani silinmez.

## Ilk kullanim

1. Proje klasorunu Windows bilgisayarda acin.
2. BY-HKN-BASLAT.bat dosyasina cift tiklayin.
3. Panel acildiginda giris yapin. Ilk yonetici parolasi data/initial-admin-password.txt dosyasindadir.
4. Kapatmak icin BY-HKN-DURDUR.bat dosyasina cift tiklayin.

Ilk baslatmada Docker imajlari derlenecegi/indirilecegi icin daha uzun surebilir. Sonraki acilislar genellikle daha hizlidir.

## Guvenlik ve kapsam

- Bu baslatma dosyalari WSL cekirdegini, .wslconfig dosyasini veya Docker Desktop ayarlarini degistirmez.
- Durdurma islemi verileri silmez. Kalici veri silme komutu bu kisayollara eklenmemistir.
- Panel varsayilan olarak yalnizca ayni bilgisayarda http://localhost:8080 adresinden acilir. Telefonla uzaktan erisim icin guvenli ag/HTTPS kurulumu ayrica yapilmalidir; bu dosyalar paneli internete acmaz.
- Gercek Android konteynerleri ancak Linux cekirdegi Binder, Docker ve Redroid uyumluluk kontrollerini gecerse baslatilabilir. Panelin acilmasi tek basina gercek Android'in calistigi anlamina gelmez.
- Profil olusturmak ile ayni anda Android calistirmak farklidir. Eszamanli cihaz sayisi RAM, CPU, bos disk ve cekirdek destegine gore sinirlanir.