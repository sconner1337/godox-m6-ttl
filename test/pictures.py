"""Pictures of the finished firmware in the emulator: python test/pictures.py -> docs/img/screens-all.png (about a minute). For the Leica version."""
import os,sys,subprocess
HERE=os.path.dirname(os.path.abspath(__file__)); R=os.path.dirname(HERE); import tempfile; T=os.path.join(tempfile.gettempdir(),'film-ttl-screens'); os.makedirs(T,exist_ok=True)
J={'m6':0,'cle':0,'ttl':0,'m':1,'multi':2,'panel':0}
if len(sys.argv)<2:
    ps=[subprocess.Popen([sys.executable,'-B',os.path.abspath(__file__),k]) for k in J]; [p.wait() for p in ps]
    from PIL import Image,ImageDraw,ImageFont
    fs=sorted(f for f in os.listdir(T) if f.startswith('v-') and f.endswith('.png')); f=ImageFont.truetype(os.path.join(R,'src','shared','font','Blinker-Regular.ttf'),20); W=4; o=Image.new('RGB',(W*500+20,(len(fs)+W-1)//W*300+10),'#e4e2dc'); d=ImageDraw.Draw(o)
    for i,n in enumerate(fs): x,y=i%W*500+14,i//W*300+10; o.paste(Image.open(os.path.join(T,n)).resize((480,258),Image.NEAREST),(x,y)); d.text((x,y+260),n[6:-4],font=f,fill='#222')
    o.save(os.path.join(R,'docs','img','screens-all.png')); print(len(fs),'screens'); sys.exit()
k=sys.argv[1]; sys.argv=sys.argv[:1]
sys.path.insert(0,HERE); import flash_emu as fe; H=fe.H; b=fe.Flash(fe.NEW)

n=[0]
def shot(t): b.run(500); b.frame.save(os.path.join(T,f'v-{list(J).index(k)}{n[0]:02d} {t}.png')); n[0]+=1
def press(): b.awake(); b.tap(240,125); b.run(500)
def comp(v): b.poke(0x200005AB,-v&255); b.run(300)
b.start(J[k]); b.run(600)
if k in('m6','cle'):
    b.menu(); press(); 
    if k=='cle': b.menu(); b.run(300); b.menu(); b.run(300); press()
    b.menu(); b.run(700)
if k=='m6': shot('M6 no camera'); b.poke(0x20000E8A,32); b.poke(0x20000E8B,0xA5); shot('M6 ISO 400'); b.wheel(3); shot('M6 plus 1'); comp(-16); shot('M6 -2.7'); comp(18); shot('M6 +3')
elif k=='cle': shot('CLE other camera'); b.poke(0x20000E8B,0xC1); shot('CLE ready')
elif k=='ttl': shot('TTL'); b.wheel(-4); shot('TTL -1.3')
elif k=='m':
    b.poke(0x20000E8A,32)
    for p in (30,67,63,0,3): b.poke(0x20000590,p); b.run(300); shot(f'M power {p}')
    b.poke(0x20000584,b.peek(0x20000584)|0x10); shot('M HSS')
elif k=='multi': shot('Multi'); b.set(); shot('Multi SET'); b.set(); shot('Multi SET SET'); b.wheel(9); shot('Multi HZ up')
else:
    b.menu(); shot('Panel TTL'); press(); shot('Panel M6'); b.menu(); b.run(300); b.menu(); b.run(300); press(); shot('Panel CLE'); b.menu(); b.run(300); b.menu(); b.run(300); press(); shot('Panel M'); b.finger(*[(160,y) for y in range(30,160,10)]); shot('Panel up')
