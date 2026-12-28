import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import {QuickMenuToggle, SystemIndicator} from 'resource:///org/gnome/shell/ui/quickSettings.js';

const AD = 'org.fanmodu.FanModu1';
const YOL = '/org/fanmodu/FanModu1';
const YENILEME_SN = 2;

const Proxy = Gio.DBusProxy.makeProxyWrapper(`
<node><interface name="${AD}">
  <method name="SetMode"><arg type="s" direction="in"/></method>
  <method name="SetLinkPowerProfile"><arg type="b" direction="in"/></method>
  <method name="GetStatus"><arg type="a{sv}" direction="out"/></method>
  <property name="Mode" type="s" access="read"/>
  <property name="DriverAvailable" type="b" access="read"/>
  <property name="LinkPowerProfile" type="b" access="read"/>
</interface></node>`);

const MODLAR = new Map([
    ['ofis', {ad: 'Ofis', simge: 'power-profile-power-saver-symbolic'}],
    ['oyun', {ad: 'Oyun', simge: 'input-gaming-symbolic'}],
    ['turbo', {ad: 'Turbo', simge: 'power-profile-performance-symbolic'}],
    ['maks', {ad: 'Maks Fan', simge: 'weather-windy-symbolic'}],
]);
// Mod tuşu ve düğme tıklaması bunlarda gezer; Maks Fan yanlışlıkla açılmasın diye yalnızca menüde.
const DONGU = ['ofis', 'oyun', 'turbo'];
const VARSAYILAN_SIMGE = 'power-profile-balanced-symbolic';

const FanModuToggle = GObject.registerClass(
class FanModuToggle extends QuickMenuToggle {
    _init() {
        super._init({
            title: 'Fan Modu',
            iconName: VARSAYILAN_SIMGE,
            menuButtonAccessibleName: 'Fan modu menüsünü aç',
        });
        this._zamanlayici = 0;
        this._bekliyor = false;
        this._iptal = new Gio.Cancellable();

        this.menu.setHeader(VARSAYILAN_SIMGE, 'Fan Modu');
        this._ogeler = new Map();
        for (const [mod, {ad, simge}] of MODLAR) {
            const oge = new PopupMenu.PopupImageMenuItem(ad, simge);
            oge.connect('activate', () => this.modSec(mod));
            this.menu.addMenuItem(oge);
            this._ogeler.set(mod, oge);
        }
        this.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._bilgi = new PopupMenu.PopupMenuItem('', {reactive: false, can_focus: false});
        this.menu.addMenuItem(this._bilgi);
        this._bagla = new PopupMenu.PopupSwitchMenuItem('GNOME güç kipini eşle', false);
        this._bagla.connect('toggled', (_o, durum) => this._cagir('SetLinkPowerProfile', durum));
        this.menu.addMenuItem(this._bagla);

        this.connect('clicked', () => this.siradaki());
        this.menu.connect('open-state-changed', (_m, acik) => {
            if (acik)
                this._baslat();
            else
                this._durdur();
        });

        this._proxy = new Proxy(Gio.DBus.system, AD, YOL, (_p, hata) => {
            if (this._iptal.is_cancelled())
                return;
            if (hata)
                console.warn(`Fan Modu: ${hata.message}`);
            this._esitle();
        }, this._iptal, Gio.DBusProxyFlags.DO_NOT_AUTO_START);
        this._proxy.connectObject(
            'g-properties-changed', () => this._esitle(),
            'notify::g-name-owner', () => this._esitle(), this);
        this._esitle();
    }

    get _hazir() {
        return !!this._proxy?.g_name_owner && this._proxy.DriverAvailable === true;
    }

    _esitle() {
        const hazir = this._hazir;
        const mod = hazir ? this._proxy.Mode : null;
        const bilgi = MODLAR.get(mod);
        const altyazi = hazir ? bilgi?.ad ?? 'Bilinmiyor' : 'Sürücü bulunamadı';

        this.set({
            subtitle: altyazi,
            iconName: bilgi?.simge ?? VARSAYILAN_SIMGE,
            checked: hazir && !!bilgi && mod !== 'oyun',
        });
        this.menu.setHeader(this.iconName, 'Fan Modu', altyazi);
        for (const [ad, oge] of this._ogeler) {
            oge.setSensitive(hazir);
            oge.setOrnament(ad === mod ? PopupMenu.Ornament.CHECK : PopupMenu.Ornament.NONE);
        }
        this._bagla.setSensitive(hazir);
        this._bagla.setToggleState(this._proxy?.LinkPowerProfile === true);
        if (!hazir)
            this._bilgi.label.text = 'Sürücü veya servis çalışmıyor';
    }

    async _cagir(yontem, ...arg) {
        if (!this._proxy?.g_name_owner) {
            this._esitle();
            return false;
        }
        try {
            await this._proxy[`${yontem}Async`](...arg, this._iptal);
            return true;
        } catch (hata) {
            if (hata.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                return false;
            Gio.DBusError.strip_remote_error(hata);
            console.warn(`Fan Modu: ${yontem}: ${hata.message}`);
            Main.notifyError('Fan Modu değiştirilemedi', hata.message);
            this._esitle();
            return false;
        }
    }

    modSec(mod) {
        return this._cagir('SetMode', mod);
    }

    // Ofis -> Oyun -> Turbo -> Ofis (Maks Fan'dan Ofis'e döner)
    async siradaki(osd = false) {
        if (this._bekliyor)
            return;
        if (!this._hazir) {
            if (osd)
                Main.osdWindowManager.showAll(Gio.ThemedIcon.new(VARSAYILAN_SIMGE), 'Fan Modu: Sürücü bulunamadı', null, null);
            return;
        }
        const mod = DONGU[(DONGU.indexOf(this._proxy.Mode) + 1) % DONGU.length];
        this._bekliyor = true;
        try {
            if (await this.modSec(mod) && osd) {
                const {ad, simge} = MODLAR.get(mod);
                Main.osdWindowManager.showAll(Gio.ThemedIcon.new(simge), `Fan Modu: ${ad}`, null, null);
            }
        } finally {
            this._bekliyor = false;
        }
    }

    _baslat() {
        this._durdur();
        this._olc();
        this._zamanlayici = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, YENILEME_SN, () => {
            this._olc();
            return GLib.SOURCE_CONTINUE;
        });
    }

    _durdur() {
        if (this._zamanlayici)
            GLib.source_remove(this._zamanlayici);
        this._zamanlayici = 0;
    }

    async _olc() {
        if (!this._proxy?.g_name_owner)
            return;
        try {
            const [ham] = await this._proxy.GetStatusAsync(this._iptal);
            const d = Object.fromEntries(Object.entries(ham).map(([k, v]) => [k, v.deepUnpack()]));
            const parca = [];
            if (d.cpu_temp !== undefined)
                parca.push(`CPU ${Math.round(d.cpu_temp)}°C`);
            const fanlar = [d.fan1, d.fan2].filter(f => f !== undefined);
            if (fanlar.length)
                parca.push(`Fan %${Math.max(...fanlar)}`);
            if (!d.driver)
                parca.push('Sürücü bulunamadı');
            this._bilgi.label.text = parca.join('  ·  ') || 'Ölçüm yok';
        } catch (hata) {
            if (!hata.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
                this._bilgi.label.text = 'Ölçüm okunamadı';
        }
    }

    destroy() {
        this._durdur();
        this._iptal.cancel();
        this._proxy?.disconnectObject(this);
        this._proxy = null;
        super.destroy();
    }
});

const FanModuGosterge = GObject.registerClass(
class FanModuGosterge extends SystemIndicator {
    _init() {
        super._init();
        this.toggle = new FanModuToggle();
        this.quickSettingsItems.push(this.toggle);

        // Üst çubukta o anki modun simgesi
        this._simge = this._addIndicator();
        this.toggle.bind_property('icon-name', this._simge, 'icon-name',
            GObject.BindingFlags.SYNC_CREATE);
        this._simge.visible = true;
    }

    destroy() {
        this.quickSettingsItems.forEach(o => o.destroy());
        this.toggle = null;
        super.destroy();
    }
});

export default class FanModuEklentisi extends Extension {
    enable() {
        this._gosterge = new FanModuGosterge();
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._gosterge);
        this._ayarlar = this.getSettings();
        Main.wm.addKeybinding('mod-tusu', this._ayarlar, Meta.KeyBindingFlags.IGNORE_AUTOREPEAT,
            Shell.ActionMode.NORMAL | Shell.ActionMode.OVERVIEW | Shell.ActionMode.POPUP,
            () => this._gosterge?.toggle.siradaki(true));
    }

    disable() {
        Main.wm.removeKeybinding('mod-tusu');
        this._ayarlar = null;
        this._gosterge?.destroy();
        this._gosterge = null;
    }
}
