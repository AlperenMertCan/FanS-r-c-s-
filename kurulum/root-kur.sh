#!/usr/bin/env bash
# install.sh tarafından root olarak çağrılır. Hata olursa yaptıklarını geri alır.
set -euo pipefail
export PATH=/usr/bin
[ "$(id -u)" = 0 ] || { echo "root gerekli"; exit 1; }
KOK="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
SURUM=4.25.0.1; SRC=/usr/src/fanmodu-$SURUM; K=$(uname -r)
if pacman -Qq 2>/dev/null | grep -qE '^tuxedo-(drivers|keyboard)'; then echo "TUXEDO sürücü paketi kurulu; çakışır. DUR."; exit 1; fi
for m in tuxedo_keyboard uniwill_wmi tuxedo_io uniwill_laptop clevo_wmi; do
  if [ -d /sys/module/$m ] && [ ! -d "$SRC" ]; then echo "$m başka bir yerden yüklenmiş. DUR."; exit 1; fi; done
[ -e "/usr/lib/modules/$K/build/Makefile" ] || { echo "$K için headers yok. DUR."; exit 1; }
hata(){ echo "HATA: kurulum geri alınıyor."; trap - ERR; bash "$KOK/kurulum/root-kaldir.sh" || true; exit 1; }
trap hata ERR

echo "== 1/4 Sürücü (DKMS)"
if [ -d "$SRC" ]; then systemctl stop fanmodu.service 2>/dev/null || true
  # Yeni derlenen modüllerin gerçekten yüklenmesi için eskileri çıkar
  for m in tuxedo_io uniwill_wmi tuxedo_keyboard tuxedo_compatibility_check; do if [ -d /sys/module/$m ]; then rmmod $m; fi; done
  dkms remove "fanmodu/$SURUM" --all >/dev/null 2>&1 || true; rm -rf "$SRC"; fi
install -d -m755 "$SRC/tuxedo_io" "$SRC/tuxedo_compatibility_check"
install -m644 "$KOK"/surucu/{*.c,*.h,Kbuild,dkms.conf,LICENSE,fanmodu.patch} "$SRC/"
install -m644 "$KOK"/surucu/tuxedo_io/* "$SRC/tuxedo_io/"
install -m644 "$KOK"/surucu/tuxedo_compatibility_check/* "$SRC/tuxedo_compatibility_check/"
dkms install "fanmodu/$SURUM" -k "$K"
for d in /usr/lib/modules/*/; do k=$(basename "$d")
  if [ "$k" != "$K" ] && [ -d "$d/kernel" ] && [ -e "$d/build/Makefile" ]; then
    dkms install "fanmodu/$SURUM" -k "$k" || echo "UYARI: $k için derlenemedi (çalışan çekirdeği etkilemez)"; fi; done

echo "== 2/4 Ayar dosyaları"
install -Dm644 /dev/stdin /etc/modules-load.d/fanmodu.conf <<<$'uniwill_wmi\ntuxedo_io'
install -Dm644 /dev/stdin /etc/modprobe.d/fanmodu.conf <<<$'# fanModu: aynı donanımı iki sürücü birden yönetmesin\nblacklist uniwill_laptop'
install -Dm644 "$KOK/servis/fanmodu-servis.py" /usr/local/lib/fanmodu/fanmodu-servis.py
install -Dm644 "$KOK/servis/fanmodu.service" /etc/systemd/system/fanmodu.service
install -Dm644 "$KOK/servis/org.fanmodu.FanModu1.conf" /etc/dbus-1/system.d/org.fanmodu.FanModu1.conf
install -Dm644 "$KOK/servis/org.fanmodu.policy" /usr/share/polkit-1/actions/org.fanmodu.policy

echo "== 3/4 Modüller"
modprobe uniwill_wmi; modprobe tuxedo_io
[ -c /dev/tuxedo_io ] || { sleep 1; [ -c /dev/tuxedo_io ]; }

echo "== 4/4 Servis"
systemctl daemon-reload
busctl call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig >/dev/null
systemctl enable fanmodu.service; systemctl restart fanmodu.service
systemctl is-active --quiet fanmodu.service
echo "Sistem kısmı kuruldu."
