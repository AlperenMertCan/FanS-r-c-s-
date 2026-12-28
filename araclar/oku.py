#!/usr/bin/env python3
"""tuxedo_io'dan SALT OKUNUR bilgi. Yazma ioctl'i içermez.
Numaralar tuxedo-drivers 4.25.0 tuxedo_io_ioctl.h başlığından derlenerek alındı.
Kullanım: sudo python3 -I oku.py [saniye]   (varsayılan 40, en çok 120)"""
import fcntl, glob, os, struct, sys, time
AYGIT = "/dev/tuxedo_io"
R_HWCHECK_UW, R_MODEL = 0x8008EC06, 0x8008EF01
R_FAN1, R_FAN2 = 0x8008EF10, 0x8008EF11
R_TEMP1, R_TEMP2 = 0x8008EF12, 0x8008EF13
R_MODE, R_MODE_EN, R_PROFS = 0x8008EF14, 0x8008EF15, 0x8008EF21

def oku(fd, no):
    b = bytearray(8)
    fcntl.ioctl(fd, no, b, True)
    return struct.unpack_from("<i", b)[0]

def coretemp():
    for n in glob.glob("/sys/class/hwmon/hwmon*/name"):
        if open(n).read().strip() == "coretemp":
            return int(open(os.path.join(os.path.dirname(n), "temp1_input")).read()) // 1000

def tcc():
    for t in glob.glob("/sys/class/thermal/cooling_device*/type"):
        if open(t).read().strip() == "TCC Offset":
            return int(open(os.path.join(os.path.dirname(t), "cur_state")).read())

def main():
    sure = min(max(int(sys.argv[1]) if len(sys.argv) > 1 else 40, 2), 120)
    if not os.path.exists(AYGIT):
        sys.exit("Sürücü bulunamadı: /dev/tuxedo_io yok.")
    try:
        fd = os.open(AYGIT, os.O_RDONLY)
    except PermissionError:
        sys.exit("Yetki yok: sudo ile çalıştır.")
    # Uniwill arayüzü yoksa diğer okumalar sürücüde NULL erişimine yol açabilir: ÖNCE bunu denetle.
    if oku(fd, R_HWCHECK_UW) != 1:
        sys.exit("Uniwill arayüzü etkin değil. DUR.")
    print(f"model=0x{oku(fd, R_MODEL):02x} profil_sayısı={oku(fd, R_PROFS)} elle_kontrol=0x{oku(fd, R_MODE_EN):02x}")
    son = time.monotonic() + sure
    while time.monotonic() < son:
        f1, f2 = oku(fd, R_FAN1), oku(fd, R_FAN2)
        print(f"{time.strftime('%T')} mod(0x0751)=0x{oku(fd, R_MODE):02x} TCC={tcc()} "
              f"EC_cpu={oku(fd, R_TEMP1)}C coretemp={coretemp()}C EC_2={oku(fd, R_TEMP2)}C "
              f"fan1={f1}/200 (%{f1/2:.0f}) fan2={f2}/200 (%{f2/2:.0f})", flush=True)
        time.sleep(2)

try:
    main()
except KeyboardInterrupt:
    pass
