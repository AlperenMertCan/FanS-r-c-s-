#!/usr/bin/env bash
# Fan Modu'nun kurduğu her şeyi kaldırır.
set -uo pipefail
[ "$(id -u)" != 0 ] || { echo "Root olarak değil, normal kullanıcıyla çalıştır."; exit 1; }
KOK="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
gnome-extensions disable fan-modu@local 2>/dev/null
python3 "$KOK/kurulum/eklenti-ayar.py" cikar
rm -rf "${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/fan-modu@local"
pkexec bash "$KOK/kurulum/root-kaldir.sh" || { echo "Sistem kısmı eksik kaldı; yukarıdaki uyarılara bak."; exit 1; }
echo "Kaldırıldı. EC'nin tamamen sıfırlanması için laptopu kapatıp aç."
