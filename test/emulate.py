# From https://github.com/Rotor-Pro/it30pro-analog (PolyForm Noncommercial 1.0.0), cut down to the emulated flash itself.
import struct
from unicorn import *
from unicorn.arm_const import *

import model as build

PAGE, SLOTS, RECORD = 0x0800B800, 25, 80
SPARE, KEPT = 41, 4
RAM_END = 0x20020000
STOP = 0x08000100


class Flash:
    """The main MCU with one image in it. Peripherals read as 0: nothing is ever busy."""

    def __init__(self, image, h, page=None):
        self.h = h
        u = self.u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
        u.mem_map(0x08000000, 0x100000)
        u.mem_map(0x20000000, 0x20000)
        u.mem_map(0x10000000, 0x10000)
        u.mem_map(0x40000000, 0x10000000)
        u.mem_map(0xE0000000, 0x100000)
        u.mem_write(0x08000000, b'\xff' * 0xC000)
        u.mem_write(build.BASE, image[:build.FREE_END])
        u.mem_write(0x20000000, b'\xa5' * 0x20000)      # RAM comes up with anything in it
        if page:
            u.mem_write(PAGE, page)
        # the start-up code copies and clears RAM, then goes on to the C library's entry
        self.sp = struct.unpack('<I', image[:4])[0]
        u.reg_write(UC_ARM_REG_SP, RAM_END - 0x100)
        u.emu_start(h['STOCK_SCATTER'] | 1, build.BASE + 0x25A, count=3_000_000)
        if u.reg_read(UC_ARM_REG_PC) != build.BASE + 0x25A:
            raise SystemExit('start-up code did not finish')

    def call(self, address, *args):
        u = self.u
        for r, v in zip((UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3), args):
            u.reg_write(r, v)
        u.reg_write(UC_ARM_REG_SP, self.sp)
        u.reg_write(UC_ARM_REG_LR, STOP | 1)
        u.emu_start(address | 1, STOP, count=2_000_000)
        if u.reg_read(UC_ARM_REG_PC) != STOP:
            raise SystemExit('0x%08X did not return, stuck at 0x%08X' % (address, u.reg_read(UC_ARM_REG_PC)))
        return u.reg_read(UC_ARM_REG_R0)

    def ram(self):
        """Everything the firmware knows as RAM but its stack, in which dead return addresses lie."""
        return bytes(self.u.mem_read(0x20000000, self.sp - 0x400 - 0x20000000)) + bytes(self.u.mem_read(0x10000000, 0x10000))

    def page(self):
        return bytes(self.u.mem_read(PAGE, 2048))

    def poke(self, a, *b):
        self.u.mem_write(a, bytes(b))

    def peek(self, a, n=1):
        b = bytes(self.u.mem_read(a, n))
        return b[0] if n == 1 else b

    def save(self):
        """What the main loop does until the countdown of "a setting changed" is over."""
        self.call(self.h['STOCK_SAVE_SOON'])
        for _ in range(60):
            self.call(self.h['STOCK_TRIGGER'])


def newest(page):
    used = [i for i in range(SLOTS) if page[i * RECORD] == 0x5A]
    return (max(used), page[max(used) * RECORD:][:RECORD]) if used else (None, None)
