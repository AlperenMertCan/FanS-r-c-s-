#!/usr/bin/env bash
# uninstall.sh tarafından root olarak çağrılır. Yalnızca fanModu'nun kurduğu dosyaları siler.
set -uo pipefail
export PATH=/usr/bin
[ "$(id -u)" = 0 ] || { echo "root gerekli"; exit 1; }
SURUM=4.25.0.1; sorun=0
# Kurulumdan önce ölçülen moda (0x00, Oyun) dön
if systemctl is-active --quiet fanmodu.service; then
  busctl call org.fanmodu.FanModu1 /org/fanmodu/FanModu1 org.fanmodu.FanModu1 SetMode s oyun >/dev/null 2>&1 || echo "UYARI: ilk moda dönülemedi"; fi
systemctl disable --now fanmodu.service 2>/dev/null
for m in tuxedo_io uniwill_wmi tuxedo_keyboard tuxedo_compatibility_check; do
  if [ -d /sys/module/$m ]; then rmmod $m || { echo "UYARI: $m kaldırılamadı; yeniden başlatınca gider"; sorun=1; }; fi; done
if dkms status "fanmodu/$SURUM" 2>/dev/null | grep -q fanmodu; then dkms remove "fanmodu/$SURUM" --all || sorun=1; fi
rm -rf "/usr/src/fanmodu-$SURUM" "/var/lib/dkms/fanmodu"
rm -f /etc/modules-load.d/fanmodu.conf /etc/modprobe.d/fanmodu.conf /etc/systemd/system/fanmodu.service \
      /etc/dbus-1/system.d/org.fanmodu.FanModu1.conf /usr/share/polkit-1/actions/org.fanmodu.policy \
      /usr/local/lib/fanmodu/fanmodu-servis.py /var/lib/fanmodu/durum.json
rmdir /usr/local/lib/fanmodu /var/lib/fanmodu 2>/dev/null
systemctl daemon-reload
busctl call org.freedesktop.DBus /org/freedesktop/DBus org.freedesktop.DBus ReloadConfig >/dev/null
echo "Sistem kısmı kaldırıldı."; exit $sorun
