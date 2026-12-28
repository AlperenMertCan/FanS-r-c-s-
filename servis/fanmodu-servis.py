#!/usr/bin/env python3
"""Fan Modu servisi: firmware modunu (Ofis/Oyun/Turbo/Maks Fan) D-Bus üzerinden değiştirir.

Sürücüye yalnızca W_UW_PERF_PROF (1, 2, 3) ve W_UW_MODE ile iki sabit (0x40 tam fan, 0x00) yazar.
Fan hızı, fan eğrisi, güç limiti veya keyfi değer yazma yolu bilerek yoktur. Boştayken zamanlayıcı çalıştırmaz.
Ofis'te ayrıca Linux'un işlemci hız sınırını (max_perf_pct) düşürür ve GNOME'u Güç Tutumu'nda tutar.
"""
import fcntl
import glob
import json
import os
import struct
import sys
import time

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

AD = "org.fanmodu.FanModu1"
YOL = "/org/fanmodu/FanModu1"
EYLEM = "org.fanmodu.set-mode"
DURUM = os.path.join(os.environ.get("STATE_DIRECTORY", "/var/lib/fanmodu"), "durum.json")

# mod adı -> (sürücü profili, 0x0751'de beklenen bitler, GNOME güç kipi)
# TAM_FAN: firmware'in "full fan mode" biti (çekirdekte FAN_MODE_BOOST), Oyun tabanı üzerinde
TAM_FAN = 0x40
MODLAR = {
    "ofis": (1, 0xA0, "power-saver"),
    "oyun": (2, 0x00, "balanced"),
    "turbo": (3, 0x10, "performance"),
    "maks": (None, TAM_FAN, "performance"),
}
MOD_MASKESI = 0xF0

# Ofis'te en yüksek işlemci hızının yüzdesi. 28.12.2026 ölçümü (aynı yük): %100 -> fan %50, %60 ve altı -> fan %0
OFIS_HIZ_YUZDESI = 50
HIZ_DOSYASI = "/sys/devices/system/cpu/intel_pstate/max_perf_pct"
GUC = ("org.freedesktop.UPower.PowerProfiles", "/org/freedesktop/UPower/PowerProfiles")

XML = f"""
<node><interface name="{AD}">
  <method name="SetMode"><arg type="s" name="mode" direction="in"/></method>
  <method name="SetLinkPowerProfile"><arg type="b" name="enabled" direction="in"/></method>
  <method name="GetStatus"><arg type="a{{sv}}" name="status" direction="out"/></method>
  <property name="Mode" type="s" access="read"/>
  <property name="AvailableModes" type="as" access="read"/>
  <property name="DriverAvailable" type="b" access="read"/>
  <property name="LinkPowerProfile" type="b" access="read"/>
</interface></node>"""


class SurucuHatasi(Exception):
    pass


class Surucu:
    """tuxedo-drivers 4.25.0 tuxedo_io ioctl'leri (numaralar başlıktan derlenerek alındı)."""
    AYGIT = "/dev/tuxedo_io"
    R_HWCHECK_UW = 0x8008EC06
    R_FAN1, R_FAN2 = 0x8008EF10, 0x8008EF11
    R_MODE = 0x8008EF14
    W_PERF_PROF = 0x4008F018
    W_MODE = 0x4008F012

    def _ac(self):
        try:
            fd = os.open(self.AYGIT, os.O_RDWR | os.O_CLOEXEC)
        except OSError as h:
            raise SurucuHatasi("Sürücü bulunamadı") from h
        # Arayüz yokken diğer ioctl'ler sürücüde NULL erişimine yol açabilir: önce bunu denetle.
        try:
            if self._oku(fd, self.R_HWCHECK_UW) != 1:
                raise SurucuHatasi("Uniwill arayüzü etkin değil")
        except BaseException:
            os.close(fd)
            raise
        return fd

    @staticmethod
    def _oku(fd, no):
        tampon = bytearray(8)
        try:
            fcntl.ioctl(fd, no, tampon, True)
        except OSError as h:
            raise SurucuHatasi(f"Okuma hatası: {h.strerror}") from h
        return struct.unpack_from("<i", tampon)[0]

    @staticmethod
    def _yaz(fd, no, deger):
        fcntl.ioctl(fd, no, bytearray(struct.pack("<iI", deger, 0)), True)

    def oku(self):
        fd = self._ac()
        try:
            return {"ham": self._oku(fd, self.R_MODE) & 0xFF,
                    "fan1": round(self._oku(fd, self.R_FAN1) / 2),
                    "fan2": round(self._oku(fd, self.R_FAN2) / 2)}
        finally:
            os.close(fd)

    def profil_yaz(self, profil):
        """profil: 1, 2, 3 veya None (tam fan)."""
        if profil not in (1, 2, 3, None):
            raise ValueError(profil)
        fd = self._ac()
        try:
            if profil is None:
                self._yaz(fd, self.W_MODE, TAM_FAN)
            else:
                # Sürücünün profil komutu tam fan bitini temizlemez; önce onu kapat.
                if self._oku(fd, self.R_MODE) & TAM_FAN:
                    self._yaz(fd, self.W_MODE, 0x00)
                self._yaz(fd, self.W_PERF_PROF, profil)
            time.sleep(0.1)
            return self._oku(fd, self.R_MODE) & 0xFF
        except OSError as h:
            raise SurucuHatasi(f"Yazma hatası: {h.strerror}") from h
        finally:
            os.close(fd)


def ham_mod_adi(ham):
    for ad, (_, bit, _) in MODLAR.items():
        if ham & MOD_MASKESI == bit:
            return ad
    return ""


def cpu_sicakligi():
    for n in glob.glob("/sys/class/hwmon/hwmon*/name"):
        try:
            with open(n) as f:
                if f.read().strip() != "coretemp":
                    continue
            with open(os.path.join(os.path.dirname(n), "temp1_input")) as f:
                return int(f.read()) / 1000
        except (OSError, ValueError):
            continue
    return None


class Servis:
    def __init__(self, surucu, durum_yolu=DURUM):
        self.surucu, self.durum_yolu = surucu, durum_yolu
        self.bus = None
        self.kayitli, self.bagla = self._durum_oku()
        self.mod, self.var = "", False
        self.sinirli = False   # hız sınırını bu servis mi koydu
        self.tutma = None      # Güç Tutumu tutma numarası (HoldProfile)
        self.tutma_bekliyor = False

    # --- kalıcı durum ---
    def _durum_oku(self):
        try:
            with open(self.durum_yolu) as f:
                d = json.load(f)
            mod = d.get("mod")
            return (mod if mod in MODLAR else None), d.get("guc_kipine_bagla") is True
        except (OSError, ValueError, AttributeError):
            return None, False

    def _durum_yaz(self):
        gecici = self.durum_yolu + ".yeni"
        try:
            with open(gecici, "w") as f:
                json.dump({"mod": self.kayitli, "guc_kipine_bagla": self.bagla}, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(gecici, self.durum_yolu)
        except OSError as h:
            print(f"durum kaydedilemedi: {h}", file=sys.stderr)

    # --- donanım ---
    def yenile(self):
        try:
            o = self.surucu.oku()
        except SurucuHatasi:
            self._ozellik(var=False, mod="")
            return None
        self._ozellik(var=True, mod=ham_mod_adi(o["ham"]))
        if (self.mod == "ofis") != self.sinirli:  # mod dışarıdan değişmiş
            self._ofis_ayari()
        return o

    def uygula(self, mod):
        profil, beklenen, _ = MODLAR[mod]
        ham = self.surucu.profil_yaz(profil)
        self._ozellik(var=True, mod=ham_mod_adi(ham))
        self._ofis_ayari()
        if ham & MOD_MASKESI != beklenen:
            raise SurucuHatasi(f"Firmware modu kabul etmedi (0x{ham:02x})")

    def _ofis_ayari(self):
        """Ofis'te hız sınırını ve Güç Tutumu'nu uygular, Ofis'ten çıkınca ikisini de bırakır."""
        ofis = self.mod == "ofis"
        if ofis or self.sinirli:
            try:
                with open(HIZ_DOSYASI, "w") as f:
                    f.write(str(OFIS_HIZ_YUZDESI if ofis else 100))
            except OSError as h:
                print(f"işlemci hız sınırı yazılamadı: {h}", file=sys.stderr)
            self.sinirli = ofis
        if ofis and not self.bagla:
            self._guc_tut()
        elif not ofis:
            self._guc_birak()

    def _guc_tut(self):
        if self.tutma is not None or self.tutma_bekliyor or not self.bus:
            return

        def bitti(bus, sonuc):
            self.tutma_bekliyor = False
            try:
                self.tutma = bus.call_finish(sonuc).unpack()[0]
            except GLib.Error as h:
                print(f"Güç Tutumu istenemedi: {h.message}", file=sys.stderr)
                return
            if self.mod != "ofis" or self.bagla:  # yanıt gelene kadar mod değişmiş
                self._guc_birak()
        self.tutma_bekliyor = True
        self.bus.call(*GUC, GUC[0], "HoldProfile",
                      GLib.Variant("(sss)", ("power-saver", "Fan Modu: Ofis", "org.fanmodu")),
                      GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, 5000, None, bitti)

    def _guc_birak(self):
        if self.tutma is not None:
            no, self.tutma = self.tutma, None
            self.bus.call(*GUC, GUC[0], "ReleaseProfile", GLib.Variant("(u)", (no,)),
                          None, Gio.DBusCallFlags.NONE, 5000, None, None)

    def _tutma_bitti(self, _b, _g, _y, _a, _s, arg):
        if arg.unpack()[0] == self.tutma:  # kullanıcı güç kipini elle değiştirdi: ona uy
            self.tutma = None

    def geri_yukle(self, neden):
        if self.kayitli:
            try:
                self.uygula(self.kayitli)
                print(f"{neden}: '{self.kayitli}' geri yüklendi", flush=True)
            except SurucuHatasi as h:
                print(f"{neden}: geri yüklenemedi: {h}", file=sys.stderr)
                self.yenile()
        else:
            self.yenile()
        return GLib.SOURCE_REMOVE

    # --- D-Bus ---
    def _ozellik(self, **yeni):
        adlar = {"mod": ("Mode", "s"), "var": ("DriverAvailable", "b"), "bagla": ("LinkPowerProfile", "b")}
        degisen = {}
        for k, v in yeni.items():
            if getattr(self, k) != v:
                setattr(self, k, v)
                degisen[adlar[k][0]] = GLib.Variant(adlar[k][1], v)
        if degisen and self.bus:
            self.bus.emit_signal(None, YOL, "org.freedesktop.DBus.Properties", "PropertiesChanged",
                                 GLib.Variant("(sa{sv}as)", (AD, degisen, [])))

    def ozellik_al(self, _b, _g, _y, _a, ad):
        return {"Mode": lambda: GLib.Variant("s", self.mod),
                "AvailableModes": lambda: GLib.Variant("as", list(MODLAR)),
                "DriverAvailable": lambda: GLib.Variant("b", self.var),
                "LinkPowerProfile": lambda: GLib.Variant("b", self.bagla)}[ad]()

    def cagri(self, _bus, gonderen, _yol, _arayuz, yontem, arg, cagri):
        if yontem == "GetStatus":
            cagri.return_value(GLib.Variant("(a{sv})", (self._durum(),)))
            return
        deger = arg.unpack()[0]
        if yontem == "SetMode" and deger not in MODLAR:
            cagri.return_dbus_error(f"{AD}.InvalidMode", "Geçersiz mod. İzinliler: " + ", ".join(MODLAR))
            return
        self._yetki(gonderen, cagri, lambda: self._yetkili(yontem, deger, cagri))

    def _durum(self):
        o, s = self.yenile(), cpu_sicakligi()
        d = {"driver": GLib.Variant("b", self.var), "mode": GLib.Variant("s", self.mod)}
        if s is not None:
            d["cpu_temp"] = GLib.Variant("d", s)
        if o:
            for f in ("fan1", "fan2"):
                if 0 <= o[f] <= 100:
                    d[f] = GLib.Variant("i", o[f])
        return d

    def _yetkili(self, yontem, deger, cagri):
        if yontem == "SetLinkPowerProfile":
            self._ozellik(bagla=deger)
            self._durum_yaz()
            if deger and self.mod:
                self._guc_kipi(self.mod)
        else:
            try:
                self.uygula(deger)
            except SurucuHatasi as h:
                self.yenile()
                cagri.return_dbus_error(f"{AD}.DriverError", str(h))
                return
            if self.kayitli != deger:
                self.kayitli = deger
                self._durum_yaz()
            if self.bagla:
                self._guc_kipi(deger)
        cagri.return_value(None)

    def _yetki(self, gonderen, cagri, tamam):
        def bitti(bus, sonuc):
            try:
                izinli = bus.call_finish(sonuc).unpack()[0][0]
            except GLib.Error as h:
                print(f"polkit hatası: {h.message}", file=sys.stderr)
                izinli = False
            if izinli:
                tamam()
            else:
                cagri.return_dbus_error("org.freedesktop.DBus.Error.AccessDenied", "Yetki verilmedi")
        self.bus.call("org.freedesktop.PolicyKit1", "/org/freedesktop/PolicyKit1/Authority",
                      "org.freedesktop.PolicyKit1.Authority", "CheckAuthorization",
                      GLib.Variant("((sa{sv})sa{ss}us)",
                                   (("system-bus-name", {"name": GLib.Variant("s", gonderen)}), EYLEM, {}, 1, "")),
                      GLib.VariantType("((bba{ss}))"), Gio.DBusCallFlags.NONE, 120000, None, bitti)

    def _guc_kipi(self, mod):
        def bitti(bus, sonuc):
            try:
                bus.call_finish(sonuc)
            except GLib.Error as h:
                print(f"GNOME güç kipi ayarlanamadı: {h.message}", file=sys.stderr)
        self.bus.call(*GUC, "org.freedesktop.DBus.Properties", "Set",
                      GLib.Variant("(ssv)", (GUC[0], "ActiveProfile", GLib.Variant("s", MODLAR[mod][2]))),
                      None, Gio.DBusCallFlags.NONE, 5000, None, bitti)

    def _uyku(self, _b, _g, _y, _a, _s, arg):
        if not arg.unpack()[0]:  # False = uyandı
            GLib.timeout_add_seconds(3, self.geri_yukle, "uyanma")

    def bus_hazir(self, bus, _ad):
        self.bus = bus
        bus.register_object(YOL, Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0],
                            self.cagri, self.ozellik_al, None)
        bus.signal_subscribe("org.freedesktop.login1", "org.freedesktop.login1.Manager", "PrepareForSleep",
                             "/org/freedesktop/login1", None, Gio.DBusSignalFlags.NONE, self._uyku)
        bus.signal_subscribe(GUC[0], GUC[0], "ProfileReleased", GUC[1], None,
                             Gio.DBusSignalFlags.NONE, self._tutma_bitti)
        self.geri_yukle("açılış")


def calistir(servis):
    dongu = GLib.MainLoop()
    kod = []

    def kayip(_bus, _ad):
        print("D-Bus adı alınamadı veya kayboldu", file=sys.stderr)
        kod.append(1)
        dongu.quit()
    Gio.bus_own_name(Gio.BusType.SYSTEM, AD, Gio.BusNameOwnerFlags.NONE, servis.bus_hazir, None, kayip)
    dongu.run()
    return kod[0] if kod else 0


if __name__ == "__main__":
    sys.exit(calistir(Servis(Surucu())))
