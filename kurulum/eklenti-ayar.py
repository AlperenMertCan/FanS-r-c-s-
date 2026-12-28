"""Eklentiyi kullanıcının etkin listesine ekler/çıkarır; diğer eklentilere dokunmaz."""
import sys
from gi.repository import Gio
U = "fan-modu@local"; a = Gio.Settings.new("org.gnome.shell")
for anahtar, istenen in (("enabled-extensions", sys.argv[1] == "ekle"), ("disabled-extensions", False)):
    l = a.get_strv(anahtar); y = [x for x in l if x != U] + ([U] if istenen else [])
    if y != l: a.set_strv(anahtar, y)
Gio.Settings.sync()
