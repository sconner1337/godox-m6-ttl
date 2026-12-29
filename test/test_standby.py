"""Emulator tests for the 8-second breathing standby LED hook (standby_led) on both L and N builds."""
import io, os, struct, sys, contextlib
from unicorn import *
from unicorn.arm_const import *

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "src")]
import build

MAIN_RUN = 0x0800C000
SYSTICK = 0xE000E010
EXTI_BASE = 0x40013C00
GPIOC_ODR = 0x40020814
IWDG_KR = 0x40003000

TARGETS = {
    "L": dict(hook=0x08021244, stop_loop=0x080210B2, wake_path=0x08021112,
              state=0x20000544, iwdg_ptr=0x20000FF8, flags=0x20000078, in_standby=0x200005F4, cool=0x20000642),
    "N": dict(hook=0x08020E24, stop_loop=0x08020C96, wake_path=0x08020CF6,
              state=0x200004FA, iwdg_ptr=0x20000FB4, flags=0x20000078, in_standby=0x200005AA, cool=0x200005FE),
}

CHECKS = 0
FAILS = 0


def ok(cond, msg):
    global CHECKS, FAILS
    CHECKS += 1
    if not cond:
        FAILS += 1
    print(("  ok  " if cond else "  *** ") + msg)


def run_standby(img, cfg, cnt, exti_imr=0x00027073, exti_pr_init=0,
                inject_at_frame=None, inject_phase="off", inject_pr=0, glitch=False):
    u = Uc(UC_ARCH_ARM, UC_MODE_THUMB | UC_MODE_MCLASS)
    u.mem_map(0x08000000, 0x100000)
    u.mem_map(0x20000000, 0x20000)
    u.mem_map(0x40000000, 0x10000000)
    u.mem_map(0xE0000000, 0x100000)
    u.mem_write(MAIN_RUN, img[:0xA0000])

    state_addr = cfg["state"]
    iwdg_ptr = cfg["iwdg_ptr"]
    u.mem_write(state_addr, bytes(32))
    u.mem_write(state_addr + 14, struct.pack("<H", cnt))
    u.mem_write(iwdg_ptr, struct.pack("<I", IWDG_KR))
    u.mem_write(GPIOC_ODR, struct.pack("<I", 0x0405))          # unrelated GPIOC bits must stay untouched
    old_ctrl, old_load = 0x00000006, 167999                    # ENABLE=0, TICKINT=1, CLKSOURCE=1
    u.mem_write(SYSTICK, struct.pack("<III", old_ctrl, old_load, 0))
    u.mem_write(EXTI_BASE, struct.pack("<I", exti_imr))
    u.mem_write(EXTI_BASE + 0x14, struct.pack("<I", exti_pr_init))

    init_regs = {
        UC_ARM_REG_R4: 0,
        UC_ARM_REG_R5: state_addr,
        UC_ARM_REG_R6: 0xAAAA,
        UC_ARM_REG_R7: iwdg_ptr,
        UC_ARM_REG_R8: cfg["flags"],
        UC_ARM_REG_R9: cfg["in_standby"],
        UC_ARM_REG_R10: GPIOC_ODR,
        UC_ARM_REG_R11: cfg["cool"],
        UC_ARM_REG_SP: 0x2001F000,
        UC_ARM_REG_LR: 0x08001235,
    }
    for r, v in init_regs.items():
        u.reg_write(r, v)
    u.reg_write(UC_ARM_REG_PRIMASK, 1)

    st = dict(
        systick_load=old_load, systick_ctrl=old_ctrl,
        iwdg_kicks=0, phases=[], current_frame=0,
        pc11_ever_on=False, other_bits_corrupted=False,
        systick_bad=False, val_cleared=False,
        isr_ran=False, pc11_was_on_at_inject=False,
    )
    frame_on = [0]
    systick_ready = [False]

    def on_write(uc, access, addr, size, val, _):
        if addr == IWDG_KR and val == 0xAAAA:
            st["iwdg_kicks"] += 1
        elif addr == GPIOC_ODR:
            if (val & ~0x800) != 0x0405:
                st["other_bits_corrupted"] = True
            if val & 0x800:
                st["pc11_ever_on"] = True
        elif addr == SYSTICK + 4:
            st["systick_load"] = val
            if val > 0xFFFFFF:
                st["systick_bad"] = True
        elif addr == SYSTICK + 8:
            if val == 0:
                st["val_cleared"] = True
        elif addr == SYSTICK:
            st["systick_ctrl"] = val
            if val & 1:
                # Must enable with CLKSOURCE=1, TICKINT=0 (val==5) and VAL cleared beforehand
                if val != 5 or not st["val_cleared"] or st["systick_load"] == 0:
                    st["systick_bad"] = True
                st["val_cleared"] = False
                ticks = st["systick_load"] + 1
                odr = struct.unpack("<H", uc.mem_read(GPIOC_ODR, 2))[0]
                is_on = bool(odr & 0x800)
                if inject_at_frame == st["current_frame"] and ((inject_phase == "on" and is_on) or (inject_phase == "off" and not is_on)):
                    # Inject EXTI->PR WHILE SysTick is actively running (mid-ON or mid-OFF phase)
                    st["pc11_was_on_at_inject"] = is_on
                    cur = struct.unpack("<I", uc.mem_read(EXTI_BASE + 0x14, 4))[0]
                    uc.mem_write(EXTI_BASE + 0x14, struct.pack("<I", cur | inject_pr))
                    # Keep COUNTFLAG=0 so only inner EXTI polling can break out of the wait loop!
                    systick_ready[0] = False
                    return
                if is_on:
                    frame_on[0] += ticks
                else:
                    st["phases"].append((frame_on[0], ticks))
                    frame_on[0] = 0
                    st["current_frame"] += 1
                systick_ready[0] = True
            else:
                systick_ready[0] = False

    def on_read(uc, access, addr, size, val, _):
        if addr == SYSTICK and systick_ready[0]:
            systick_ready[0] = False
            uc.mem_write(SYSTICK, struct.pack("<I", st["systick_ctrl"] | 0x10000))

    def on_code(uc, addr, size, _):
        if addr in (cfg["stop_loop"], cfg["wake_path"]):
            uc.emu_stop()
            return
        if uc.reg_read(UC_ARM_REG_PRIMASK) == 0 and not st["isr_ran"]:
            pr = struct.unpack("<I", uc.mem_read(EXTI_BASE + 0x14, 4))[0]
            imr = struct.unpack("<I", uc.mem_read(EXTI_BASE, 4))[0]
            if pr & imr & 0xFFFF:
                st["isr_ran"] = True
                uc.mem_write(EXTI_BASE + 0x14, struct.pack("<I", pr & ~(pr & imr & 0xFFFF)))
                if glitch:
                    uc.mem_write(state_addr, bytes([1]))

    u.hook_add(UC_HOOK_MEM_WRITE, on_write, begin=0x40000000, end=0xE000FFFF)
    u.hook_add(UC_HOOK_MEM_READ, on_read, begin=SYSTICK, end=SYSTICK + 3)
    u.hook_add(UC_HOOK_CODE, on_code)

    u.emu_start(cfg["hook"] | 1, 0, count=5_000_000)
    end_pc = u.reg_read(UC_ARM_REG_PC)
    regs_ok = all(u.reg_read(r) == v for r, v in init_regs.items())
    end_cnt = struct.unpack("<H", u.mem_read(state_addr + 14, 2))[0]
    end_wake_flag = u.mem_read(state_addr, 1)[0]
    end_odr = struct.unpack("<H", u.mem_read(GPIOC_ODR, 2))[0]
    end_ctrl, end_load = struct.unpack("<II", u.mem_read(SYSTICK, 8))
    end_pr = struct.unpack("<I", u.mem_read(EXTI_BASE + 0x14, 4))[0]
    end_primask = u.reg_read(UC_ARM_REG_PRIMASK)
    return dict(
        end_pc=end_pc, regs_ok=regs_ok, end_cnt=end_cnt, end_wake_flag=end_wake_flag,
        end_odr=end_odr, end_ctrl=end_ctrl, end_load=end_load, end_pr=end_pr,
        end_primask=end_primask, old_ctrl=old_ctrl, old_load=old_load, **st,
    )


def test_model(letter):
    with contextlib.redirect_stdout(io.StringIO()):
        _, done, _, _, _ = build.build(letter)
    img = done[:0xA8000]
    cfg = TARGETS[letter]

    # 1. Silent wakes: 1..5, 7, 8, 9, 13, 15
    silent_ok = True
    for c in (1, 2, 3, 4, 5, 7, 8, 9, 13, 15):
        r = run_standby(img, cfg, c)
        if not (r["end_pc"] == cfg["stop_loop"] and not r["pc11_ever_on"]
                and r["end_cnt"] == c and r["regs_ok"] and r["end_odr"] == 0x0405
                and r["end_primask"] == 1 and len(r["phases"]) == 0):
            silent_ok = False
    ok(silent_ok, f"{letter}: silent wakes (1..5,7..9,13,15) skip LED and return to STOP with all regs intact")

    # 2. Full breathe wake (cnt = 6, 28798)
    r = run_standby(img, cfg, 6)
    ok(r["end_pc"] == cfg["stop_loop"] and r["regs_ok"] and r["end_primask"] == 1 and not r["systick_bad"],
       f"{letter}: breathe wake (cnt=6) completes cleanly back to STOP with valid SysTick & regs intact")
    ok(len(r["phases"]) == 2048 and all(on + off == 16384 for on, off in r["phases"]),
       f"{letter}: exact 2048 frames x 16384 ticks ({len(r['phases'])} frames = 2.097 s at 16 MHz HSI)")
    ons = [on for on, _ in r["phases"]]
    rising = all(ons[i] <= ons[i + 1] for i in range(1023))
    falling = all(ons[i] >= ons[i + 1] for i in range(1024, 2047))
    symmetric = all(ons[i] == ons[2047 - i] for i in range(1024))
    ok(rising and falling and symmetric and ons[0] == 0 and ons[1023] == 1020 * 16 and ons[-1] == 0,
       f"{letter}: smoothstep gamma curve rises 0 -> {ons[1023]}/16384 ({ons[1023]/163.84:.1f}%) -> 0 symmetrically")
    ok(r["end_odr"] == 0x0405 and not r["other_bits_corrupted"],
       f"{letter}: PC11 OFF at exit and other GPIOC bits untouched (ODR=0x{r['end_odr']:04x})")
    ok(r["end_ctrl"] == r["old_ctrl"] and r["end_load"] == r["old_load"],
       f"{letter}: SysTick CTRL/LOAD restored (0x{r['end_ctrl']:x}, {r['end_load']})")
    ok(r["iwdg_kicks"] == 9 and r["end_cnt"] == 8,
       f"{letter}: IWDG kicked {r['iwdg_kicks']}x and standby counter advanced 6 -> {r['end_cnt']}")

    r_end = run_standby(img, cfg, 28798)
    ok(r_end["end_pc"] == cfg["stop_loop"] and r_end["end_cnt"] == 28800,
       f"{letter}: final breathe before 8 h auto-off advances 28798 -> {r_end['end_cnt']}")

    # 3. Masked EXTI bit and RTC Alarm line 17 (0x20000) must NOT abort breathe
    r_mask = run_standby(img, cfg, 6, exti_imr=0x00021001, exti_pr_init=0x00020004)
    ok(r_mask["end_pc"] == cfg["stop_loop"] and len(r_mask["phases"]) == 2048 and not r_mask["isr_ran"],
       f"{letter}: masked EXTI bit & RTC line 17 do not falsely abort breathe")

    # 4. Mid-ON-phase EXTI wake (frame 1023, PC11 actively HIGH & SysTick running!) -> instant inner-loop abort
    r_on = run_standby(img, cfg, 6, exti_imr=0x00022001, inject_at_frame=1023, inject_phase="on", inject_pr=0x2000)
    ok(r_on["end_pc"] == cfg["wake_path"] and r_on["pc11_was_on_at_inject"] and len(r_on["phases"]) == 1023
       and r_on["isr_ran"] and r_on["end_pr"] == 0 and r_on["end_wake_flag"] == 0 and r_on["end_cnt"] == 6
       and r_on["end_odr"] == 0x0405 and r_on["end_ctrl"] == r_on["old_ctrl"] and r_on["end_load"] == r_on["old_load"]
       and r_on["regs_ok"] and r_on["end_primask"] == 1,
       f"{letter}: mid-ON-phase EXTI wake (PC11 active) aborts inside SysTick wait, clears PC11, jumps to wake_path")

    # 5. Final frame (frame 2047) EXTI wake -> must NOT be dropped into STOP mode
    r_last = run_standby(img, cfg, 6, exti_imr=0x00021001, inject_at_frame=2047, inject_phase="off", inject_pr=0x1000)
    ok(r_last["end_pc"] == cfg["wake_path"] and len(r_last["phases"]) == 2047 and r_last["isr_ran"]
       and r_last["end_pr"] == 0 and r_last["end_wake_flag"] == 0 and r_last["end_cnt"] == 6
       and r_last["end_odr"] == 0x0405 and r_last["end_ctrl"] == r_last["old_ctrl"] and r_last["end_load"] == r_last["old_load"]
       and r_last["regs_ok"] and r_last["end_primask"] == 1,
       f"{letter}: frame-2047 EXTI wake caught immediately (no end-of-breathe blind spot)")

    # 6. Spurious PA5/PC13/PC4 glitch mid-ON-phase (ISR sets [r5,#0]=1) -> aborts, clears flag, restores SysTick, returns to STOP
    r_gl = run_standby(img, cfg, 6, exti_imr=0x00020020, inject_at_frame=500, inject_phase="on", inject_pr=0x0020, glitch=True)
    ok(r_gl["end_pc"] == cfg["stop_loop"] and r_gl["pc11_was_on_at_inject"] and len(r_gl["phases"]) == 500
       and r_gl["isr_ran"] and r_gl["end_pr"] == 0 and r_gl["end_wake_flag"] == 0 and r_gl["end_cnt"] == 6
       and r_gl["end_odr"] == 0x0405 and r_gl["end_ctrl"] == r_gl["old_ctrl"] and r_gl["end_load"] == r_gl["old_load"]
       and r_gl["regs_ok"] and r_gl["end_primask"] == 1,
       f"{letter}: spurious PA5/PC13/PC4 glitch mid-ON-phase restores SysTick, clears flag, returns cleanly to STOP")


if __name__ == "__main__":
    letters = [a for a in sys.argv[1:] if a in TARGETS] or ["L", "N"]
    for letter in letters:
        test_model(letter)
    print(f"standby: {CHECKS - FAILS}/{CHECKS} ok, " + ("ALL PASS" if not FAILS else f"FAILED: {FAILS}"))
    sys.exit(bool(FAILS))
