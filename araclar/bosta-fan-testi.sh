#!/usr/bin/env bash
# Boşta fan testi: seçilen modda (varsayılan ofis) + Güç Tutumu'nda fanı izler, sonra eski ayarlara döner. Root istemez.
set -u
MOD=${1:-ofis}; SURE=${2:-210}
L="$(cd "$(dirname "$0")/.." && pwd)/bosta-sonuc.txt"
B="busctl call org.fanmodu.FanModu1 /org/fanmodu/FanModu1 org.fanmodu.FanModu1"
durum(){ $B GetStatus; }
eski_mod=$(durum | grep -oP '"mode" s "\K[^"]*'); eski_guc=$(powerprofilesctl get)
[ -n "$eski_mod" ] || { echo "Mod okunamadı, DUR."; exit 1; }
don(){ $B SetMode s "$eski_mod"; powerprofilesctl set "$eski_guc"; echo "geri dönüldü: $eski_mod / $eski_guc" | tee -a "$L"; }
trap don EXIT; trap 'exit 130' INT TERM
powerprofilesctl set power-saver; $B SetMode s "$MOD" || exit 1
echo "=== $(date '+%F %T') mod=$MOD güç=power-saver (önce: $eski_mod/$eski_guc)" | tee -a "$L"
son=$((SECONDS+SURE))
while [ $SECONDS -lt $son ]; do
  durum | sed -E 's/.*"mode" s "([^"]*)" "cpu_temp" d ([0-9.]+) "fan1" i ([0-9]+) "fan2" i ([0-9]+).*/\1 cpu=\2C fan1=%\3 fan2=%\4/' | sed "s/^/$(date +%T) /; s|\$| yük=$(cut -d' ' -f1 /proc/loadavg) gpu=$(cat /sys/bus/pci/devices/0000:02:00.0/power/runtime_status)|" | tee -a "$L"
  sleep 6
done
