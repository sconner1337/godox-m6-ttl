"""What the tests need of src/build.py: patched.L and patched.N, each with build() -> (stock image, patched image, name, hot-shoe chip's symbols, main chip's symbols)."""
import importlib.util, os, sys, types
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.dont_write_bytecode = True
_s = importlib.util.spec_from_file_location("patch_build", os.path.join(ROOT, "src", "build.py")); src = importlib.util.module_from_spec(_s); _s.loader.exec_module(src)
def _version(letter):
    m = types.SimpleNamespace(**{k: getattr(src, k) for k in ("AUX_FILE", "AUX_RUN", "MAIN_RUN", "AUX_CODE", "MAIN_CODE", "FONT_AT", "FREE_END", "GUIDE", "GUIDE_WIDE", "bl", "bw")}); made = []
    def build():
        if not made: raw, done, _, a, mm = src.build(letter, lambda *x: None); made.append((raw[:0xA8000], done[:0xA8000], src.MODELS[letter]["name"].encode(), a, mm))
        return made[0]
    m.build = build; return m
L, N = _version("L"), _version("N")
