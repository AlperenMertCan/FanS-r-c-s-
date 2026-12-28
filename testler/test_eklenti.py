#!/usr/bin/env python3
"""Eklentiyi ayrı, görünmez bir GNOME Shell'de dener. Açık oturuma ve gerçek sisteme dokunmaz.
Çalıştır: python3 testler/test_eklenti.py [ekran_goruntusu.png]"""
import json, os, shutil, signal, subprocess, sys, tempfile, time
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
B = os.path.dirname(os.path.abspath(__file__)); KOK = os.path.dirname(B); T = tempfile.mkdtemp(prefix="fanmodu-e-")
UUID = "fan-modu@local"; K = f"{T}/kontrol"
for d in ("run", "home", "data", "conf", "cache", "state"): os.makedirs(f"{T}/{d}", mode=0o700)
hedef = f"{T}/data/gnome-shell/extensions/{UUID}"; shutil.copytree(f"{KOK}/eklenti", hedef)
subprocess.run(["glib-compile-schemas", f"{hedef}/schemas"], check=True)
def ayar(**k): open(K + ".t", "w").write(json.dumps({"var": True, "izin": True, "inat": False, **k})); os.replace(K + ".t", K)
ayar()
def bus_baslat(ad):
    c = f"{T}/{ad}.conf"
    open(c, "w").write(f'<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN" "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd"><busconfig><type>session</type><listen>unix:path={T}/{ad}</listen><policy context="default"><allow send_destination="*" eavesdrop="true"/><allow eavesdrop="true"/><allow own="*"/><allow user="*"/></policy></busconfig>')
    p = subprocess.Popen(["dbus-daemon", f"--config-file={c}", "--nofork"], env=env, stderr=subprocess.DEVNULL)
    while not os.path.exists(f"{T}/{ad}"): time.sleep(0.02)
    return p
env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY", "GNOME_SETUP_DISPLAY", "XDG_SESSION_ID", "NOTIFY_SOCKET", "INVOCATION_ID")}
env |= {"HOME": f"{T}/home", "XDG_RUNTIME_DIR": f"{T}/run", "XDG_DATA_HOME": f"{T}/data", "XDG_CONFIG_HOME": f"{T}/conf", "XDG_CACHE_HOME": f"{T}/cache", "XDG_STATE_HOME": f"{T}/state",
        "DBUS_SESSION_BUS_ADDRESS": f"unix:path={T}/ses", "DBUS_SYSTEM_BUS_ADDRESS": f"unix:path={T}/sys", "FM_KONTROL": K, "FM_DURUM": f"{T}/durum.json", "FM_HIZ": f"{T}/hiz", "GSETTINGS_BACKEND": "keyfile", "XDG_SESSION_TYPE": "wayland"}
sur = []; n = kotu = 0
def test(ad, kosul, ek=""):
    global n, kotu; n += 1; kotu += not kosul; print(("GEÇTİ " if kosul else "KALDI ") + ad + ("" if kosul else f"  [{ek}]"), flush=True)
def servis():
    p = subprocess.Popen([sys.executable, "-B", f"{B}/sahte_ortam.py"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); sur.append(p); return p
try:
    sur += [bus_baslat("ses"), bus_baslat("sys")]; sv = servis()
    for a, d in (("enabled-extensions", f"['{UUID}']"), ("welcome-dialog-last-shown-version", "'99'")):
        subprocess.run(["gsettings", "set", "org.gnome.shell", a, d], env=env, check=True)
    gunluk = open(f"{T}/shell.log", "w")
    sh = subprocess.Popen(["gnome-shell", "--headless", "--unsafe-mode", "--virtual-monitor", "1280x800", "--wayland-display", "fm-test"], env=env, stdout=gunluk, stderr=gunluk); sur.append(sh)
    ses = Gio.DBusConnection.new_for_address_sync(f"unix:path={T}/ses", Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
    def js(kod):
        ok, c = ses.call_sync("org.gnome.Shell", "/org/gnome/Shell", "org.gnome.Shell", "Eval", GLib.Variant("(s)", (kod,)), None, 0, 5000, None).unpack()
        if not ok: raise RuntimeError(c)
        return json.loads(c) if c else None
    for _ in range(80):
        if sh.poll() is not None: break
        try:
            if js("Main.layoutManager._startingUp") is False: break
        except (GLib.Error, RuntimeError): pass
        time.sleep(0.25)
    if sh.poll() is not None: raise SystemExit("shell kapandı:\n" + open(f"{T}/shell.log").read()[-2500:])
    for _ in range(40):
        bilgi = js(f"(()=>{{const e=Main.extensionManager.lookup('{UUID}');return {{s:e?.state??null,h:String(e?.error??'')}}}})()")
        if bilgi["s"] in (1, 3): break  # etkin veya hatalı
        time.sleep(0.25)
    test("eklenti GNOME Shell 51'de etkin", bilgi["s"] == 1, bilgi)
    js(f"globalThis.t=Main.extensionManager.lookup('{UUID}').stateObj._gosterge.toggle; true")
    D = "({a:t.subtitle,c:t.checked,z:t._zamanlayici,b:t._bilgi.label.text,s:t._ogeler.get('ofis').sensitive,l:t._bagla.state,g:t.mapped})"
    def bekle(f, sn=4):
        son = time.time() + sn
        while time.time() < son:
            d = js(D)
            if f(d): return d
            time.sleep(0.1)
        return js(D)
    d = bekle(lambda d: d["a"] == "Oyun"); test("mevcut mod görünür", d["a"] == "Oyun" and d["s"], d)
    i = js(f"(()=>{{const s=Main.extensionManager.lookup('{UUID}').stateObj._gosterge._simge;return {{m:s.mapped,w:s.width,i:s.icon_name}}}})()")
    test("üst çubukta mod simgesi görünür", i["m"] and i["w"] > 0 and i["i"] == "input-gaming-symbolic", i)
    test("menü kapalıyken zamanlayıcı yok", d["z"] == 0, d)
    js("Main.panel.statusArea.quickSettings.menu.open(); true"); time.sleep(0.6); js("t.menu.open(); true")
    d = bekle(lambda d: "CPU" in d["b"]); test("menüde sıcaklık ve fan görünür", "CPU" in d["b"] and "Fan %26" in d["b"] and d["z"] > 0, d)
    js("t._ogeler.get('ofis').activate(null); true"); d = bekle(lambda d: d["a"] == "Ofis"); test("menüden Ofis seçilir", d["a"] == "Ofis", d)
    if len(sys.argv) > 1:
        js("Main.panel.statusArea.quickSettings.menu.open(); true"); time.sleep(0.5); js("t.menu.open(); true"); time.sleep(1.2)
        ses.call_sync("org.gnome.Shell", "/org/gnome/Shell/Screenshot", "org.gnome.Shell.Screenshot", "Screenshot", GLib.Variant("(bbs)", (False, False, os.path.abspath(sys.argv[1]))), None, 0, 5000, None)
    js("t.menu.close(); Main.panel.statusArea.quickSettings.menu.close(); true"); d = bekle(lambda d: d["z"] == 0); test("menü kapanınca ölçüm durur", d["z"] == 0, d)
    for b in ("Oyun", "Turbo", "Ofis"):
        js("t.siradaki(true); true"); d = bekle(lambda d: d["a"] == b); test(f"mod tuşu işlevi sıradaki moda geçer: {b}", d["a"] == b, d)
    js("t.modSec('maks'); true"); d = bekle(lambda d: d["a"] == "Maks Fan"); test("Maks Fan menüden seçilir", d["a"] == "Maks Fan", d)
    js("t.siradaki(true); true"); d = bekle(lambda d: d["a"] == "Ofis"); test("mod tuşu Maks Fan'dan Ofis'e döner", d["a"] == "Ofis", d)
    test("mod tuşu kısayolu kayıtlı", js("Main.wm._allowedKeybindings['mod-tusu']") not in (None, 0))
    ayar(izin=False); js("t.modSec('turbo'); true"); time.sleep(0.6); d = js(D); test("yetki reddinde mod değişmez, çökmez", d["a"] == "Ofis", d)
    ayar(var=False); js("t.modSec('turbo'); true"); js("t.menu.open(); true"); d = bekle(lambda d: d["a"] == "Sürücü bulunamadı"); test("sürücü yokken 'Sürücü bulunamadı'", d["a"] == "Sürücü bulunamadı" and not d["s"], d)
    js("t.menu.close(); true"); sv.terminate(); sv.wait(); time.sleep(0.4); d = js(D); test("servis kapanınca çökmez", d["a"] == "Sürücü bulunamadı", d)
    ayar(); sv = servis(); d = bekle(lambda d: d["a"] == "Ofis"); test("servis geri gelince toparlanır", d["a"] == "Ofis", d)
    js("t.menu.open(); true"); js(f"Main.extensionManager.disableExtension('{UUID}'); true"); time.sleep(0.6)
    test("menü açıkken kapatma temiz", js(f"Main.extensionManager.lookup('{UUID}').state") == 2)
    js(f"Main.extensionManager.enableExtension('{UUID}'); true"); time.sleep(0.6)
    test("yeniden etkinleşir", js(f"Main.extensionManager.lookup('{UUID}').state") == 1)
    g = [s for s in open(f"{T}/shell.log").read().splitlines() if "fan-modu" in s.lower() or "Fan Modu" in s]
    beklenen = [s for s in g if ("SetMode" in s or "Fan Modu değiştirilemedi" in s) and ("Yetki verilmedi" in s or "Sürücü bulunamadı" in s)]
    diger = [s for s in g if s not in beklenen]; test("günlükte beklenmeyen eklenti hatası yok", not diger, diger[:4])
finally:
    for p in reversed(sur):
        if p.poll() is None: p.terminate()
    for p in sur:
        try: p.wait(5)
        except subprocess.TimeoutExpired: p.kill()
    if os.environ.get("FM_GUNLUK"): shutil.copy(f"{T}/shell.log", os.environ["FM_GUNLUK"])
    shutil.rmtree(T, ignore_errors=True)
print(f"\n{n - kotu}/{n} geçti"); sys.exit(bool(kotu))
