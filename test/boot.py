# From https://github.com/Rotor-Pro/it30pro-analog (PolyForm Noncommercial 1.0.0), cut down to the emulated flash itself.
"""Boot a whole flash in an ARM emulator and look at its screen. Godox's firmware runs from its first instruction; what it sends to the display is kept as a picture.
The chip is modelled just well enough: clocks are ready at once, transfers are done at once, timers tick, nothing is ever on the shoe."""
import collections, struct
from unicorn import *
from unicorn import arm_const
from unicorn.arm_const import *
from PIL import Image

import model as build, emulate

TIMERS = {24: 0x40014000, 25: 0x40010000, 26: 0x40014800, 28: 0x40000000, 29: 0x40000400, 30: 0x40000800,
          50: 0x40000C00, 54: 0x40001000, 55: 0x40001400}
DMA = list(range(11, 18)) + [47] + list(range(56, 61)) + [68, 69, 70]
REGS = [getattr(arm_const, 'UC_ARM_REG_R%d' % i) for i in range(13)] + [UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_PC, UC_ARM_REG_CPSR]


class Booted(emulate.Flash):
    def __init__(self, image, h, page=None):
        super().__init__(image, h, page)
        u = self.u
        self.irq, self.ticks, self.fault = set(), 0, None
        self.frame = Image.new('RGB', (320, 172))
        self.vectors = struct.unpack_from('<98I', image, 0)
        self.pins = {0: 0x0040}                            # port A: on, no USB (bit 6), the radio answers
        self.flush = None
        u.hook_add(UC_HOOK_MEM_READ, self.reads, begin=0x40000000, end=0x4FFFFFFF)
        u.hook_add(UC_HOOK_MEM_WRITE, self.bit_band, begin=0x42000000, end=0x43FFFFFF)
        u.hook_add(UC_HOOK_MEM_WRITE, self.enables, begin=0xE000E100, end=0xE000E11F)
        u.hook_add(UC_HOOK_MEM_UNMAPPED, self.unmapped)
        for a in (h['STOCK_DELAY_MS'], h['STOCK_DELAY_US']):
            u.hook_add(UC_HOOK_CODE, self.ret, begin=a, end=a)
        u.hook_add(UC_HOOK_CODE, self.error, begin=h['STOCK_ERROR'], end=h['STOCK_ERROR'])
        u.hook_add(UC_HOOK_CODE, self.refreshes, begin=h['STOCK_REFRESH'], end=h['STOCK_REFRESH'])
        u.reg_write(UC_ARM_REG_SP, self.sp)
        self.pc = (build.BASE + 0x25A) | 1

    def w(self, a):
        return struct.unpack('<I', self.u.mem_read(a, 4))[0]

    def ret(self, u, a, size, _):
        u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR) | 1)

    def unmapped(self, u, access, a, size, v, _):
        self.fault = 'access to %08x at %08x' % (a, u.reg_read(UC_ARM_REG_PC))
        return False

    def enables(self, u, access, a, size, v, _):
        self.irq.update((a - 0xE000E100) * 8 + i for i in range(32) if v >> i & 1)

    def bit_band(self, u, access, a, size, v, _):
        o = a - 0x42000000
        b, bit = 0x40000000 + (o // 32 & ~3), (o % 128) // 4
        u.mem_write(b, struct.pack('<I', self.w(b) | 1 << bit if v & 1 else self.w(b) & ~(1 << bit)))

    def reads(self, u, access, a, size, v, _):
        b = a & ~3
        x = y = self.w(b)
        if b == 0x40023800:   y = x & ~0x0A020002 | (x & 0x05010001) << 1      # oscillators: ready when on
        elif b == 0x40023808: y = x & ~0xC | (x & 3) << 2                      # the clock that was asked for
        elif b in (0x40023870, 0x40023874): y = x & ~2 | (x & 1) << 1
        elif b == 0x4000280C: y = x | 0x77                                     # clock chip
        elif b in (0x40013008, 0x40003808, 0x40003C08): y = 3                  # SPI
        elif b in (0x40012000, 0x40012100, 0x40012200): y = x | 2              # ADC
        elif b in (0x40026000, 0x40026004, 0x40026400, 0x40026404): y = 0x0C300C30
        elif b in (0x40011000, 0x40004400, 0x40004800): y = 0xC0               # serial: sent, nothing received
        elif 0x40020000 <= b < 0x40022000 and b & 0x3FF == 0x10: y = self.pins.get(b >> 10 & 7, 0xFFFF)
        if y != x:
            u.mem_write(b, struct.pack('<I', y))

    def error(self, u, a, size, _):
        """Error 9, "firmware error": the hot-shoe MCU does not answer. There is none here; any other error is real."""
        number = self.peek(self.h['A_ERROR']) & 15
        if number == 9:
            self.ret(u, a, size, _)
        else:
            self.fault = 'the firmware reports error %d' % number

    def refreshes(self, u, a, size, _):
        """LVGL is about to draw: from its display driver, learn where pictures go out."""
        if self.flush is None:
            driver = self.w(self.w(self.h['A_REFRESHED'] + 4))
            assert self.w(driver) == 172 << 16 | 320, 'not a 320 x 172 display'
            self.flush = self.w(driver + 0x14) & ~1
            u.hook_add(UC_HOOK_CODE, self.flushes, begin=self.flush, end=self.flush)

    def flushes(self, u, a, size, _):
        driver, area, pixels = (u.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        x1, y1, x2, y2 = struct.unpack('<4h', u.mem_read(area, 8))
        n = (x2 - x1 + 1) * (y2 - y1 + 1)
        px = struct.unpack('<%dH' % n, u.mem_read(pixels, 2 * n))
        part = Image.new('RGB', (x2 - x1 + 1, y2 - y1 + 1))
        part.putdata([((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31) for c in px])
        self.frame.paste(part, (x1, y1))
        u.mem_write(self.w(driver + 0xC) + 0x10, b'\0\0\0\0')                  # draw_buf->flushing
        self.ret(u, a, size, _)

    analog = (2500,) * 4                             # a good battery, nothing hot

    def measure(self):
        """The ADC's four channels, put into memory by DMA2 stream 0 over and over."""
        n, port, to = struct.unpack('<3I', self.u.mem_read(0x40026414, 12))
        if port == 0x4001204C and 0x20000000 <= to < 0x20020000:
            self.u.mem_write(to, struct.pack('<%dH' % n, *(self.analog * 16)[:n]))

    def interrupt(self, n):
        u, a = self.u, self.vectors[n]
        if not a:
            return
        save = [u.reg_read(r) for r in REGS]
        u.reg_write(UC_ARM_REG_SP, (save[13] - 0x80) & ~7)
        u.reg_write(UC_ARM_REG_LR, emulate.STOP | 1)
        u.emu_start(a | 1, emulate.STOP, count=400000)
        if u.reg_read(UC_ARM_REG_PC) != emulate.STOP:
            self.fault = 'interrupt %d does not return' % n
        for r, v in zip(REGS, save):
            u.reg_write(r, v)

    def run(self, ticks, until=None, step=9000):
        u = self.u
        for _ in range(ticks):
            try:
                u.emu_start(self.pc, 0, count=step)
            except UcError as e:
                self.fault = self.fault or '%s at %08x' % (e, u.reg_read(UC_ARM_REG_PC))
            if self.fault:
                raise SystemExit('FAULT: ' + self.fault)
            self.pc = u.reg_read(UC_ARM_REG_PC) | 1
            if u.reg_read(UC_ARM_REG_PRIMASK) & 1:
                continue
            self.ticks += 1
            self.measure()
            self.interrupt(15)
            for n, b in TIMERS.items():
                if n in self.irq and self.w(b + 0xC) & 1:
                    u.mem_write(b + 0x10, struct.pack('<I', self.w(b + 0x10) | 1))
                    self.interrupt(16 + n)
            for n in DMA:
                if n in self.irq:
                    self.interrupt(16 + n)
            if until and until():
                return True
        return not until


    # ---- what a hand does

    def wheel(self, clicks):
        """Positive as the firmware's "up". Port H bits 0 and 1 are the wheel's two contacts."""
        for _ in range(abs(clicks)):
            for pins in ((1, 0, 2, 3) if clicks > 0 else (2, 0, 1, 3)):
                self.pins[7] = 0xFFFC | pins
                self.run(12)                                   # no quicker: this chip is much slower than the real one, and busy while it draws
            self.run(60)

    def set(self):
        self.pins[2] = 0xFFFF & ~(1 << 14)
        self.run(450)                                              # the firmware looks about every 300 ticks
        self.pins[2] = 0xFFFF
        self.run(450)

    def menu(self):
        """The MENU key, port C bit 12. The key scan only takes a key that is down alone: the power key (A 0) has to be up."""
        self.pins[0] = self.pins.get(0, 0x40) | 1
        self.run(100)
        self.pins[2] = 0xFFFF & ~(1 << 12)
        self.run(150)
        self.pins[2] = 0xFFFF
        self.run(700)

    def game(self):
        """struct game of patch/bounce.h, as far as it is needed here."""
        b = bytes(self.u.mem_read(self.h['OWN_RAM'] + 0x40, 92))
        return dict(need=b[17], phase=b[42], stage=b[43], shots=b[45], aim=struct.unpack_from('<b', b, 58)[0])

    def finger(self, *path):
        """Put a finger down at the first point, move it over the others, lift it."""
        h, u = self.h, self.u
        read = self.w(self.w(self.w(h['A_FINGER'])) + 4) & ~1       # device -> driver -> read_cb
        left = list(path)

        def answer(u, a, size, _):
            """One point further at every read, as a moving finger is; then nothing."""
            data, down = u.reg_read(UC_ARM_REG_R1), bool(left)
            u.mem_write(data, struct.pack('<hh', *(left.pop(0) if left else path[-1])))
            u.mem_write(data + 0xE, bytes([down, 0]))
            self.ret(u, a, size, _)
        hook = u.hook_add(UC_HOOK_CODE, answer, begin=read, end=read)
        u.ctl_flush_tb()                                           # the emulator has that routine translated already
        self.run(6000, lambda: not left)
        self.run(400)
        u.hook_del(hook)

    def swipe(self, up):
        self.finger(*[(160, y) for y in (range(150, 40, -10) if up else range(40, 150, 10))])

    def settings(self, up):
        """Our settings page up, or down again. LVGL lets about one in twenty of these fingers pass without calling it a
        swipe, on the stock screens too; then a hand does it again."""
        for _ in range(3):
            if self.own()['page'] != up:
                self.swipe(up)
        assert self.own()['page'] == up, 'three swipes, and nothing'

    def awake(self):
        """The flash goes to sleep a minute after the last click of the wheel; a simulated finger does not count."""
        self.wheel(1)
        self.wheel(-1)

    def start(self, mode=1):
        """From power-on to the main screen in a mode (0 TTL, 1 M, 2 Multi); True when it is there."""
        self.run(12000, lambda: self.peek(self.h['A_SCREEN_NO']) == 11)        # "slide right or turn the dial to unlock"
        self.run(200)
        self.poke(self.h['A_FLASH_MODE'], self.peek(self.h['A_FLASH_MODE']) & ~3 | mode)
        for _ in range(8):
            self.wheel(1)
            if self.w(self.h['A_VALUE_BOX']):
                return self.run(3000, lambda: not self.peek(self.h['A_LOCKS']) & 2)   # surplus clicks are ignored for a while
        return False


    def tap(self, x, y):
        self.finger((x, y), (x, y))

    def drag(self, x, y, dx):
        n = abs(dx) // 6
        self.finger(*[(x + dx * i // n, y) for i in range(n + 1)])

    # ---- what the patch knows (patch/ui.c: state)

    def own(self):
        mark, k0, k1, k2, k3, total, sel, page, line, _, _, play = struct.unpack('<I9BxhB', self.u.mem_read(self.h['OWN_RAM'], 17))
        return dict(film=k0 & 31, light=k0 >> 5 & 1, thirds=k0 >> 6 & 1, stop=k1 & 15, sliders=~k1 >> 6 & 1, touch=k1 >> 5 & 1,
                    comp=((k2 & 31) + 1) // 2 if k2 & 1 else -((k2 & 31) // 2), units=k2 >> 5, sum=total, sel=sel, page=page, line=line, play=play, best=k3, power=self.peek(self.h['A_POWER']))


def different(a, b):
    return sum(x != y for x, y in zip(a.getdata(), b.getdata()))
