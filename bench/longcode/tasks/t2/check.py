import os, sys
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'repo')))
sys.dont_write_bytecode = True
import grammarlib as g
assert g.lineno(0, "ab\ncd") == 1, g.lineno(0, "ab\ncd")
assert g.lineno(3, "ab\ncd") == 2
try:
    g.Word(g.nums).parse_string("\n\n  abc")
    raise SystemExit("expected ParseException")
except g.ParseException as e:
    assert e.lineno == 3, e.lineno
