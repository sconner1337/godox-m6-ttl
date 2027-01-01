"""All emulator tests of both versions. No hardware. python test/run.py [NAME ...]
Needs: pip install unicorn pillow; the GNU Arm toolchain (the tests build the patch first); Godox's files in firmware/stock."""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = {"L-firing": ["test_firing.py"], "L-cle": ["test_cle.py"], "L-screen": ["test_look.py"], "N-firing": ["test_nikon_main.py", "fire"], "N-shoe": ["test_shoe.py"], "N-screen": ["test_nikon_main.py", "look"], "standby": ["test_standby.py"]}
bad = []
for n in sys.argv[1:] or TESTS:
    t = time.time(); r = subprocess.run([sys.executable, "-B", os.path.join(HERE, TESTS[n][0]), *TESTS[n][1:]], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    print(f"{n:9} {(r.stdout.strip().splitlines() or ['no output'])[-1]}  ({time.time() - t:.0f} s)", flush=True)
    if r.returncode: bad.append(n); print(r.stdout[-3000:] + r.stderr[-1500:])
sys.exit(bool(bad))
