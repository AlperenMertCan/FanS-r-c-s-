#!/usr/bin/env bash
# Mod tuşu testi: root istemez, hiçbir ayarı değiştirmez, yalnızca okur.
# Her renkte 2 iş parçacığıyla 12 sn yük bindirir; 85°C'de yükü keser.
set -u; shopt -s nullglob
SINIR=85000; SURE=12; ISCI=2
LOG="$(cd "$(dirname "$0")/.." && pwd)/mod-tusu-sonuc.txt"
CT=$(dirname "$(grep -lx coretemp /sys/class/hwmon/hwmon*/name | head -1)")/temp1_input
[ -r "$CT" ] || { echo "coretemp bulunamadı, çıkılıyor."; exit 1; }
PIDS=()
durdur(){ [ ${#PIDS[@]} -gt 0 ] && kill "${PIDS[@]}" 2>/dev/null; wait 2>/dev/null; PIDS=(); }
trap durdur EXIT; trap 'exit 130' INT TERM
mhz(){ cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq | sort -rn | head -$ISCI | awk '{s+=$1}END{printf "%d",s/NR/1000}'; }
limit(){ local z c o=""; for z in /sys/class/powercap/intel-rapl:0 /sys/class/powercap/intel-rapl-mmio:0; do
  for c in 0 1; do o+="$(( $(cat $z/constraint_${c}_power_limit_uw 2>/dev/null || echo 0)/1000000 ))W "; done; done; echo "$o"; }
tcc(){ local c; for c in /sys/class/thermal/cooling_device*; do [ "$(<"$c/type")" = "TCC Offset" ] && cat "$c/cur_state"; done; }
yaz(){ echo "$*" | tee -a "$LOG"; }
yaz "=== $(date '+%F %T') çekirdek=$(uname -r) güç=$(powerprofilesctl get) priz=$(cat /sys/class/power_supply/AC*/online)"
n=1
while :; do
  read -rp $'\nTuşun ŞU ANKİ rengi (bitirmek için boş Enter): ' renk || break
  [ -z "$renk" ] && break
  yaz "[$n] renk=$renk"
  yaz "    boşta: sıcaklık=$(( $(<"$CT")/1000 ))C limitler(MSR/MMIO)=$(limit)TCC=$(tcc)"
  for ((i=0;i<ISCI;i++)); do openssl speed -seconds 60 -bytes 16384 -evp sha512 >/dev/null 2>&1 & PIDS+=($!); done
  tepe=0; kesildi=hayır; f=()
  for ((s=1;s<=SURE*2;s++)); do sleep 0.5; t=$(<"$CT"); ((t>tepe)) && tepe=$t
    ((s%4==0)) && f+=("$(mhz)")
    if ((t>=SINIR)); then kesildi="evet(${s}/2 sn)"; break; fi; done
  yaz "    yükte: MHz=${f[*]:-yok} tepe=$((tepe/1000))C limitler=$(limit)TCC=$(tcc) sıcaklıktan_kesildi=$kesildi"
  durdur
  read -rp "Fan sesi 0-5 (0=yok, 5=çok yüksek): " ses || ses="?"
  yaz "    fan_sesi=$ses"
  echo "Şimdi mod tuşuna BİR kez bas. 10 sn soğuma bekleniyor..."; sleep 10; n=$((n+1))
done
echo "Bitti. Sonuç: $LOG"
