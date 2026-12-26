"""Address tables of src/models, as the emulator reads them."""
import os, re
BASE, FREE_END = 0x0800C000, 0xA0000
def header(name):
    t = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "models", name + ".h"), encoding="utf8").read()
    return {k: int(v, 16) for k, v in re.findall(r"#define (\w+)\s+0x([0-9A-F]+)", t)}, re.search(r"MD5 ([0-9a-f]{32})", t).group(1)
