// The web page's file maker against tools/patch.py's published checksums. node test/page.js FILE.zip ...
const fs = require('fs'), vm = require('vm'), path = require('path'), dir = path.join(__dirname, '..', 'docs', 'installer');
const run = vm.runInThisContext(fs.readFileSync(path.join(dir, 'patches.js'), 'utf8') + '\n' + fs.readFileSync(path.join(dir, 'make.js'), 'utf8') + '\n;({ look, applyPatch, md5, hex })');
(async () => { for (const f of process.argv.slice(2)) { const r = await run.look(new Uint8Array(fs.readFileSync(f))); console.log(path.basename(f), '->', r.problem || r.patch.name + ' ' + run.hex(run.md5(run.applyPatch(r.bytes, r.patch)))); } })();
