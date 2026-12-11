import os, sys
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'repo')))
sys.dont_write_bytecode = True
import cmdtool
r = cmdtool.IntRange(0, 10, clamp=True)
assert r.convert(15, None, None) == 10, r.convert(15, None, None)
assert r.convert(-3, None, None) == 0
assert r.convert(5, None, None) == 5
f = cmdtool.FloatRange(0.0, 1.5, clamp=True)
assert f.convert(9.0, None, None) == 1.5
