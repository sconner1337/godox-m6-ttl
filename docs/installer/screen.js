// The flash's screens, to try on the page. Places, sizes and arithmetic as in src/shared/look.c. Nothing here talks to a real flash.
'use strict';
(() => {
  const $ = id => document.getElementById(id), GREY = '#a3a6b0', WHITE = '#fff', RED = '#ff3a2a';
  const MODES = ['M6', 'M7', 'CLE', 'M', 'Multi', 'TTL'], ISO = 400, GUIDE = 10.5;                      // GUIDE as in src/build.py
  const SAY = {
    M6: 'For the Leica M6 TTL. The wheel sets compensation; the distances are how far the flash reaches.',
    M7: 'For the Leica M7 (Manual or AUTO). The wheel sets compensation; the distances are how far the flash reaches.',
    CLE: 'For the Minolta CLE, with its shutter dial at A. Nothing to set.',
    M: 'You set the power. The distances are the right ones for each aperture.',
    Multi: 'Several pops in one picture, as Godox made it.',
    TTL: 'For digital cameras. On a film camera it gives only a tiny pop.' };
  const FIRED = {
    M6: 'Enough light on the film: the camera switched the flash off.', M7: 'Enough light on the film: the camera switched the flash off.', CLE: 'Enough light on the film: the camera switched the flash off.',
    M: 'The flash gave exactly the power you set.', Multi: 'Five pops in one second on the real flash. Only one here.', TTL: 'A tiny pop.' };
  let mode = 'M6', comp = 0, power = 9;                              // comp in thirds of a stop; power in thirds under full
  const t = (x, y, s, size, fill = WHITE, weight = 600, at = 'middle') => `<text x="${x}" y="${y}" font-size="${size}" font-weight="${weight}" fill="${fill}" text-anchor="${at}">${s}</text>`;
  const r = (x, y, w, h, fill, rx = 0, more = '') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${fill}" ${more}/>`;
  const metres = v => v < 9.95 ? v.toFixed(1) : String(Math.round(v));
  const scale = (n, x, lo, hi) => Array.from({ length: n + 1 }, (_, i) => i % 3 ? r(69.3 + i * 180 / n, 79, 1.4, 7, GREY, 0, 'opacity=".56"') : r(69 + i * 180 / n, 76, 2, 10, GREY)).join('')
    + t(62, 87, lo, 14, GREY, 400, 'end') + t(258, 87, hi, 14, GREY, 400, 'start') + r(68 + x, 73, 4, 15, RED);
  const columns = cells => cells.map(([v, unit, name], i) => { const w = 300 / cells.length, x = 10 + w * (i + .5);
    return `<text x="${x}" y="133" text-anchor="middle" font-size="30" font-weight="600" fill="${WHITE}">${v}<tspan dx="2" font-size="16" font-weight="400" fill="${GREY}">${unit}</tspan></text>` + t(x, 154, name, 16, GREY) + (i ? r(10 + w * i, 112, 1, 42, '#52586a') : ''); }).join('');
  const reach = stops => columns([2, 4, 8, 16].map(f => [metres(GUIDE * Math.sqrt(ISO / 100) * 2 ** (-stops / 2) / f), 'm', 'F' + f]));
  const thirds = n => n ? (n > 0 ? '+' : '\u2212') + Math.floor(Math.abs(n) / 3) + '.' + '037'[Math.abs(n) % 3] : '0';

  function draw() {
    const leica = mode === 'M6' || mode === 'M7';
    let s = t(12, 21, mode, 22, leica ? RED : WHITE, 600, 'start') + r(279, 6, 26, 16, 'none', 4, `stroke="${WHITE}" stroke-width="1.6"`) + [0, 1, 2].map(i => r(283 + 7 * i, 9.5, 5, 9, WHITE, 1)).join('') + r(306.5, 11, 2, 6, WHITE, 1) + r(10, 102, 300, 62, '#212830', 8);
    if (leica || mode === 'M') s += t(270, 21, 'ISO ' + ISO, 18, WHITE, 600, 'end');
    if (leica || mode === 'TTL') s += t(160, 67, thirds(comp), 50) + scale(18, 90 + 10 * comp, '\u22123', '+3');
    if (mode === 'M' || mode === 'Multi') { const whole = Math.ceil(power / 3), rest = whole * 3 - power, big = '1/' + 2 ** whole;
      s += t(160, 67, big, 50) + (rest ? t(160 + big.length * 13.5 + 5, 67, '+' + ['', '0.3', '0.7'][rest], 22, WHITE, 600, 'start') : '') + scale(21, (21 - power) * 180 / 21, '1/128', '1/1'); }
    if (leica) s += reach(comp / 3);
    if (mode === 'M') s += reach(power / 3);
    if (mode === 'CLE') s += t(160, 82, 'TTL', 50) + t(160, 139, 'Camera dial at A', 20, GREY, 400);
    if (mode === 'Multi') s += columns([['5', '', 'TIMES'], ['5', '', 'HZ']]);
    if (mode === 'TTL') s += r(41, 124, 231, 2, GREY, 0, 'opacity=".56"') + ['0.5', '1', '2', '4', '9'].map((x, i) => r(40 + 57.5 * i, 119, 2, 7, GREY) + t(41 + 57.5 * i, 145, x, 17, GREY)).join('') + t(292, 145, 'm', 17, GREY, 400);
    $('screen').innerHTML = s;
    const value = mode === 'M' || mode === 'Multi' ? 'power 1 to ' + 2 ** Math.ceil(power / 3) : mode === 'CLE' ? 'camera dial at A' : 'compensation ' + thirds(comp);
    $('screen').setAttribute('aria-label', `Flash screen: ${mode}, ${value}`);
  }
  function wheel() {
    const w = $('wheel'), byPower = mode === 'M' || mode === 'Multi';
    w.disabled = mode === 'CLE'; w.min = byPower ? -21 : -9; w.max = byPower ? 0 : 9; w.step = mode === 'Multi' ? 3 : 1; w.value = byPower ? -power : comp;
  }
  $('mode').onclick = () => { mode = MODES[(MODES.indexOf(mode) + 1) % MODES.length]; if (mode === 'Multi') power = Math.ceil(power / 3) * 3; wheel(); draw(); $('say').textContent = SAY[mode]; };
  $('wheel').oninput = e => { if (mode === 'M' || mode === 'Multi') power = -e.target.value; else comp = +e.target.value; draw(); };
  $('fire').onclick = () => {                                        // one flash at a time, never faster than once in 1.5 seconds
    const calm = matchMedia('(prefers-reduced-motion:reduce)').matches;
    const bright = mode === 'TTL' ? .3 : mode === 'M' || mode === 'Multi' ? Math.max(.25, 1 - power * .035) : Math.min(1, Math.max(.3, .75 + comp * .06));
    $('fire').disabled = true; setTimeout(() => { $('fire').disabled = false; }, 1500); $('lit').className = 'on';
    if (!calm) $('light').animate([{ opacity: 0 }, { opacity: bright, offset: .04 }, { opacity: bright * .7, offset: .2 }, { opacity: 0 }], { duration: 1400, easing: 'ease-out' });
    $('say').textContent = FIRED[mode];
  };
  wheel(); draw(); $('say').textContent = SAY[mode];
  if (matchMedia('(prefers-reduced-motion:reduce)').matches) $('lit').className = 'on'; else setTimeout(() => { if (!$('lit').className) { $('fire').click(); $('say').textContent = SAY[mode]; } }, 1400);   // one flash by itself, which lights the title
})();
