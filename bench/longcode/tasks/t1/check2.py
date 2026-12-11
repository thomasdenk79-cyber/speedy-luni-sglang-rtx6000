import os, sys
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'repo')))
sys.dont_write_bytecode = True
from cmdtool.utils import make_default_short_help as m
t = "one two three four five six seven"
assert m(t, max_length=12) == "one two...", m(t, max_length=12)
out = m(t, max_length=12, suffix="~")
assert out.endswith("~") and not out.endswith("...") and len(out) <= 12, out
assert out == "one two~", out
assert m("short", suffix="~") == "short"
