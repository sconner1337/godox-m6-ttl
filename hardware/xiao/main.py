# Answers the Leica M6 TTL in place of the flash. Seeed XIAO RP2040, MicroPython.
# D9  (GPIO4) <- 10k <- C green (clock from the camera), input only
# D10 (GPIO3) <- 1k  <- B blue (data), pulled up to 3V3 by 10k. Only ever pulled low or let go, never driven high.
# D8  (GPIO2) <- 10k <- X red, input without pull (the flash holds X high): counts shots (X goes low when the shutter fires).
# USB serial commands: "a 5AE0001E4081" sets the answer (applied between reads), "off" stops answering, "on" starts,
# "s" shows the state. "x 1AE0001E4081" = switch to that answer right after the next shot.
# Voltage recorder: D0 (GPIO26) <- 10k <- C green, D1 (GPIO27) <- 10k <- A yellow. The ADC samples them in turn,
# 500 000 samples a second in all (each wire every 4 us, 8 bits, 0-3.3 V), into a 32 KB ring: 15 ms before X falls
# and 50 ms after (X stays low 48 ms; the camera is quiet on C for at least 79 ms after X). "r" arms it, "w" prints the last recording ("wave xoff end load over HEX") and arms again,
# "f" fakes a shot for it (testing). "l up" / "l down" / "l off": for the 50 ms after X, D9 pulls green up to 3V3 or
# down to ground through its 10k (a load on C), then lets go again. "alow on": D1 holds yellow (A) low through its 10k
# all the time, like the stock Godox did (no yellow voltage then); "alow off": D1 measures again.
# "apull down" / "apull up" / "apull off": the RP2040's weak pad pull (about 50k) on D1, so yellow gets a light load
# while D1 still measures it. "cpull down|up|off": the same weak pad pull on D9 (green), kept on all the time (default down).
# "v": freezes the recorder, prints min / mean / max of green and yellow over the last 65 ms, then re-arms.
# "x off" cancels an answer queued with "x". Status shows the answer in use and the queued one separately.
# Wake-up experiments (the camera's wake: C high ~6 ms, then it READS first (Q0), sends (W0), reads (Q1), then polls):
#   "seq Q0HEX Q1HEX": on each wake answer Q0 to the first read and Q1 from then on; Q0 "off" = stay silent for 45 ms after
#   the wake pulse, then answer Q1. "seq off" ends it. "wack US": pull B low for US microseconds right after the wake pulse ends.
#   "bx US": pull B low for US microseconds as soon as X falls (open drain, in hardware: PIO state machine 1, about 1 us after X). 0 = off.
# Code sweep (tools/code_sweep.ps1): "cs 40414244..." answers with the first of these as reply byte 1 (rest E0 00 1E 40 81) and moves on to
#   the next one after every shot, without the PC. After each shot it looks at green while X is low and prints
#   "cs shot N idx I code HH reads R green PEAK_V first MS result": ok (next code), few (camera has not read this code since it woke: again),
#   missed (no real X pulse seen, or another reply was in use: again), MOVED (green rose above 0.13 V: stays on this code, whatever the next shots show, until "cs next"). "cs off" ends it.
#   "cs6 5AC0001E4081 5AD0..." (no spaces) does the same with whole 6-byte replies.
# Light trigger (Godox straight on the camera, nothing on the wires): "lt 20" = record when the LED on D1 passes 20/255 of 3.3 V; X is ignored.
#   Time 0 of the recording is then the start of the light. "lt off" = X triggers again.
import sys, time, select, rp2, micropython
from machine import Pin, mem32

B, C, X = 3, 4, 2
PIO0_IRQ = 0x50200030
ADC_CS, ADC_FCS, ADC_FIFO, ADC_DIV = 0x4004C000, 0x4004C008, 0x4004C00C, 0x4004C010
OUT_SET, OUT_CLR, OE_SET, OE_CLR = 0xD0000014, 0xD0000018, 0xD0000024, 0xD0000028
DMA_ABORT, RING = 0x50000444, 32768
AFTER_FALL, AFTER_RISE = 54, 12                                 # ms recorded after X falls / after X rises (X is low 47.7 ms)
PAD_A = 0x4001C004 + 4 * 27                                      # pad control of GPIO27 (D1): bit 3 pull-up, bit 2 pull-down
PAD_C = 0x4001C004 + 4 * 4                                       # pad control of GPIO4 (D9, green)
PULLS = {"off": 0, "down": 4, "up": 8}
XCTRL = 0x40014000 + 8 * 2 + 4                                    # GPIO2 (X) control: bits 16-17 override its input
SM0_INSTR, SET_B_LOW, SET_B_FREE = 0x502000D8, 0xE081, 0xE080     # PIO0 SM0: "set pindirs, 1/0" on B (its output level is 0)
def pull_name(reg): return {0: "off", 4: "down", 8: "up", 12: "both"}[mem32[reg] & 12]

# 4 MHz: one step is 0.25 us. A C pulse of 75-130 us means "flash, answer"; the first bit goes out when it ends,
# the next ones on the 2nd, 3rd... rising clock edge. The camera reads them on the falling edges.
@rp2.asm_pio(out_init=rp2.PIO.IN_LOW, set_init=rp2.PIO.IN_LOW, out_shiftdir=rp2.PIO.SHIFT_RIGHT,
             autopull=True, pull_thresh=32, fifo_join=rp2.PIO.JOIN_TX)
def answer():
    wrap_target()
    out(y, 32)
    label("idle")
    wait(0, pin, 0)
    wait(1, pin, 0)
    set(x, 24)
    label("t1")
    jmp(pin, "h1")
    jmp("idle")
    label("h1")
    jmp(x_dec, "t1")[9]
    set(x, 17)
    label("t2")
    jmp(pin, "h2")
    jmp("go")
    label("h2")
    jmp(x_dec, "t2")[9]
    jmp("idle")
    label("go")
    out(pindirs, 1)
    irq(0)
    wait(1, pin, 0)
    label("bit")
    wait(0, pin, 0)
    wait(1, pin, 0)
    out(pindirs, 1)
    jmp(y_dec, "bit")
    wait(0, pin, 0)
    set(pindirs, 0)
    out(null, 16)
    irq(1)
    wrap()

# Like a flash that has just lit: B low from X falling, for y microseconds (1 MHz). X must go high again before the next one.
@rp2.asm_pio(set_init=rp2.PIO.IN_LOW)
def bpulse():
    wrap_target()
    label("r")
    set(x, 31)                                                   # armed only after X has been high for about 1 ms (no second pulse on a bounce)
    label("h")
    jmp(pin, "ok")
    jmp("r")
    label("ok")
    jmp(x_dec, "h")[31]
    wait(0, gpio, 2)
    set(pindirs, 1)
    mov(x, y)
    label("d")
    jmp(x_dec, "d")
    set(pindirs, 0)
    wrap()

def words(ans):
    v = 0
    for i, b in enumerate(ans): v |= (b ^ 0xFF) << (8 * i)      # 1 = pull low
    return 46, v & 0xFFFFFFFF, v >> 32

@micropython.viper
def peak(buf, start: int, n: int, thr: int) -> int:             # highest green sample, and (index + 1) of the first above thr, in bits 8 up
    p = ptr8(buf); m = 0; f = 0; i = 0
    while i < n:
        v = p[(start + i) & 32767]
        if v > m: m = v
        if v > thr and f == 0: f = i + 1
        i += 2
    return m | (f << 8)

@micropython.viper
def lit(buf, start: int, n: int, thr: int) -> int:              # (index + 1) of the first LED sample (odd places) above thr, 0 = dark
    p = ptr8(buf); i = 0
    while i < n:
        k = (start + i) & 32767
        if (k & 1) and p[k] > thr: return i + 1
        i += 1
    return 0

class Scope:
    def __init__(s):
        import machine, uctypes
        machine.ADC(26); machine.ADC(27)                         # makes D0 and D1 analog inputs, no pulls
        s.raw = bytearray(2 * RING); a = uctypes.addressof(s.raw); s.base = (a + RING - 1) & ~(RING - 1)
        s.buf = memoryview(s.raw)[s.base - a:s.base - a + RING]  # aligned, so the DMA can wrap round inside it
        s.dma = rp2.DMA(); s.ch = s.dma.channel; s.wa = 0x50000004 + 0x40 * s.ch
        s.st = [0, -1, 0, 0, 0, -1, 0]                           # state (0 off 1 armed 2 shot 3 done), X-fall offset, ticks, end offset, overflow, X-rise offset, ms to record
        s.lt = [0, 0, 0]                                          # light trigger: threshold (0 = off), place looked at last, bursts seen
        s.load = [0]                                             # 0 off, 1 pull green up, 2 pull it down
        s.ctrl = s.dma.pack_ctrl(size=0, inc_read=False, inc_write=True, ring_size=15, ring_sel=True, treq_sel=36)
    def halt(s):                                                 # also lets go of green if a load was driving it
        mem32[OE_CLR] = 1 << C; mem32[ADC_CS] = 1; mem32[DMA_ABORT] = 1 << s.ch
        while mem32[DMA_ABORT] & (1 << s.ch): pass
    def arm(s):
        s.halt(); time.sleep_us(20)
        mem32[ADC_FCS] = 1 | 2 | 8 | (1 << 24)                   # FIFO on, 8-bit samples, DMA requests
        while not mem32[ADC_FCS] & 0x100: mem32[ADC_FIFO]
        mem32[ADC_FCS] = 1 | 2 | 8 | (1 << 24) | 0xC00; mem32[ADC_DIV] = 0
        s.dma.config(read=ADC_FIFO, write=s.base, count=0x7FFFFFFF, ctrl=s.ctrl, trigger=True)
        mem32[ADC_CS] = 1 | 8 | (3 << 16)                        # free running, AIN0 (green) then AIN1 (yellow) in turn
        s.st[0] = 1; s.lt[1] = 0
    def look(s):                                                 # light trigger, called all the time from the main loop
        now = (mem32[s.wa] - s.base) & 32766; n = (now - s.lt[1]) & 32767; k = lit(s.buf, s.lt[1], n, s.lt[0])
        if k: s.st[1] = (s.lt[1] + k - 1) & 32766; s.st[5] = -1; s.st[6] = 40; s.st[2] = time.ticks_ms(); s.st[0] = 2; s.lt[2] += 1
        s.lt[1] = now
    def trig(s, fell=1):                                         # called from the X interrupt on both edges: no allocation here
        if s.st[0] == 2 and not fell and s.st[5] < 0: s.st[5] = mem32[s.wa] - s.base; return   # rise after a seen fall
        if s.st[0] != 1: return
        if fell: s.st[1] = mem32[s.wa] - s.base; s.st[5] = -1; s.st[6] = AFTER_FALL
        else: s.st[1] = -1; s.st[5] = mem32[s.wa] - s.base; s.st[6] = AFTER_RISE                # the fall was missed
        s.st[2] = time.ticks_ms(); s.st[0] = 2
        if s.load[0] == 1: mem32[OUT_SET] = 1 << C; mem32[OE_SET] = 1 << C
        elif s.load[0] == 2: mem32[OUT_CLR] = 1 << C; mem32[OE_SET] = 1 << C
    def poll(s):
        if s.st[0] == 2 and time.ticks_diff(time.ticks_ms(), s.st[2]) >= s.st[6]:
            s.halt()
            s.st[3] = mem32[s.wa] - s.base; s.st[4] = (mem32[ADC_FCS] >> 11) & 1; s.st[0] = 3
    def volts(s):                                                # works in any state; leaves the recorder armed
        if s.st[0] != 1: s.arm(); time.sleep_ms(70)
        s.halt(); out = []
        for k in (0, 1):
            lo, hi, t = 255, 0, 0
            for i in range(k, RING, 2):
                v = s.buf[i]; t += v
                if v < lo: lo = v
                if v > hi: hi = v
            out.append("%.3f %.3f %.3f" % (lo * 3.3 / 255, t * 3.3 / 255 / (RING // 2), hi * 3.3 / 255))
        s.arm(); return "volts green %s yellow %s (min mean max)" % (out[0], out[1])
    def dump(s):
        import binascii
        if s.st[0] != 3: print("wave none", s.st[0]); return
        sys.stdout.write("wave %d %d %d %d %s %s %d " % (s.st[1], s.st[3], s.load[0], s.st[4], pull_name(PAD_C), pull_name(PAD_A), s.st[5]))
        for i in range(0, RING, 512): sys.stdout.write(binascii.hexlify(s.buf[i:i + 512]).decode())
        print(); s.arm()

def main():
    led = Pin(16, Pin.OUT, value=1)                              # green, lights when low
    Pin(B, Pin.IN, pull=None); Pin(C, Pin.IN, Pin.PULL_DOWN)
    sc = Scope(); sc.arm()
    shots = [0, 0, 0, 0, 0]                                      # count, ticks_ms of the last one, new shot, falls seen, rises seen
    bsm = [None]                                                 # state machine 1 while bx is on
    bx = [0, 0, 0]                                               # B pulse at X: length us, start ticks_us, active
    xp = Pin(X, Pin.IN, pull=None)                               # no pull-up: through 10k it lifted X-low to ~0.7 V, on the edge of "low"
    xlast = [0]                                                  # ticks_ms of the last X edge
    def shot(p):
        if sc.lt[0]: return                                      # light trigger on: the wires may hang free
        # X can bounce at its start: the first edge after 100 ms of quiet is X falling
        t = time.ticks_ms(); fell = 1 if time.ticks_diff(t, xlast[0]) > 100 else (0 if p.value() else 1)
        xlast[0] = t
        if fell:
            shots[3] += 1
        else: shots[4] += 1
        sc.trig(fell)
        if time.ticks_diff(t, shots[1]) > 200 or not shots[0]: shots[0] += 1; shots[1] = t; shots[2] = 1
    xp.irq(shot, Pin.IRQ_FALLING | Pin.IRQ_RISING, hard=True)
    seq = [None, None, 0, 0, 0]                                  # Q0 (b"" = silent), Q1, state 0 off/1 armed/2 Q0 out/3 silent, silent-until ms, wakes seen
    wake = [None, 0, 0, 0]                                       # C high since (ticks_us), this high is a wake, wack us
    cs = [None, 0, 0, 0, 0, 0]                                   # codes, index, complete reads of this code, shots, 1 = stay on this code, 1 = whole replies
    REST = bytes.fromhex("E0001E4081")
    ans = bytes.fromhex("5AE0001E4081"); alow = 0; sm = None; sent = broken = 0; t0 = None; line = ""; pending = None; after = [None]
    def stop():
        if sm: sm.active(0); sm.exec("set(pindirs, 0)")
        if not bsm[0]: Pin(B, Pin.IN, pull=None)                 # with bx on, B must stay connected to the PIO
    def start():
        m = rp2.StateMachine(0, answer, freq=4_000_000, out_base=Pin(B), set_base=Pin(B), in_base=Pin(C), jmp_pin=Pin(C))
        mem32[PIO0_IRQ] = 3; m.restart(); m.active(1)
        for w in words(ans): m.put(w)
        return m
    sm = start(); poll = select.poll(); poll.register(sys.stdin, select.POLLIN)
    print("ready, answer", ans.hex())
    while True:
        f = mem32[PIO0_IRQ] & 3
        if f & 1 and t0 is None: t0 = time.ticks_ms(); led(0)
        if f & 2:
            mem32[PIO0_IRQ] = 3; t0 = None; sent += 1; cs[2] += 1; led(1)
            if seq[2] == 2: pending = seq[1]; seq[2] = 1                # Q0 done: Q1 from the next read on
            for w in words(ans): sm.put(w)
        elif t0 is not None and time.ticks_diff(time.ticks_ms(), t0) > 20:   # clock stopped half way: let go and start again
            stop(); t0 = None; broken += 1; led(1); sm = start()
        if sc.lt[0] and sc.st[0] == 1: sc.look()
        sc.poll()
        if cs[0] and sc.st[0] == 3:                              # a shot has been recorded: 0 to 46 ms after X fell, green = even samples
            cs[3] += 1; ix = cs[1]; rd = cs[2]; low = ((sc.st[5] - sc.st[1]) & 32767) * 0.002 if sc.st[1] >= 0 and sc.st[5] >= 0 else 0; code = cs[0][cs[1]]; code = code.hex() if len(cs[0][0]) == 6 and cs[5] else "%02X" % code[0]; v = 0
            if sc.st[1] >= 0: v = peak(sc.buf, (sc.st[1] - 100) & 32766, 24500, 10)   # -0.2 to +48.8 ms around X
            res = "missed" if low < 20 or sc.st[4] or ans != cs[0][ix] else "MOVED" if v >> 8 else "few" if rd < 1 else "ok"   # X low < 20 ms: a glitch, not a shot
            if res == "MOVED": cs[4] = 1
            if res == "ok" and not cs[4]:
                cs[1] += 1
                if cs[1] < len(cs[0]): pending = cs[0][cs[1]]
            print("cs shot %d idx %d code %s reads %d green %.3f first %.3f %s" % (cs[3], ix, code, rd, (v & 255) * 3.3 / 255, ((v >> 8) - 101) * 0.002 if v >> 8 else -99, res))
            if cs[1] >= len(cs[0]): cs[0] = None; pending = b"\x5a" + REST; print("cs done")
            sc.arm()
        if t0 is None:                                           # watch for the wake pulse (C high > 3 ms)
            if Pin(C).value():
                if wake[0] is None: wake[0] = time.ticks_us()
                elif not wake[1] and time.ticks_diff(time.ticks_us(), wake[0]) > 3000 and time.ticks_diff(time.ticks_ms(), wake[3]) > 1000:   # not the 20 ms highs bright light makes just after a wake
                    wake[1] = 1; seq[4] += 1; wake[3] = time.ticks_ms(); cs[2] = 0   # reads count from the last wake-up
                    if seq[2]:
                        if seq[0]: ans = seq[0]; pending = None; stop(); sm = start(); seq[2] = 2
                        else: stop(); sm = None; seq[2] = 3; seq[3] = time.ticks_add(time.ticks_ms(), 45)
            else:
                if wake[1] and wake[2] and sm:                   # wake pulse just ended: optional B pulse
                    mem32[SM0_INSTR] = SET_B_LOW; time.sleep_us(wake[2]); mem32[SM0_INSTR] = SET_B_FREE
                wake[0] = None; wake[1] = 0
        if seq[2] == 3 and time.ticks_diff(time.ticks_ms(), seq[3]) >= 0:
            ans = seq[1]; sm = start(); seq[2] = 1
        if shots[2]:                                             # a shot happened: use the answer queued with "x"
            shots[2] = 0
            if after[0]: pending, after[0] = after[0], None
        if pending and t0 is None and Pin(C).value() == 0:       # change the answer only between reads, never inside a C pulse
            ans, pending = pending, None; stop(); sm = start(); cs[2] = 0
        if bx[1] and t0 is None and Pin(C).value() == 0:
            bx[1] = 0
            if bsm[0]: bsm[0].active(0); bsm[0].exec("set(pindirs, 0)"); bsm[0] = None
            if bx[0]:
                b1 = rp2.StateMachine(1, bpulse, freq=1_000_000, set_base=Pin(B), jmp_pin=Pin(X)); b1.put(bx[0]); b1.exec("pull()"); b1.exec("mov(y, osr)"); b1.active(1); bsm[0] = b1
        if poll.poll(0):
            ch = sys.stdin.read(1)
            if ch not in "\r\n": line += ch; continue
            cmd, line = line.strip(), ""
            if not cmd: continue
            try:
                if cmd.startswith("a "):
                    n = bytes.fromhex(cmd[2:].replace(" ", ""))
                    if len(n) != 6: raise ValueError("need 6 bytes")
                    if sm: pending = n
                    else: ans = n
                elif cmd == "x off": after[0] = None
                elif cmd.startswith("x "):
                    n = bytes.fromhex(cmd[2:].replace(" ", ""))
                    if len(n) != 6: raise ValueError("need 6 bytes")
                    after[0] = n
                elif cmd == "off": stop(); sm = None; t0 = None; pending = None; mem32[PIO0_IRQ] = 3
                elif cmd == "on" and sm is None: sm = start()
                elif cmd == "r": sc.arm()
                elif cmd.startswith("lt "): sc.lt[0] = 0 if cmd[3:].strip() == "off" else max(1, min(254, int(cmd[3:]))); sc.lt[2] = 0; sc.arm()
                elif cmd.startswith("seq "):
                    a = cmd[4:].split()
                    if len(a) == 1 and a[0] == "off": seq[2] = 0
                    else:
                        q0 = b"" if a[0] == "off" else bytes.fromhex(a[0]); q1 = bytes.fromhex(a[1])
                        if len(q1) != 6 or len(q0) not in (0, 6): raise ValueError("need 6 bytes")
                        seq[0], seq[1], seq[2] = q0, q1, 1
                        if sm is None: sm = start()
                elif cmd.startswith("wack "): wake[2] = int(cmd[5:])
                elif cmd.startswith("bx "):
                    bx[0] = int(cmd[3:]); bx[1] = 1               # applied in the main loop, between messages
                elif cmd == "blow on": stop(); sm = None; t0 = None; pending = None; mem32[PIO0_IRQ] = 3; Pin(B, Pin.OUT, value=0)     # hold blue low all the time (no replies)
                elif cmd == "blow off":
                    Pin(B, Pin.IN, pull=None)
                    if sm is None: sm = start()
                elif cmd == "cs off": cs[0] = None; pending = b"\x5a" + REST
                elif cmd.startswith("cs reads "): cs[2] = int(cmd[9:])   # self-test only: pretend the camera read this code
                elif cmd == "cs next":
                    cs[4] = 0
                    if cs[0] and cs[1] + 1 < len(cs[0]): cs[1] += 1; pending = cs[0][cs[1]]
                    elif cs[0]: cs[0] = None; pending = b"\x5a" + REST; print("cs done")
                elif cmd.startswith("cs ") or cmd.startswith("cs6 "):
                    n = bytes.fromhex(cmd.split(" ")[1]); cs[5] = 1 if cmd[2] == "6" else 0
                    if not n or (cs[5] and len(n) % 6): raise ValueError("cs: bad code list")
                    n = [n[i:i + 6] for i in range(0, len(n), 6)] if cs[5] else [bytes([i]) + REST for i in n]
                    cs[0] = n; cs[1] = 0; cs[3] = 0; cs[4] = 0; pending = n[0]; after[0] = None; sc.arm()
                    if sm is None: sm = start()
                elif cmd == "f": sc.trig(); sc.st[5] = (sc.st[1] + 23800) & 32767      # a faked shot, X "low" 47.6 ms
                elif cmd == "fx":                                # self-test: run the whole X-falls routine, then watch B
                    a = []; inb = lambda: mem32[0xD0000004] >> B & 1
                    mem32[XCTRL] = mem32[XCTRL] & ~0x30000 | 0x20000; time.sleep_us(20); a0 = inb()   # force the X input low inside the chip
                    for ms in (5, 15, 20): time.sleep_ms(ms); a.append(inb())
                    mem32[XCTRL] = mem32[XCTRL] & ~0x30000; a = [a0] + a
                    print("fx B at 0.02, 5, 20, 40 ms:", a); continue
                elif cmd == "w": sc.dump(); continue
                elif cmd.startswith("l "): sc.load[0] = ("off", "up", "down").index(cmd[2:].strip())
                elif cmd == "alow on": mem32[PAD_A] &= ~12; Pin(27, Pin.OUT, value=0); alow = 1
                elif cmd == "alow off":
                    import machine; machine.ADC(27); mem32[PAD_A] &= ~12; alow = 0
                elif cmd.startswith("apull "):
                    if alow: raise ValueError("alow is on: send alow off first")
                    mem32[PAD_A] = (mem32[PAD_A] & ~12) | PULLS[cmd[6:].strip()]
                elif cmd.startswith("cpull "):
                    mem32[PAD_C] = (mem32[PAD_C] & ~12) | PULLS[cmd[6:].strip()]
                elif cmd == "v": print(sc.volts()); continue
                print("state", "on" if sm else "off", "answer", ans.hex(), "queued", (pending or after[0] or b"").hex() or "-", "sent", sent, "broken", broken, "shots", shots[0], "green", Pin(C).value(), "blue", Pin(B).value(),
                      "wave", ("off", "armed", "shot", "done")[sc.st[0]], "load", ("off", "up", "down")[sc.load[0]], "alow", alow, "apull", pull_name(PAD_A), "cpull", pull_name(PAD_C), "xedges", shots[3], shots[4],
                      "seq", seq[2], "wakes", seq[4], "bx", bx[0], "wack", wake[2], "cs", cs[1] if cs[0] else "-", "light", sc.lt[0], sc.lt[2])
            except Exception as e: print("error", e)

if __name__ == "__main__": main()
