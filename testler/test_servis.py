#!/usr/bin/env python3
"""Çalıştır: python3 testler/test_servis.py  (root istemez, gerçek sisteme dokunmaz)"""
import atexit, json, os, signal, subprocess, sys, tempfile, time
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
B = os.path.dirname(os.path.abspath(__file__)); T = tempfile.mkdtemp(prefix="fanmodu-")
K, D = f"{T}/kontrol", f"{T}/durum.json"
conf = f"{T}/bus.conf"
open(conf, "w").write(f'<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd"><busconfig><type>session</type><listen>unix:path={T}/bus</listen><policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/><allow user="*"/></policy></busconfig>')
def ayar(**k): d = {"var": True, "izin": True, "inat": False, **k}; open(K + ".t", "w").write(json.dumps(d)); os.replace(K + ".t", K)
def satirlar(ek): return open(K + ek).read().split() if os.path.exists(K + ek) else []
ayar(); AD, YOL = "org.fanmodu.FanModu1", "/org/fanmodu/FanModu1"
env = {**os.environ, "DBUS_SYSTEM_BUS_ADDRESS": f"unix:path={T}/bus", "FM_KONTROL": K, "FM_DURUM": D, "FM_HIZ": T + "/hiz"}
open(T + "/hiz", "w").write("100")
def hiz(): return open(T + "/hiz").read()
bd = subprocess.Popen(["dbus-daemon", f"--config-file={conf}", "--nofork"]); atexit.register(bd.terminate)
while not os.path.exists(f"{T}/bus"): time.sleep(0.02)
bus = Gio.DBusConnection.new_for_address_sync(f"unix:path={T}/bus", Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
def cagir(y, v=None, a=AD): return bus.call_sync(AD, YOL, a, y, v, None, 0, 5000, None).unpack()
def oz(ad): return cagir("Get", GLib.Variant("(ss)", (AD, ad)), "org.freedesktop.DBus.Properties")[0]
def hata(y, v):
    try: cagir(y, v)
    except GLib.Error as h: return Gio.DBusError.get_remote_error(h)
    return None
def baslat():
    p = subprocess.Popen([sys.executable, f"{B}/sahte_ortam.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        if bus.call_sync("org.freedesktop.DBus", "/", "org.freedesktop.DBus", "NameHasOwner", GLib.Variant("(s)", (AD,)), None, 0, 1000, None).unpack()[0]: return p
        time.sleep(0.03)
    raise SystemExit("servis başlamadı")
def durdur(p):
    p.terminate(); p.wait()
    time.sleep(0.1)
n = kotu = 0
def test(ad, kosul):
    global n, kotu; n += 1; kotu += not kosul; print(("GEÇTİ " if kosul else "KALDI ") + ad)
S = lambda s: GLib.Variant("(s)", (s,))
# Gerçek Surucu sınıfının gönderdiği ioctl'leri sahte çekirdekle denetle
import importlib.util
sp = importlib.util.spec_from_file_location("fm", os.path.join(os.path.dirname(B), "servis", "fanmodu-servis.py")); fm = importlib.util.module_from_spec(sp); sp.loader.exec_module(fm)
class Cekirdek:
    ham, yazma, arayuz = 0, [], 1
    def ioctl(s, _fd, no, t, _m):
        v = int.from_bytes(t[:4], "little")
        if no == 0x4008F018: s.yazma.append(("prof", v)); s.ham = s.ham & ~0xB0 | {1: 0xA0, 2: 0, 3: 0x10}[v]
        elif no == 0x4008F012: s.yazma.append(("mod", v)); s.ham = v
        else: t[:4] = {0x8008EC06: s.arayuz, 0x8008EF14: s.ham}[no].to_bytes(4, "little")
c = Cekirdek(); fm.fcntl = c; fm.Surucu.AYGIT = "/dev/null"; s = fm.Surucu()
test("sürücü: maks yalnızca 0x40 yazar", s.profil_yaz(None) == 0x40 and c.yazma == [("mod", 0x40)])
c.yazma.clear(); test("sürücü: makstan çıkarken tam fan biti kapanır", s.profil_yaz(1) == 0xA0 and c.yazma == [("mod", 0), ("prof", 1)])
c.yazma.clear(); test("sürücü: normal geçişte tek profil yazması", s.profil_yaz(3) == 0x10 and c.yazma == [("prof", 3)])
for k in (0, 4, 64, 255, "1"):
    try: s.profil_yaz(k); test(f"sürücü: {k!r} reddedilir", False)
    except ValueError: test(f"sürücü: {k!r} reddedilir", c.yazma == [("prof", 3)])
c.arayuz = 0; c.yazma.clear()
try: s.profil_yaz(1); test("sürücü: arayüz yokken yazmaz", False)
except fm.SurucuHatasi: test("sürücü: arayüz yokken yazmaz", c.yazma == [])
p = baslat()
try:
    test("ilk açılışta kayıt yokken hiçbir şey yazılmaz", satirlar(".yazma") == [])
    test("mod okunur", oz("Mode") == "oyun" and oz("DriverAvailable") is True)
    for k in ("", "Ofis", "0xa0", "1", "ofis;reboot", "../x", "ofis\n"):
        test(f"geçersiz mod reddedilir: {k!r}", hata("SetMode", S(k)) == f"{AD}.InvalidMode")
    test("yanlış tür reddedilir", hata("SetMode", GLib.Variant("(i)", (1,))) == "org.freedesktop.DBus.Error.InvalidArgs")
    test("özellik dışarıdan yazılamaz", hata("Set", S("x")) is not None and oz("Mode") == "oyun")
    ayar(izin=False)
    test("yetkisiz mod değişikliği reddedilir", hata("SetMode", S("turbo")) == "org.freedesktop.DBus.Error.AccessDenied")
    test("yetkisiz eşleme değişikliği reddedilir", hata("SetLinkPowerProfile", GLib.Variant("(b)", (True,))) == "org.freedesktop.DBus.Error.AccessDenied" and oz("LinkPowerProfile") is False)
    test("reddedilenlerin hiçbiri sürücüye ulaşmadı", satirlar(".yazma") == [])
    ayar()
    for m, pr in (("ofis", "1"), ("oyun", "2"), ("maks", "None"), ("turbo", "3")):
        cagir("SetMode", S(m)); test(f"{m} -> profil {pr}", oz("Mode") == m and satirlar(".yazma")[-1] == pr and json.load(open(D))["mod"] == m)
    test("sınır: Ofis dışında %100", hiz() == "100")
    t0 = len(satirlar(".tut")); cagir("SetMode", S("ofis")); time.sleep(0.2)
    test("sınır: Ofis'te %50 ve Güç Tutumu", hiz() == "50" and satirlar(".tut")[t0:] == ["HoldProfile:power-saver"])
    cagir("SetMode", S("ofis")); time.sleep(0.2); test("sınır: Ofis yinelenince ikinci tutma istenmez", len(satirlar(".tut")) == t0 + 1)
    for m in ("oyun", "turbo", "maks"):
        cagir("SetMode", S("ofis")); time.sleep(0.2); cagir("SetMode", S(m)); time.sleep(0.2)
        test(f"sınır: Ofis -> {m} geçince ikisi de kalkar", hiz() == "100" and satirlar(".tut")[-1].startswith("ReleaseProfile"))
    cagir("SetMode", S("ofis")); cagir("SetMode", S("oyun")); time.sleep(0.3)
    x = satirlar(".tut"); test("sınır: hızlı geçişte tutma açık kalmaz", hiz() == "100" and sum(i.startswith("Hold") for i in x) == sum(i.startswith("Rel") for i in x))
    cagir("SetMode", S("ofis")); time.sleep(0.2); p.send_signal(signal.SIGUSR2); time.sleep(0.2); t0 = len(satirlar(".tut"))
    cagir("GetStatus"); time.sleep(0.2); test("sınır: elle seçilen güç kipine saygı duyulur", len(satirlar(".tut")) == t0 and hiz() == "50")
    cagir("SetMode", S("turbo"))
    test("eşleme varsayılan kapalı, güç kipine dokunulmadı", satirlar(".guc") == [])
    cagir("SetLinkPowerProfile", GLib.Variant("(b)", (True,))); cagir("SetMode", S("ofis")); time.sleep(0.2)
    test("eşleme açıkken güç kipi izler", satirlar(".guc") == ["performance", "power-saver"])
    d = cagir("GetStatus")[0]; test("durum: sıcaklık ve fan", 10 < d["cpu_temp"] < 110 and d["fan1"] == 25 and d["mode"] == "ofis")
    ayar(inat=True)
    test("firmware kabul etmezse hata, kayıt değişmez", hata("SetMode", S("turbo")) == f"{AD}.DriverError" and json.load(open(D))["mod"] == "ofis")
    ayar(); once = len(satirlar(".yazma"))
    subprocess.run(["gdbus", "emit", "--address", f"unix:path={T}/bus", "-o", "/org/freedesktop/login1", "-s", "org.freedesktop.login1.Manager.PrepareForSleep", "false"])
    time.sleep(3.6); test("logind dışından gelen sahte uyanma sinyali yok sayılır", len(satirlar(".yazma")) == once)
    p.send_signal(signal.SIGUSR1); time.sleep(3.6)
    test("uyanınca mod bir kez geri yüklenir", satirlar(".yazma")[once:] == ["1"]); once += 1
    durdur(p); p = baslat()
    test("yeniden başlatınca mod geri yüklenir", oz("Mode") == "ofis" and satirlar(".yazma")[-1] == "1" and len(satirlar(".yazma")) == once + 1)
    test("sınır: açılışta Ofis'le birlikte uygulanır", hiz() == "50")
    test("eşleme ayarı kalıcı", oz("LinkPowerProfile") is True)
    ayar(var=False)
    test("sürücü yokken durum çökmez", cagir("GetStatus")[0]["driver"] is False and oz("DriverAvailable") is False)
    test("sürücü yokken SetMode düzgün hata verir", hata("SetMode", S("oyun")) == f"{AD}.DriverError")
    durdur(p); p = baslat(); test("sürücüsüz açılışta servis ayakta", oz("DriverAvailable") is False and p.poll() is None)
    durdur(p); open(D, "w").write('{"mod": "rm -rf", "guc_kipine_bagla": 1}'); ayar(); once = len(satirlar(".yazma")); p = baslat()
    test("bozuk kayıt dosyası yok sayılır", len(satirlar(".yazma")) == once and oz("LinkPowerProfile") is False)
finally:
    p.terminate(); bd.terminate()
print(f"\n{n - kotu}/{n} geçti"); sys.exit(bool(kotu))
