"""Tests of the Leica version on the whole main chip (emulator). test_look.py [PART]; without one all parts run, twelve side by side. No hardware."""
import os,sys,subprocess,time
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
HAS_M7=True
PARTS=['power1','power2','comp','m6table0','m6table1'] + (['m7table0','m7table1'] if HAS_M7 else []) + ['mtable0','mtable1','states','reach','multi','cycle','panel-hss','panel-radio','panel-menu','panel-lock','panel-role']+[f'touch-{m}' for m in (('ttl','m6','m7','cle','m','multi') if HAS_M7 else ('ttl','m6','cle','m','multi'))]+['held0','menuclose0','menuclose1','menuclose2','lock','wheel-CLE','wheel-TTL','wheel-M6'] + (['wheel-M7'] if HAS_M7 else []) + ['wheel-M','held1','held2','keep-m6'] + (['keep-m7'] if HAS_M7 else []) + ['keep-cle','menus','wireless','empty','reset','race','junk','stockmenu','sleep','heap0','heap1']
if __name__=='__main__' and len(sys.argv)!=2:
    from concurrent.futures import ThreadPoolExecutor
    def one(x): t=time.time(); r=subprocess.run([sys.executable,'-B',os.path.abspath(__file__),x],capture_output=True,text=True,encoding='utf-8',env=dict(os.environ,PYTHONIOENCODING='utf-8')); return x,r.returncode,r.stdout+r.stderr[-900:],time.time()-t
    with ThreadPoolExecutor(12) as ex: rs=list(ex.map(one,sys.argv[1:] or PARTS))
    for x,c,o,t in rs: print(f'[{x}, {t:.0f} s]\n{o}',end='')
    bad=[x for x,c,o,_ in rs if c or '***' in o]; print(f"{sum(o.count('  ok  ') for _,_,o,_ in rs)} ok, "+('ALL PASS' if not bad else f'FAILED: {bad}')); sys.exit(bool(bad))
from flash_emu import *
what=sys.argv[1]
def ok(c,t): print(('  ok  ' if c else '  *** ')+t)
def godox(b):                                                          # what Godox's own, covered labels say
    g=lambda a: b.text(b.w(a)) or ''
    return g(0x200012F0)+g(0x200012F4)+g(0x200012EC)+g(0x200012F8)
def dist(gn,iso,minus): return [gn*(iso/100)**.5/2**(minus/2)/f for f in (2,4,8,16)]
def near(s,d): return s.endswith('m') and abs(float(s[:-1])-min(d,99))<=(.51 if d>=9.9 else .056)+d*.035
def markx(b): x=b.xy(b.mine(17)); return (x[0]+x[2])/2
if what=='power1':
    b=Flash(NEW).go(1); bad=[]; P=[10*s-r for s in range(8) for r in (0,3,7) if 0<=10*s-r<=70]
    for p in P:
        b.poke(POWER,p); th=round((70-p)/10*3); o=lambda:(b.t(14) or '')+(b.t(15) or '').strip()
        if not until(b,lambda:o()==godox(b) and abs(markx(b)-(70+th*180/21))<1.6 and o()==f'1/{2**-(-p//10)}'+{0:'',3:'+0.3',7:'+0.7'}[-p%10]): bad.append((p,o(),godox(b),markx(b)))
    ok(not bad,f"M: {len(P)} powers from 1/1 to 1/128, number as Godox's own label, mark in place"); print(*bad[:5],sep='\n' if bad else '')
elif what=='power2':
    b=Flash(NEW).go(2); bad=[]; L=[]
    for k in (1,1,1,1,1,1,-1,-1,1,-1,-1,-1,-1):
        b.wheel(k); p=b.peek(0x2000059C); g=until(b,lambda:b.t(14)==godox(b)==f'1/{2**(p//10)}' and abs(markx(b)-(70+(70-p)/10*180/7))<1.6); L.append(b.t(14)); bad+=[] if g else [(p,b.t(14),godox(b),markx(b))]
    ok(not bad and len(set(L))>4,'Multi: power by wheel, number as Godox\'s own label, mark in place: '+' '.join(L)); print(*bad[:5],sep='\n' if bad else '')
elif what=='comp':
    b=Flash(NEW).go(0); bad=[]
    for v in range(-18,19,2):
        b.poke(COMP,-v&255); until(b,lambda:abs(markx(b)-(160+5*v))<1.6 and b.t(14) in('0',)+tuple(f'{c}{abs(v)//6}.{"037"[abs(v)%6//2]}' for c in '+-')); g=godox(b); num=g.lstrip('\ue685\ue686-+ '); o=b.t(14); want='0' if v==0 else ('+' if v>0 else '-')+num
        if o!=want or abs(float(o)-v/6)>.04 or abs(markx(b)-(160+5*v))>1.6: bad.append((v,o,g,markx(b)))
    ok(not bad,'compensation -3.0 ... +3.0 in thirds: number as Godox\'s own label, mark in place'); print(*bad[:5],sep='\n' if bad else '')
elif 'table' in what:
    wide=int(what[-1]); six=what.startswith('m6'); seven=what.startswith('m7'); leica=six or seven
    b=Flash(NEW).go(0,M6) if six else Flash(NEW).go(0,M7) if seven else Flash(NEW).go(1); b.shoe(0xA7 if seven else 0xA5); b.u.hook_add(UC_HOOK_MEM_READ,lambda u,a,ad,k,v,d:u.mem_write(0x20000603,bytes([wide])),begin=0x20000603,end=0x20000603); bad=[]; n=0
    for code,iso in ((8,6),(24,100),(25,125),(32,400),(48,6400)):                  # 24 + 4 per stop; the camera's thirds are +1 and +3
        for v in ((0,6,-6,18,-18,2) if leica else (0,3,7,10,33,70)):
            b.poke(0x20000E8A,code); b.poke(COMP if leica else POWER,v&255); w=dist(bl.GUIDE_WIDE/10 if wide else bl.GUIDE/10,100*2**((code-24)/4),-v/6 if leica else round(v/10*3)/3); n+=1
            def good(): s=[b.t(i) for i in range(2,6)]; return all(x and near(x,y) for x,y in zip(s,w)) and [b.t(k) for k in range(6,10)]==['F2','F4','F8','F16'] and b.t(1)==f'ISO {iso}'
            if not until(b,good): bad.append((code,v,[b.t(i) for i in range(1,6)],[round(y,2) for y in w]))
    ok(not bad,f'{"M6" if six else "M7" if seven else "M"}, {"wide panel" if wide else "normal head"}: {n} settings of film speed and {"compensation" if leica else "power"}, distances and film speed right'); print(*bad[:5],sep='\n' if bad else '')
elif what=='states':
    col=lambda b,x0,y0,x1,y1:max(((b.frame.getpixel((x,y))) for x in range(x0,x1) for y in range(y0,y1)),key=sum)
    b=Flash(NEW).go(0,M6); b.run(400); g=col(b,12,5,45,24); b.shoe(0xA7,32); b.run(300); g_wrong=col(b,12,5,45,24); ok(g_wrong==g,'M6 ignores M7 flag (stays grey)'); b.shoe(0xA5,32); b.run(300); r=max((b.frame.getpixel((x,y)) for x in range(12,45) for y in range(5,24)),key=lambda c:c[0]); ok(max(g)-min(g)<30 and 70<g[0]<130 and r[0]>240 and r[1]<90,f'M6: dark grey {g} until the camera has answered, then red {r}'); ok(b.t(1)=='ISO 400','film speed from the camera: '+str(b.t(1)))
    b.poke(0x20000E8B,0); b.run(400); g2=col(b,12,5,45,24); ok(g2==g,'camera gone (flag off): grey again')
    if HAS_M7:
        b=Flash(NEW).go(0,M7); b.run(400); g7=col(b,12,5,45,24); b.shoe(0xA5,32); b.run(300); g7_wrong=col(b,12,5,45,24); ok(g7_wrong==g7,'M7 ignores M6 flag (stays grey)'); b.shoe(0xA7,24); b.run(300); r7=max((b.frame.getpixel((x,y)) for x in range(12,45) for y in range(5,24)),key=lambda c:c[0]); ok(max(g7)-min(g7)<30 and 70<g7[0]<130 and r7[0]>240 and r7[1]<90 and b.title()=='M7' and b.t(1)=='ISO 100',f'M7: dark grey {g7} until M7 answers, then red {r7}, {b.title()}, {b.t(1)}')
        b.poke(0x20000E8B,0); b.run(400); ok(col(b,12,5,45,24)==g7,'M7 gone (flag off): grey again')
    b=Flash(NEW).go(0,CLE); b.shoe(0xC1,0); w=col(b,12,5,50,24); ok(min(w)>240 and b.t(21)=='Camera dial at A' and b.t(14)=='TTL' and b.t(1) is None and b.t(2) is None,f'CLE ready: white, "{b.t(21)}", no distances, no film speed'); b.shoe(0xA5,32); b.run(300); w=col(b,12,5,50,24); ok(max(w)<130 and b.t(21)=='Switch the flash off and on',f'CLE picked after M6: grey, "{b.t(21)}"'); b.shoe(0xA7,32); b.run(300); w=col(b,12,5,50,24); ok(max(w)<130 and b.t(21)=='Switch the flash off and on',f'CLE picked after M7: grey, "{b.t(21)}"')
    b=Flash(NEW).go(1); b.poke(MODE,b.peek(MODE)|0x10); b.run(500); ok(b.t(21)=='High-speed sync' and b.t(2) is None,'M with high-speed sync: no distances'); i=b.xy(b.mine(1)); ok(b.t(1) and i[0]>60 and i[2]<b.xy(b.w(0x2000071C))[0],f'film speed stays clear of the symbols, x {i[0]}-{i[2]}')
elif what=='reach':
    A,C=Flash(STOCK).go(0),Flash(NEW).go(0); L=[]
    for lo,hi in ((3,9),(0,13),(5,5),(1,12)):
        for b in (A,C): b.poke(0x20000424,1); [b.u.hook_add(UC_HOOK_MEM_READ,lambda u,a,ad,k,v,d,x=x:u.mem_write(ad,bytes([x])),begin=r,end=r) for r,x in ((0x2000055B,1),(0x200005D9,1),(0x20000602,0))] if not L else None; b.u.mem_write(0x20000605,bytes([lo,hi])); [ (b.u.mem_write(0x20000605,bytes([lo,hi])),b.run(20)) for _ in range(12)]
        px=lambda b,y0,y1,f:[x for x in range(320) if any(f(b.frame.getpixel((x,y))) for y in range(y0,y1))]
        a,z=C.peek(0x200000A8),C.peek(0x200000A9); mx=C.xy(C.mine(22)) if C.on(C.mine(22)) else None; m=lambda v:(v*259/108-10)/60    # doublings of distance from 0.5 m on Godox's scale (60 px each)
        L.append((lo,hi,C.peek(0x200000AB),a,z,mx and (round((mx[0]-40)/57.5,2),round((mx[2]+1-40)/57.5,2)),(round(m(a),2),round(m(z),2)),A.peek(0x200000A8)==a and A.peek(0x200000A9)==z))
    print('     ',*L,sep='\n      '); ok(all(x[2]==1 and x[7] and x[5] and all(abs(p-max(-.18,min(q,4.18)))<.06 for p,q in zip(x[5],x[6])) for x in L),"digital camera: reach drawn at the same distances as on Godox's scale")
elif what=='multi':
    b=Flash(NEW).go(2); s=lambda:(b.t(2),b.t(3)); a=s(); b.set(); b.run(300); b.wheel(3); b.run(300); c=s(); b.set(); b.run(300); b.wheel(4); b.run(300); d=s(); ok(a==('5','5') and c[0]==str(b.peek(0x2000056E))!='5' and c[1]=='5' and d[1]==str(b.peek(0x2000056F))!='5' and d[0]==c[0],f'Multi: SET and wheel change times, then Hz: {a} {c} {d}')
    b.set(); b.run(300); p=b.peek(0x2000059C); b.wheel(2); b.run(600); g=until(b,lambda:b.t(14)==godox(b)); ok(b.peek(0x2000059C)!=p and g,'SET again: the wheel sets the power, '+b.t(14))
    bad=[]
    for t,h in ((1,1),(14,100),(90,99),(100,100)): b.poke(0x2000056E,t); b.poke(0x2000056F,h); bad+=[] if until(b,lambda:s()==(str(b.peek(0x2000056E)),str(b.peek(0x2000056F))) and b.on(b.mine(3))) else [(t,h,s())]
    ok(not bad,f'large numbers {bad}')
elif what=='cycle':
    b=Flash(NEW).go(0); b.shoe(0xC1,0); b.menu(); L=[]; F={}
    W=[(0,'-','TTL','TTL'),(0,'M6','M6','M6')]+([(0,'M7','M7','M7')] if HAS_M7 else [])+[(0,'CLE','CLE','CLE'),(1,'-','M','M'),(2,'-','Multi','Multi')]
    steps=2*len(W)+1
    for _ in range(steps):
        L.append((b.peek(MODE)&3,b.picked(),b.title(),b.button()))
        if b.button() in ('M6','M7') and b.button() not in F: F[b.button()]=b.frame.crop((215,95,275,135)).copy()
        b.mode(); b.again()
    ok(L==[W[i%len(W)] for i in range(steps)],f'mode button, {steps} steps: '+' > '.join(x[3] for x in L)); print('' if L==[W[i%len(W)] for i in range(steps)] else L)
    if HAS_M7:
        diff=boot.different(F['M6'],F['M7'])
        right_lit=sum(1 for x in range(30,60) for y in range(40) if min(F['M7'].getpixel((x,y)))>200)
        mid_lit=sum(1 for x in range(31,39) for y in range(20,32) if min(F['M7'].getpixel((x,y)))>200)
        ok(diff>30 and right_lit>60 and mid_lit>20,f'M7 mode button renders visible 7 glyph (diff vs M6: {diff} px, right: {right_lit} px, interior: {mid_lit} px)')
elif what.startswith('panel-'):
    k=what[6:]; at={'hss':(80,125),'radio':(80,45),'menu':(240,45),'lock':(80,45),'role':(240,45)}[k]; r=[]
    for img in (STOCK,NEW):
        b=Flash(img).go(1); b.menu(); b.run(300)
        if k in('lock','role'): b.finger(*[(160,y) for y in range(30,160,10)]); b.run(400)
        x=b.state(); b.awake(); b.tap(*at); b.run(2200); y=b.state(); r.append(({i:(x[i],y[i]) for i in x if x[i]!=y[i] and i!='picked'},y['mode'],y['screen'],y['wireless']))
        if k=='menu': r[-1]+=(b.frame.copy(),)
    ok(r[0][:4]==r[1][:4] and (r[0][0] or k in('lock','role')),f'panel button {k}: same effect as in the stock firmware {r[1][0]}'); 
    if k=='menu': ok(same(r[0][4],r[1][4]),"the menu itself: pixel for pixel Godox's")
elif what.startswith('touch-'):
    k=what[6:]; setup={'ttl':(0,None),'m6':(0,M6),'m7':(0,M7),'cle':(0,CLE),'m':(1,None),'multi':(2,None)}[k]; G=[('tap',[(x,y)]*2) for x in (35,160,285) for y in (12,65,135)]+[('drag',[(x,y) for x in range(30,300,12)]) for y in (65,107,140)]+[('drag back',[(x,107) for x in range(290,30,-12)]),('swipe down',[(160,y) for y in range(3,165,9)]),('swipe up',[(160,y) for y in range(165,5,-9)]),('long press',[(285,65)]*70),('forehead',[(280+(i%3)*4,60+(i%5)*6) for i in range(40)])]
    b=Flash(NEW).go(*setup); b.shoe({'m6':0xA5,'m7':0xA7,'cle':0xC1}.get(k,0),32 if k in ('m6','m7') else 0); b.awake(); b.run(1500); s=b.state(); f=b.frame.copy(); bad=[]
    for n,p in G:
        b.finger(*p)
        if b.state()!=s: bad.append((n,p[0],{i:(s[i],v) for i,v in b.state().items() if v!=s[i]})); s=b.state()
    b.run(1500); ok(not bad and same(f,b.frame),f'{k}: {len(G)} taps, drags and swipes change nothing, not a pixel'); print(*bad[:6],sep='\n' if bad else '')
    if k in('m','ttl'): c=Flash(STOCK).go(setup[0]); s=c.state(); c.awake(); c.finger(*G[7][1]); a=c.state(); c.finger(*G[13][1]); c.run(500); ok(a!=s and not c.shut(),'control: in the stock firmware the same + tap and swipe do change things')
    b.menu(); b.run(400); ok(not b.shut(),'MENU still opens the panel'); q=b.button(); b.mode(); ok(b.button()!=q,f'and touch works in it: {q} > {b.button()}'); b.menu(); b.run(600); ok(b.shut(),'MENU shuts it')
elif what.startswith('held'):
    for at in (((240,125),(80,125),(240,45))[int(what[-1])],):
        b=Flash(NEW).go(1); b.awake(); s=b.state(); b.finger((at[0],at[1]),(at[0],at[1]),then=lambda:(b.menu(),b.run(900))); b.run(900); e=b.state(); ok({k:v for k,v in e.items() if k!='shut'}=={k:v for k,v in s.items() if k!='shut'} and not e['shut'],f'finger on the screen at {at} while MENU opens the panel, then lifted: no button pressed')
    q=b.button(); b.awake(); b.tap(240,125); b.run(500); ok(b.button()!=q,'the next tap works')
elif what.startswith('menuclose'):
    for at in (((285,65),(80,45),(160,86))[int(what[-1])],):
        r=[]
        for img in (STOCK,NEW): b=Flash(img).go(0); b.menu(); b.run(500); s=b.state(); b.finger(at,at,then=lambda:(b.menu(),b.run(900))); b.run(1500); e=b.state(); r.append({k:(s[k],v) for k,v in e.items() if v!=s[k] and k!='picked'})
        ok(r[0]==r[1] and 'comp' not in r[1],f'finger in the panel at {at} while MENU shuts it, then lifted: as in the stock firmware {r[1]}')
    if what[-1]=='2': b=Flash(NEW).go(0,M6); b.shoe(); c=b.peek(COMP); b.menu(); b.run(500); b.finger(*[(160,y) for y in range(160,5,-8)]); b.run(900); ok(b.peek(COMP)==c,f'panel pushed up by finger: compensation untouched, shut: {b.shut()}')
elif what=='lock':
    r=[]
    for img in (STOCK,NEW):
        b=Flash(img).go(1); b.menu(); b.run(300); b.finger(*[(160,y) for y in range(30,160,10)]); b.run(300); b.awake(); b.tap(80,45); b.run(2500); p=b.peek(POWER); b.wheel(3); b.run(300); locked=b.peek(POWER)==p; msg=b.frame.copy()
        b.pins[2]=0xFFFF&~(1<<14); b.run(5200); b.pins[2]=0xFFFF; b.run(1500); b.wheel(3); b.run(400); r.append((locked,b.peek(POWER)!=p,msg,b))
    print('      stock',r[0][:2],'ours',r[1][:2]); ok(r[1][0] and r[1][1]==r[0][1],"Godox's lock: wheel blocked, hold SET unlocks, as in the stock firmware"); w=sum(1 for x in range(90,230) for y in range(55,160) if min(r[1][2].getpixel((x,y)))>200); ok(w>150,f"Godox's lock message is on top of our screen ({w} white pixels)")
elif what=='wheel-CLE':
    b=Flash(NEW).go(0,CLE); b.shoe(0xC1,0); c=b.peek(COMP); f=b.frame.copy(); b.wheel(5); b.run(300); b.wheel(-2); b.run(300); ok(b.peek(COMP)==c and same(f,b.frame),'CLE: the wheel changes nothing')
elif what.startswith('wheel-'):
    for n,s,a in (('TTL',(0,None),COMP),('M6',(0,M6),COMP),('M7',(0,M7),COMP),('M',(1,None),POWER)):
        if n!=what[6:]: continue
        A,C=Flash(STOCK).go(s[0]),Flash(NEW).go(*s); r=[]
        for b in (A,C):
            if s[0]==1: b.poke(POWER,30)
            q=[]; [(b.wheel(k),b.run(200),q.append(b.peek(a))) for k in (2,-3,5)]; r.append(q)
        ok(r[0]==r[1] and len(set(r[0]))>2,f'{n}: the wheel does the same as in the stock firmware {r[1]}')
elif what.startswith('keep-'):
    w={'m6':M6,'m7':M7,'cle':CLE}[what[5:]]; b=Flash(NEW).go(0,w); b.shoe(*((0xA5,32) if w==M6 else (0xA7,32) if w==M7 else (0xC1,0))); b.wheel(1); b.wheel(-1); b.run(5000); r=b.slots()[-1]; pg=bytes(b.page()); a=Flash(NEW,pg); a.start(0); a.run(900); ok(r[41]>>1=={M6:1,CLE:2,M7:3}[w] and a.title()==what[5:].upper()==a.picked(),f'switched off and on: {a.title()}')
    if w in (M6,M7): ok(r[42]>>1==32 and a.t(1)=='ISO 400','last film speed kept, '+str(a.t(1)))
    s,z=Flash(STOCK,pg),Flash(STOCK); s.start(0); z.start(0); s.run(900); z.run(900); ok(same(s.frame,z.frame),"Godox's own firmware starts from the same settings, every pixel as usual")
    a.menu()
    for i in range({M6:3 if HAS_M7 else 2,M7:2,CLE:1}[w]):
        if i: a.again()
        a.mode()
    a.menu(); a.run(400); a.wheel(1); a.run(5000); r=a.slots()[-1]; ok(r[41]>>1==0 and r[1]&3==1,'on to M and saved: nothing picked')
elif what=='menus':
    b=Flash(NEW).go(0,M6); b.shoe(); b.run(300); f=b.frame.copy(); used=lambda:sum(1 for x in bytes(b.u.mem_read(0x10000000,0x10000)) if x)
    for k in range(5): b.menu(); b.awake(); b.tap(240,45); b.run(2000); n=b.peek(H['A_SCREEN_NO']); b.menu(); b.run(1500)
    b.run(2000); ok(n==3 and b.peek(H['A_SCREEN_NO'])==0 and same(f,b.frame),f'five trips to the settings menu and back: screen as before, pixel for pixel')
elif what=='wireless':
    def role(b): b.menu(); b.run(300); b.finger(*[(160,y) for y in range(30,160,10)]); b.run(300); b.awake(); b.tap(240,45); b.run(1800); b.menu() if not b.shut() else None; b.run(900)
    A,C=Flash(STOCK).go(0),Flash(NEW).go(0,M6); C.shoe(); seen=[]
    for i in range(4):
        for b in (A,C): role(b); b.run(1500)
        w=C.peek(0x200003D8); seen.append(w)
        if w: ok(A.peek(0x200003D8)==w and same(A.frame,C.frame),f"wireless role {w}: pixel for pixel Godox's, {boot.different(A.frame,C.frame)} differ")
        else: break
    C.menu() if not C.shut() else None; C.run(1500); m={'-':('TTL','M','Multi')[C.peek(MODE)&3]}.get(C.picked(),C.picked()); ok(seen[0] and not seen[-1] and until(C,lambda:C.title()==m and C.on(C.mine(0))),f'roles {seen}, then wireless off: our screen is back, {C.title()}')
elif what in('empty','junk'):
    for j in ((0x00,0xFF) if what=='junk' else (0x5A,0xC7)):
        b=Flash(NEW,None,junk=j); b.run(12000,lambda:b.peek(H['A_SCREEN_NO'])==11); b.run(200)
        for _ in range(8):
            b.wheel(1)
            if b.w(H['A_VALUE_BOX']): break
        b.run(3500); m=('TTL','M','Multi')[b.peek(MODE)&3]; ok(b.picked()=='-' and b.title()==m and b.on(b.mine(0)) and b.peek(OWN+4)==24,f'new flash without settings, memory full of {j:02X}: starts in {b.title()}'); s=b.state(); b.awake(); s=b.state(); b.finger((285,65),(285,65)); ok(b.state()==s,'touch is off there too')
elif what=='reset':
    b=Flash(NEW).go(0,CLE); b.shoe(0xC1,0); was=b.picked(); b.menu(); b.awake(); b.tap(240,45); b.run(2500)
    for _ in range(9): b.wheel(1); b.run(700)
    b.set(); b.run(1500); n=b.peek(H['A_SCREEN_NO']); done=[]; b.u.hook_add(UC_HOOK_CODE,lambda *a:done.append(1),begin=0x0800C8C4,end=0x0800C8C4); b.u.hook_add(UC_HOOK_CODE,lambda u,*a:u.mem_write(0x0800B800,b'\xff'*0x800),begin=0x080102E0,end=0x080102E0)
    for go in (lambda:b.tap(80,132),lambda:b.set(),lambda:(b.wheel(-1),b.run(500),b.set())):
        if not done and b.peek(H['A_SCREEN_NO'])==6: go(); b.run(2500)
    b.run(4000); r=b.slots(); ok(was=='CLE' and done and b.picked()=='-' and r and r[-1][41]>>1==0,f'factory reset from CLE (screen {n}): nothing picked, saved {r[-1][41:43].hex() if r else "-"}')
elif what=='race':
    b=Flash(NEW).go(0,M6); b.shoe(); hit=[]; seen=set()
    b.u.hook_add(UC_HOOK_MEM_READ,lambda u,a,ad,n,v,d:(hit.append(1),u.mem_write(0x20000E8A,b'\x20')),begin=0x20000E8A,end=0x20000E8A); b.u.hook_add(UC_HOOK_CODE,lambda u,a,n,d:(u.mem_write(0x20000E8A,b'\x02'),hit.clear()) if hit else None,begin=SM['c_screen'],end=SM['c_screen']+0x900)
    for _ in range(200): b.run(3); seen.add(b.peek(OWN+4))
    ok(seen=={32},f'film speed byte spoilt right after our look at it: film speed stays {seen}')
elif what=='stockmenu':
    r=[]
    for img in (STOCK,NEW):
        b=Flash(img).go(0); b.menu(); b.awake(); b.tap(240,45); b.run(2300); L=[b.frame.copy()]
        for i in range(4): b.wheel(1); b.run(700); L.append(b.frame.copy())
        b.set(); b.run(1500); L.append(b.frame.copy()); x=b.state(); b.finger((160,120),(160,120)); b.run(900); L.append(b.frame.copy()); r.append(L)
    n=[boot.different(x,y) for x,y in zip(*r)]; ok(not any(n),f"Godox's menu, {len(n)} pictures incl. a page used by touch: pixels different {n}")
elif what=='sleep':
    b=Flash(NEW).go(0,M6); b.shoe(); b.awake(); b.run(500); s=b.state(); f=b.frame.copy(); lit=lambda:[b.peek(0x20000078+i) for i in range(4)]; a=lit(); b.run(66000); z=lit(); e=b.state(); print('      flags awake',a,'after 66 s',z,{k:(s[k],v) for k,v in e.items() if v!=s[k]})
    b.finger((285,65),(285,65)); b.finger((285,65),(285,65)); b.run(500); ok(b.peek(COMP)==s['comp'] and b.peek(MODE)==s['mode'] and b.w(OWN)==s['picked'],'after a minute of rest, two taps on the old + field: nothing changed')
    b.wheel(1); b.run(800); ok(b.state()==s and same(f,b.frame),'the first click only wakes it, as in the stock firmware: same screen, pixel for pixel'); b.wheel(1); b.run(300); ok(until(b,lambda:b.peek(COMP)!=s['comp'] and b.t(14)!='0'),'the next one sets the compensation: '+str(b.t(14)))
elif what.startswith('heap'):
    from capstone import Cs,CS_ARCH_ARM,CS_MODE_THUMB,CS_MODE_MCLASS
    img=(STOCK,NEW)[int(what[-1])]; md=Cs(CS_ARCH_ARM,CS_MODE_THUMB|CS_MODE_MCLASS); call=[i for i in md.disasm(STOCK[0x0803C740-bl.MAIN_RUN:0x0803C770-bl.MAIN_RUN],0x0803C740) if i.mnemonic=='bl'][0]; alloc=int(call.op_str[1:],16)
    def biggest(b):                                                    # the largest piece LVGL's own allocator would still give, on a copy of the memory
        lo,hi=0,65536
        while hi-lo>64:
            m=(lo+hi)//2; ram=bytes(b.u.mem_read(0x20000000,0x20000)),bytes(b.u.mem_read(0x10000000,0x10000)); regs=[b.u.reg_read(r) for r in boot.REGS]; b.u.reg_write(UC_ARM_REG_SP,(regs[13]-0x100)&~7); b.u.reg_write(UC_ARM_REG_LR,boot.emulate.STOP|1); b.u.reg_write(UC_ARM_REG_R0,m); b.u.emu_start(alloc|1,boot.emulate.STOP,count=400000); g=b.u.reg_read(UC_ARM_REG_R0)
            b.u.mem_write(0x20000000,ram[0]); b.u.mem_write(0x10000000,ram[1]); [b.u.reg_write(r,v) for r,v in zip(boot.REGS,regs)]
            if g: lo=m
            else: hi=m
        return lo
    b=Flash(img).go(2); L=[('Multi',biggest(b))]; b.menu(); b.run(500); L.append(('panel',biggest(b))); b.awake(); b.tap(240,45); b.run(2000); L.append(('menu',biggest(b))); b.set(); b.run(1200); L.append(('page',biggest(b))); print('      ',('stock','ours')[int(what[-1])],hex(alloc),L); ok(min(v for _,v in L)>6000,'enough screen memory left in every place, at least '+str(min(v for _,v in L))+' bytes in one piece')
