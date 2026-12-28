#!/usr/bin/env python3
"""4. aşama: yalnızca W_UW_PERF_PROF (1,2,3) ile firmware modlarını dener.
Fan hızı, fan eğrisi, TDP ve ham mod (W_UW_MODE) komutu İÇERMEZ. Her çıkışta ilk moda döner."""
import fcntl, os, signal, struct, subprocess, sys, time
import importlib.util
_s = importlib.util.spec_from_file_location("okuma", os.path.join(os.path.dirname(os.path.abspath(__file__)), "okuma_ortak.py"))
o = importlib.util.module_from_spec(_s); _s.loader.exec_module(o)
W_PERF_PROF = 0x4008F018
PROFIL = {1: 0xA0, 2: 0x00, 3: 0x10}          # tuxedo_io.c: uw_set_performance_profile_v1
SINIR, ADIM_SN = 90, 15
SIRA = [(1, "A"), (3, "B"), (2, "C")]

def yaz_profil(fd, p):
    assert p in PROFIL
    fcntl.ioctl(fd, W_PERF_PROF, bytearray(struct.pack("<iI", p, 0)), True)
    time.sleep(0.3)
    return o.oku(fd, o.R_MODE)

def satir(fd, etiket):
    t = o.coretemp()
    print(f"{time.strftime('%T')} {etiket} mod=0x{o.oku(fd, o.R_MODE):02x} TCC={o.tcc()} cpu={t}C "
          f"fan1=%{o.oku(fd, o.R_FAN1)/2:.0f} fan2=%{o.oku(fd, o.R_FAN2)/2:.0f}", flush=True)
    return t

def main():
    if not os.path.exists(o.AYGIT): sys.exit("Sürücü bulunamadı.")
    fd = os.open(o.AYGIT, os.O_RDWR)
    if o.oku(fd, o.R_HWCHECK_UW) != 1: sys.exit("Uniwill arayüzü yok. DUR.")
    ilk = o.oku(fd, o.R_MODE)
    don = {v: k for k, v in PROFIL.items()}.get(ilk)
    if don is None: sys.exit(f"Başlangıç modu tanınmıyor (0x{ilk:02x}); hiçbir şey yazılmadı. DUR.")
    print(f"ilk_mod=0x{ilk:02x}", flush=True)
    def sinyal(*_): raise SystemExit("sinyalle durduruldu")
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP): signal.signal(s, sinyal)
    yuk = []
    try:
        for _ in range(2):
            yuk.append(subprocess.Popen(["/usr/bin/openssl", "speed", "-seconds", "90", "-bytes", "16384", "-evp", "sha512"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, user="nobody", group="nobody", extra_groups=[], cwd="/"))
        bas = time.monotonic()
        while time.monotonic() - bas < 10:
            if satir(fd, "[ilk]") >= SINIR: raise SystemExit("90C sınırı: test bitirildi")
            time.sleep(2)
        for p, ad in SIRA:
            print(f"ADIM {ad}", flush=True)
            geri = yaz_profil(fd, p)
            print(f"  profil {p}: beklenen=0x{PROFIL[p]:02x} okunan=0x{geri:02x} {'TUTTU' if geri == PROFIL[p] else 'TUTMADI'}", flush=True)
            bas = time.monotonic()
            while time.monotonic() - bas < ADIM_SN:
                if satir(fd, f"[{ad}]") >= SINIR: raise SystemExit("90C sınırı: test bitirildi")
                time.sleep(2)
    finally:
        for y in yuk: y.kill()
        geri = yaz_profil(fd, don)
        print(f"GERI_DONUS mod=0x{geri:02x} (ilk 0x{ilk:02x}) {'TAMAM' if geri == ilk else 'SORUN'}", flush=True)

main()
