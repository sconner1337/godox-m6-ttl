#!/usr/bin/env python3
"""Make the film-TTL firmware from Godox's own file. Needs only Python 3, no compiler.

    python tools/patch.py Godox_iT30proL_V1.01.zip              iT30Pro L (Leica): tested on a real flash
    python tools/patch.py Godox_Firmware_iT30ProN_V1.02.zip     iT30Pro N (Nikon): NEVER tried on a real flash
    options: -o FILE    --yes-untested (needed for the N version)    --list (show every change)

Takes Godox's .zip or the .bin inside it, applies firmware/patches/*.json, and writes the result only if it is,
byte for byte, the published build. It refuses any other firmware version. tools/flash.py writes it to the flash.
"""
import argparse, base64, glob, hashlib, io, json, os, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAYLOAD = 0xA8000                      # the trailer follows; it starts with the MD5 of everything before it
md5 = lambda b: hashlib.md5(b).hexdigest()


def read(path):
    d = open(path, 'rb').read()
    if d[:2] == b'PK':
        z = zipfile.ZipFile(io.BytesIO(d))
        names = [n for n in z.namelist() if n.lower().endswith('.bin')]
        if len(names) != 1:
            sys.exit('expected one .bin in %s, found %d' % (path, len(names)))
        d = z.read(names[0])
    return d


def apply(stock, p):
    out = bytearray(stock)
    for w in p['writes']:
        b = base64.b64decode(w['data'])
        out[w['offset']:w['offset'] + len(b)] = b
    out[PAYLOAD:PAYLOAD + 16] = hashlib.md5(out[:PAYLOAD]).digest()
    if md5(out) != p['patched_md5']:
        sys.exit('the result is not the published build; nothing was written')
    return bytes(out)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('file'); a.add_argument('-o', metavar='FILE'); a.add_argument('--yes-untested', action='store_true'); a.add_argument('--list', action='store_true')
    a = a.parse_args()
    patches = [json.load(open(f, encoding='utf8')) for f in sorted(glob.glob(os.path.join(ROOT, 'firmware', 'patches', '*.json')))]
    d = read(a.file); sum_ = md5(d)
    if any(p['patched_md5'] == sum_ for p in patches):
        sys.exit('this file already has the patch in it')
    p = next((p for p in patches if p['stock_md5'] == sum_), None)
    if not p:
        sys.exit('This is not a Godox firmware the patch was made for (MD5 %s).\nIt has to be exactly: %s' % (sum_, ', '.join(p['name'] + '.bin' for p in patches)))
    print('%s for %s cameras, %s' % (p['name'], p['system'], p['status']))
    if a.list:
        for w in p['writes']:
            print('  %-4s %s  %5d bytes  %s' % (w['chip'], w['address'], len(base64.b64decode(w['data'])), w['why']))
    if 'UNTESTED' in p['status'] and not a.yes_untested:
        sys.exit('\nNobody has run this version on a real flash. Read docs/nikon-version.md first.\nTo make the file all the same, add --yes-untested')
    path = a.o or p['name'] + '_film-ttl.bin'
    out = apply(d, p)
    open(path, 'wb').write(out)
    print('wrote %s, MD5 %s: the published build' % (path, md5(out)))


if __name__ == '__main__':
    main()
