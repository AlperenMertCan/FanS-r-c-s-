#!/usr/bin/env bash
# Root istemez. Mod geçişlerinde sınırı denetler, Ofis'i yük altında ölçer; 90C'de durur, Ofis'te bırakır.
export LC_ALL=C; P=/sys/devices/system/cpu/intel_pstate/max_perf_pct; w=
b(){ busctl --system call org.fanmodu.FanModu1 /org/fanmodu/FanModu1 org.fanmodu.FanModu1 "$@"; }
yuk_dur(){ [ -n "$w" ] && { pkill -P "$w"; kill "$w"; wait "$w"; } 2>/dev/null; w=; }
trap 'yuk_dur; b SetMode s ofis' EXIT
oku(){ b GetStatus | sed -E 's/.*"mode" s "([^"]*)" "cpu_temp" d ([0-9]+).*"fan1" i ([0-9]+) "fan2" i ([0-9]+).*/\1 cpu=\2C fan=%\3 fan2=%\4/'; }
for m in oyun turbo ofis; do b SetMode s $m; sleep 1; echo "$m -> $(oku) sinir=%$(<$P) guc=$(powerprofilesctl get)"; done
for n in 4 20; do echo "== Ofis, $n is parcacigi"
  openssl speed -multi $n -seconds 60 -bytes 16384 -evp sha512 >/dev/null 2>&1 & w=$!
  for i in 1 2 3 4 5; do sleep 4; s=$(oku); echo "$s MHz(en hizli 4)=$(cat /sys/devices/system/cpu/cpufreq/policy*/scaling_cur_freq | sort -rn | head -4 | awk '{s+=$1}END{printf "%d",s/4000}')"
    t=${s#*cpu=}; t=${t%%C*}; [ "$t" -lt 90 ] || { echo "90C, DUR"; exit 1; }; done
  yuk_dur; done
sleep 3; echo "son: $(oku) sinir=%$(<$P)"
