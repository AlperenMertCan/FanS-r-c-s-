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
