#!/usr/bin/env bash
# Root ile: sürücüye dokunmadan yalnızca servisi günceller; hata olursa eski servisi geri koyar.
set -euo pipefail
export PATH=/usr/bin
[ "$(id -u)" = 0 ] || { echo "root gerekli"; exit 1; }
KOK="$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)"
P=/usr/local/lib/fanmodu/fanmodu-servis.py; U=/etc/systemd/system/fanmodu.service; S=/sys/devices/system/cpu/intel_pstate/max_perf_pct
E=$(mktemp -d); cp -p "$P" "$E/p"; cp -p "$U" "$E/u"
geri(){ trap - ERR; echo "HATA: eski servis geri konuyor"; install -m644 "$E/p" "$P"; install -m644 "$E/u" "$U"; systemctl daemon-reload; systemctl restart fanmodu.service || true; echo 100 > "$S"; rm -rf "$E"; exit 1; }
H=$(sed -n "s/^OFIS_HIZ_YUZDESI = //p" "$KOK/servis/fanmodu-servis.py")
trap geri ERR
install -m644 "$KOK/servis/fanmodu-servis.py" "$P"; install -m644 "$KOK/servis/fanmodu.service" "$U"
systemctl daemon-reload; systemctl restart fanmodu.service; sleep 1
systemctl is-active --quiet fanmodu.service
if grep -q '"ofis"' /var/lib/fanmodu/durum.json; then [ "$(cat $S)" = "$H" ]; echo "Ofis sınırı uygulandı: %$(cat $S)"
  systemctl stop fanmodu.service; [ "$(cat $S)" = 100 ]; echo "Servis durunca sınır kalktı: %$(cat $S)"; systemctl start fanmodu.service; sleep 1; [ "$(cat $S)" = "$H" ]; fi
rm -rf "$E"; echo "Servis güncellendi."
