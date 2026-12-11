import os, sys
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'repo')))
sys.dont_write_bytecode = True
from mdparse.common.utils import escapeHtml
assert escapeHtml('"<&', quote=False) == '"&lt;&amp;'
assert escapeHtml('"<&') == '&quot;&lt;&amp;'
