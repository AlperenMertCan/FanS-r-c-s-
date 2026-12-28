#!/usr/bin/env python3
"""Root ile çalışır (~5 dk). Her çıkışta sürücü, servis, hız sınırı ve güç kipi eski haline döner.
1) Sürücüyü 3 dk kaldırır, geri yükler yüklemez fanı okur: %25 tabanı sürücüden mi?
2) Ofis'te 2 iş parçacığıyla hız sınırı %40/%50/%60/%100 karşılaştırır. 90C'de durur."""
import glob, importlib.util, os, signal, subprocess, sys, time
KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sp = importlib.util.spec_from_file_location("fm", KOK + "/servis/fanmodu-servis.py")
fm = importlib.util.module_from_spec(sp); sp.loader.exec_module(fm)
PCT = "/sys/devices/system/cpu/intel_pstate/max_perf_pct"
MODS = ("tuxedo_io", "uniwill_wmi", "tuxedo_keyboard", "tuxedo_compatibility_check")
def yaz(*a): print(time.strftime("%H:%M:%S"), *a, flush=True)
def kos(*a): return subprocess.run(a, capture_output=True, text=True)
def pct(v): open(PCT, "w").write(str(v))
def mhz():
    f = sorted((int(open(p).read()) for p in glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/scaling_cur_freq")), reverse=True)
    return sum(f[:2]) // 2000
def dur(*_): raise SystemExit("durduruldu")
for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, dur)
if os.geteuid(): sys.exit("root gerekli")
S = fm.Surucu(); ilk_pct = open(PCT).read().strip(); ilk_guc = kos("powerprofilesctl", "get").stdout.strip()
o = S.oku()
if fm.ham_mod_adi(o["ham"]) != "ofis": sys.exit("Mod ofis değil, DUR.")
yaz(f"başlangıç fan=%{o['fan1']}/%{o['fan2']} cpu={fm.cpu_sicakligi():.0f}C güç={ilk_guc} sınır=%{ilk_pct}")
isci = []
def surucu_geri():
    for m in ("uniwill_wmi", "tuxedo_io"):
        r = kos("modprobe", m)
        if r.returncode: yaz("HATA modprobe", m, r.stderr)
def bitir():
    for p in isci: p.kill(); p.wait()
    pct(ilk_pct); kos("powerprofilesctl", "set", ilk_guc)
    surucu_geri(); kos("systemctl", "start", "fanmodu.service")
    time.sleep(1); o = S.oku()
    yaz(f"GERİ DÖNÜŞ servis={kos('systemctl','is-active','fanmodu').stdout.strip()} mod={fm.ham_mod_adi(o['ham'])} güç={kos('powerprofilesctl','get').stdout.strip()} sınır=%{open(PCT).read().strip()}")
try:
    yaz("BÖLÜM 1: sürücü kapalı")
    kos("systemctl", "stop", "fanmodu.service")
    for m in MODS:
        r = kos("rmmod", m)
        if r.returncode: raise SystemExit(f"rmmod {m}: {r.stderr}")
    bas = time.monotonic()
    while time.monotonic() - bas < 180:
        time.sleep(15); t = fm.cpu_sicakligi(); yaz(f"  sürücüsüz cpu={t:.0f}C")
        if t >= 90: raise SystemExit("90C")
    surucu_geri()
    for i in range(12):
        o = S.oku(); yaz(f"  yüklendi+{i}sn fan=%{o['fan1']}/%{o['fan2']} cpu={fm.cpu_sicakligi():.0f}C mod=0x{o['ham']:02x}"); time.sleep(1)
    kos("systemctl", "start", "fanmodu.service"); time.sleep(1)
    yaz("BÖLÜM 2: hız sınırı")
    for _ in range(2):
        isci.append(subprocess.Popen(["setpriv", "--reuid=65534", "--regid=65534", "--clear-groups", "openssl", "speed", "-seconds", "300", "-bytes", "16384", "-evp", "sha512"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    for p, g in ((40, "power-saver"), (50, "power-saver"), (60, "power-saver"), (100, "performance")):
        kos("powerprofilesctl", "set", g); pct(p); bas = time.monotonic(); orn = []
        while time.monotonic() - bas < 28:
            time.sleep(1); t = fm.cpu_sicakligi(); o = S.oku(); orn.append((t, max(o["fan1"], o["fan2"]), mhz()))
            if t >= 90: raise SystemExit(f"%{p}: 90C, test bitti")
        s = orn[-8:]; n = len(s)
        yaz(f"  sınır=%{p:3} ({g}) son8sn: cpu={sum(x[0] for x in s)/n:.0f}C fan=%{sum(x[1] for x in s)/n:.0f} MHz={sum(x[2] for x in s)//n} | tepe cpu={max(x[0] for x in orn):.0f}C fan=%{max(x[1] for x in orn)}")
finally:
    bitir()
