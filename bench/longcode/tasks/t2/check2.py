import os, sys
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'repo')))
sys.dont_write_bytecode = True
from grammarlib.util import line
s = "ab\ncd"
assert line(0, s) == "ab" and line(3, s) == "cd"
assert line(0, s, keepends=True) == "ab\n", repr(line(0, s, keepends=True))
assert line(3, s, keepends=True) == "cd"
