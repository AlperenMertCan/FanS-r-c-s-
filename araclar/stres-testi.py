#!/usr/bin/env python3
"""Stres testi: Ofis/Oyun/Turbo'yu CPU ~80-85C'de tutarak fanı ölçer. Root istemez.
90C'de veya mod dışarıdan değişirse durur; her çıkışta önceki moda döner."""
import glob, os, signal, subprocess, sys, time
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
AD, YOL = "org.fanmodu.FanModu1", "/org/fanmodu/FanModu1"
SURE, SOGUMA, ALT, UST, SINIR = 40, 10, 80, 85, 90
bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
def cagir(y, v=None): return bus.call_sync(AD, YOL, AD, y, v, None, 0, 5000, None).unpack()
def durum(): return cagir("GetStatus")[0]
def sec(m): cagir("SetMode", GLib.Variant("(s)", (m,)))
def mhz():
    f = sorted((int(open(p).read()) for p in glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq")), reverse=True)
    return sum(f[:4]) // 4000
def kisma(): return int(open("/sys/devices/system/cpu/cpu0/thermal_throttle/package_throttle_count").read())
isci = []
def ekle(): isci.append(subprocess.Popen(["openssl", "speed", "-seconds", "300", "-bytes", "16384", "-evp", "sha512"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
def cikar():
    if isci: p = isci.pop(); p.kill(); p.wait()
def dur(*_): raise SystemExit("durduruldu")
for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, dur)
ilk = durum()["mode"]
if not ilk: sys.exit("Mod okunamadı, DUR.")
print(f"başlangıç: mod={ilk} güç={subprocess.run(['powerprofilesctl','get'],capture_output=True,text=True).stdout.strip()} kısma_sayacı={kisma()}", flush=True)
ozet = []
try:
    for m in ("ofis", "oyun", "turbo"):
        sec("maks"); time.sleep(SOGUMA); sec(m); time.sleep(1)
        ks, orn, bas, son_yaz = kisma(), [], time.monotonic(), 0
        for _ in range(3): ekle()
        son_ayar = bas
        while (g := time.monotonic() - bas) < SURE:
            time.sleep(0.5); d = durum(); t = d["cpu_temp"]
            if t >= SINIR: raise SystemExit(f"{m}: {t:.0f}C, 90C sınırı. Test bitirildi.")
            if d["mode"] != m: raise SystemExit(f"Mod dışarıdan '{d['mode']}' yapıldı. Test bitirildi.")
            if t > UST and len(isci) > 1: cikar(); son_ayar = time.monotonic()
            elif t < ALT and len(isci) < 16 and time.monotonic() - son_ayar > 2: ekle(); son_ayar = time.monotonic()
            orn.append((g, t, max(d["fan1"], d["fan2"]), len(isci), mhz()))
            if g - son_yaz >= 4: son_yaz = g; print(f"  {m:5} {g:4.0f}sn cpu={t:.0f}C fan=%{orn[-1][2]} yük={len(isci)} MHz={orn[-1][4]}", flush=True)
        while isci: cikar()
        s = [o for o in orn if o[0] > SURE - 12]; o = lambda i: sum(x[i] for x in s) / len(s)
        ozet.append(f"{m:5} fan_tepe=%{max(x[2] for x in orn)} son12sn: fan=%{o(2):.0f} cpu={o(1):.0f}C yük={o(3):.1f} MHz={o(4):.0f} | cpu_tepe={max(x[1] for x in orn):.0f}C kısma=+{kisma()-ks}")
finally:
    while isci: cikar()
    sec(ilk); time.sleep(1); print("geri dönüldü:", durum()["mode"], flush=True)
    print("ÖZET\n" + "\n".join(ozet), flush=True)
