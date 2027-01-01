"""The whole main chip in the emulator, with a finger that comes in below our touch code (at Godox's own read routine 0x0804F848)."""
import os,sys,io,contextlib,struct
HERE=os.path.dirname(os.path.abspath(__file__)); R=os.path.dirname(os.path.dirname(HERE)); sys.dont_write_bytecode=True
keep=sys.argv; sys.argv=sys.argv[:1]; sys.path[:0]=[HERE]
import boot,model as build; from patched import L as bl
from unicorn import *; from unicorn.arm_const import *
sys.argv=keep; H,_=build.header('iT30ProL_V1.01'); PAGE=open(os.path.join(HERE,'english-L.page'),'rb').read(); OWN=0x2001FC00; MODE,COMP,POWER=0x20000584,0x200005AB,0x20000590; M6,M7,CLE=0x364D5F4E,0x374D5F4E,0x454C435F; HAS_M7=True
with contextlib.redirect_stdout(io.StringIO()): STOCK,NEW,_,SA,SM=bl.build()
class Flash(boot.Booted):
    def __init__(s,img,page=PAGE,junk=None):
        super().__init__(img,H,page); s.u.mem_write(bl.FONT_AT,img[bl.FONT_AT-bl.MAIN_RUN:bl.FREE_END-bl.MAIN_RUN])
        if junk is not None: s.u.mem_write(0x2001F438,bytes([junk])*(0x2001FFF0-0x2001F438))
    def finger(s,*path,then=None):                                     # then: what happens while the finger stays at the last point
        left=list(path); st={'hold':then is not None}
        def answer(u,a,size,_):
            d=u.reg_read(UC_ARM_REG_R1); down=bool(left) or st['hold']; u.mem_write(d,struct.pack('<hh',*(left.pop(0) if left else path[-1]))); u.mem_write(d+0xE,bytes([down,0])); s.ret(u,a,size,_)
        k=s.u.hook_add(UC_HOOK_CODE,answer,begin=0x0804F848,end=0x0804F848); s.u.ctl_flush_tb(); s.run(6000,lambda:not left)
        if then: then(); st['hold']=False
        s.run(400); s.u.hook_del(k); s.u.ctl_flush_tb()
    def go(s,mode=0,picked=None):
        s.start(mode); s.run(600)
        if picked:
            s.menu(); s.mode()
            if HAS_M7 and picked in (M7,CLE): s.again(); s.mode()
            if picked==CLE: s.again(); s.mode()
            s.menu(); s.run(500)
        return s
    def mode(s): s.awake(); s.tap(240,125); s.run(400)
    def again(s): s.menu(); s.run(300); s.menu(); s.run(300)
    def shoe(s,flag=0xA5,iso=32): s.poke(0x20000E8A,iso); s.poke(0x20000E8B,flag); s.run(300)
    def ok(s,p): return 0x10000000<=p<0x10010000 and not p&3
    def text(s,o):                                                      # None also while LVGL is swapping the text: for a moment the label has none (pointer 0)
        p=s.w(o+0x24) if s.ok(o) else 0; return bytes(s.u.mem_read(p,40)).split(b'\0')[0].decode('utf-8') if p else None
    def on(s,o): return s.ok(o) and not s.w(o+0x1C)&1
    def mine(s,i): return s.w(OWN+12+4*i)                               # own_t from `paper` on: 0 paper 1 iso 2-5 num 6-9 sub 10-12 div 13 title 14 big 15 frac 16 scale 17 mark 18 lo 19 hi 20 bar 21 note 22 reach
    def t(s,i): o=s.mine(i); return s.text(o) if s.on(o) else None
    def xy(s,o): return struct.unpack('<4h',s.u.mem_read(o+0x14,8))
    def title(s): return s.t(13) if s.on(s.mine(13)) else s.text(s.w(0x20000718))
    def button(s): b=s.w(0x200012D4); o=s.w(b+0x10); return s.text(o) if s.on(o) else s.text(b)
    def shut(s): return s.xy(s.w(0x2000123C))[3]<0
    def state(s): return dict(comp=s.peek(COMP),power=s.peek(POWER),mode=s.peek(MODE),times=s.peek(0x2000056E),hz=s.peek(0x2000056F),sel=s.peek(0x200005A5)%5//3,mpower=s.peek(0x2000059C),picked=s.w(OWN),screen=s.peek(H['A_SCREEN_NO']),wireless=s.peek(0x200003D8),shut=s.shut())
    def slots(s): p=bytes(s.page()); return [p[i:i+80] for i in range(0,2000,80) if p[i]==0x5A]
    def picked(s): return {M6:'M6',M7:'M7',CLE:'CLE'}.get(s.w(OWN),'-')
def until(b,good,ticks=3000):                                      # the emulator redraws far slower than the flash: wait for the picture, then see that it stays
    for _ in range(ticks//60):
        if good(): break
        b.run(60)
    b.run(150); return good()
def same(a,b): return not boot.different(a,b)
