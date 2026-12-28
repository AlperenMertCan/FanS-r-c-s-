"""Test için: özel 'sistem' bus'ında sahte polkit/logind/güç kipi + gerçek servis kodu + sahte sürücü."""
import importlib.util, json, os, sys
import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sp = importlib.util.spec_from_file_location("fm", os.path.join(kok, "servis", "fanmodu-servis.py"))
fm = importlib.util.module_from_spec(sp); sp.loader.exec_module(fm)
fm.HIZ_DOSYASI = os.environ["FM_HIZ"]
KONTROL = os.environ["FM_KONTROL"]      # JSON: {"var":bool,"izin":bool,"inat":bool}

def kontrol():
    with open(KONTROL) as f: return json.load(f)

class SahteSurucu:
    ham = 0x00
    def _v(self):
        if not kontrol()["var"]: raise fm.SurucuHatasi("Sürücü bulunamadı")
    def oku(self): self._v(); return {"ham": self.ham, "fan1": 25, "fan2": 26}
    def profil_yaz(self, p):
        assert p in (1, 2, 3, None); self._v()
        if not kontrol().get("inat"): SahteSurucu.ham = {1: 0xA0, 2: 0, 3: 0x10, None: 0x40}[p]
        with open(KONTROL + ".yazma", "a") as f: f.write(f"{p}\n")
        return self.ham

if __name__ == "__main__":
    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
    def pk(_b, _s, _y, _a, _m, arg, c):
        assert arg.unpack()[1] == "org.fanmodu.set-mode"
        c.return_value(GLib.Variant("((bba{ss}))", ((kontrol()["izin"], False, {}),)))
    X = '<node><interface name="org.freedesktop.PolicyKit1.Authority"><method name="CheckAuthorization"><arg type="(sa{sv})" direction="in"/><arg type="s" direction="in"/><arg type="a{ss}" direction="in"/><arg type="u" direction="in"/><arg type="s" direction="in"/><arg type="(bba{ss})" direction="out"/></method></interface></node>'
    bus.register_object("/org/freedesktop/PolicyKit1/Authority", Gio.DBusNodeInfo.new_for_xml(X).interfaces[0], pk, None, None)
    G = '<node><interface name="org.freedesktop.UPower.PowerProfiles"><property name="ActiveProfile" type="s" access="readwrite"/><method name="HoldProfile"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="u" direction="out"/></method><method name="ReleaseProfile"><arg type="u" direction="in"/></method></interface></node>'
    def gset(_b, _s, _y, _a, _p, v):
        with open(KONTROL + ".guc", "a") as f: f.write(v.unpack() + "\n")
        return True
    def gcagri(_b, _s, _y, _a, m, arg, c):
        gcagri.no += m == "HoldProfile"
        with open(KONTROL + ".tut", "a") as f: f.write(f"{m}:{arg.unpack()[0]}\n")
        c.return_value(GLib.Variant("(u)", (gcagri.no,)) if m == "HoldProfile" else None)
    gcagri.no = 0
    def elle():  # SIGUSR2: kullanıcı güç kipini elle değiştirdi
        bus.emit_signal(None, "/org/freedesktop/UPower/PowerProfiles", "org.freedesktop.UPower.PowerProfiles", "ProfileReleased", GLib.Variant("(u)", (gcagri.no,)))
        return True
    GLib.unix_signal_add(0, 12, elle)
    bus.register_object("/org/freedesktop/UPower/PowerProfiles", Gio.DBusNodeInfo.new_for_xml(G).interfaces[0], gcagri, lambda *_: GLib.Variant("s", "balanced"), gset)
    for ad in ("org.freedesktop.PolicyKit1", "org.freedesktop.UPower.PowerProfiles", "org.freedesktop.login1"):
        Gio.bus_own_name_on_connection(bus, ad, 0, None, None)
    def uyandir():
        bus.emit_signal(None, "/org/freedesktop/login1", "org.freedesktop.login1.Manager", "PrepareForSleep", GLib.Variant("(b)", (False,)))
        return True
    GLib.unix_signal_add(0, 10, uyandir)  # SIGUSR1
    sys.exit(fm.calistir(fm.Servis(SahteSurucu(), os.environ["FM_DURUM"])))
