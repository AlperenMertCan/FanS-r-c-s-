# Fan Modu

Game Garaj Slayer X5T-5050 için GNOME Hızlı Ayarlar düğmesi: **Ofis / Oyun / Turbo / Maks Fan**.
Yalnızca laptopun kendi firmware modları arasında geçer. Elle fan hızı, fan eğrisi, güç limiti veya BIOS ayarı yazmaz.

**Ofis ayrıca işlemciyi yavaşlatır:** en yüksek hız %50'ye iner (yaklaşık 2,3 GHz) ve GNOME Güç Tutumu'na geçer. Başka moda geçince ikisi de geri alınır.
Değer `servis/fanmodu-servis.py` içindeki `OFIS_HIZ_YUZDESI`; değiştirince `pkexec bash ~/fanModu/kurulum/servis-guncelle.sh` çalıştır.

## Kurulum ve kaldırma
```
./install.sh      # kurar; sonra oturumu kapatıp aç
./uninstall.sh    # hepsini kaldırır; sonra laptopu kapatıp aç
```
İkisi de normal kullanıcıyla çalışır, parola penceresini sistem açar.

`uninstall.sh` çalışmazsa elle:
```
sudo bash kurulum/root-kaldir.sh
rm -r ~/.local/share/gnome-shell/extensions/fan-modu@local
```

## Kullanım
- Üst çubuğun sağında o anki modun simgesi durur; oraya tıklayınca açılan Hızlı Ayarlar panelinde "Fan Modu" düğmesi vardır.
- Düğmeye tıklamak veya mod tuşuna basmak sıradaki moda geçer (Ofis -> Oyun -> Turbo); ok menüyü açar.
- **Maks Fan** firmware'in tam fan bitini açar. Çok seslidir; bu yüzden yalnızca menüdedir. Mod tuşu Ofis'e döndürür. O da yeniden başlatınca geri yüklenir.
- Menüde CPU sıcaklığı ve fan yüzdesi görünür. Yalnızca menü açıkken ölçülür.
- "GNOME güç kipini eşle" varsayılan kapalıdır. Açılırsa Ofis -> Güç Tutumu, Oyun -> Dengeli, Turbo ve Maks Fan -> Performans.
- Fan 56-57°C civarında %25 ile başlar; serinledikten sonra firmware onu yaklaşık 3 dakika daha döndürüp kendisi durdurur (28.12.2026 ölçümü).
- Seçilen mod yeniden başlatma ve uykudan sonra geri yüklenir.

| Mod | Sürücü profili | `0x0751` | Ölçülen (25.12.2026) |
|---|---|---|---|
| Ofis | 1 | `0xa0` | TCC ofseti 10; 2 iş parçacığında sınırsız fan %50, %50 hız sınırıyla %0 (28.12.2026) |
| Oyun | 2 | `0x00` | TCC ofseti 5; aynı yükte fan %65 |
| Turbo | 3 | `0x10` | TCC ofseti 5; fan %70 ve artıyordu |
| Maks Fan | - | `0x40` | TCC ofseti 5; iki fan %100, boşta CPU 25 sn içinde 51°C -> 44°C |

## Kurulan dosyalar
- `/usr/src/fanmodu-4.25.0.1` ve DKMS modülleri: `tuxedo_compatibility_check`, `tuxedo_keyboard`, `uniwill_wmi`, `tuxedo_io`
- `/etc/modules-load.d/fanmodu.conf`, `/etc/modprobe.d/fanmodu.conf`
- `/usr/local/lib/fanmodu/fanmodu-servis.py`, `/etc/systemd/system/fanmodu.service`
- `/etc/dbus-1/system.d/org.fanmodu.FanModu1.conf`, `/usr/share/polkit-1/actions/org.fanmodu.policy`
- `/var/lib/fanmodu/durum.json` (seçilen mod)
- `~/.local/share/gnome-shell/extensions/fan-modu@local`

## Sürücü hakkında
Kaynak: tuxedo-drivers 4.25.0 (`tuxedo-drivers-nocompatcheck`), GPL. Bu model sürücünün resmî listesinde **yok**.
`surucu/fanmodu.patch` üç şeyi değiştirir: sürücü yüklenirken modu sıfırlamaz, desteklenmeyen cihaza mini LED komutu göndermez, klavye ışığı Fn+F6/F7 ile sınıra gelince başa sarmaz.
Yüklenirken EC'de `0x0741`, `0x044f`, `0x0766` ve `0x078c` adreslerine yazar.
`tuxedo-drivers` paketleriyle birlikte kurma. Secure Boot açık kalabilir; modüller MOK olmadan yüklendi.

## Sorun giderme
```
systemctl status fanmodu
journalctl -u fanmodu -b
dkms status fanmodu
```
Düğme "Sürücü bulunamadı" diyorsa çekirdek güncellemesinden sonra modül derlenememiş olabilir.

## Testler (root istemez, gerçek sisteme dokunmaz)
```
python3 testler/test_servis.py
python3 testler/test_eklenti.py
```
