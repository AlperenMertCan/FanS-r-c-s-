#!/usr/bin/env bash
# Fan Modu kurulumu. Normal kullanıcıyla çalıştır; parola penceresini sistem açar.
set -euo pipefail
[ "$(id -u)" != 0 ] || { echo "Root olarak değil, normal kullanıcıyla çalıştır."; exit 1; }
KOK="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
pkexec bash "$KOK/kurulum/root-kur.sh"
E="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/fan-modu@local"
install -Dm644 "$KOK/eklenti/metadata.json" "$E/metadata.json"
install -Dm644 "$KOK/eklenti/extension.js" "$E/extension.js"
install -Dm644 -t "$E/schemas" "$KOK"/eklenti/schemas/*.xml
glib-compile-schemas "$E/schemas"
python3 "$KOK/kurulum/eklenti-ayar.py" ekle
echo "Kuruldu. Düğmenin görünmesi için oturumu kapatıp aç."
