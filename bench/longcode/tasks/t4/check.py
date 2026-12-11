import os, sys
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'repo')))
sys.dont_write_bytecode = True
from mdparse import MdParser
from mdparse.common.utils import escapeHtml
assert escapeHtml('a<b>&"') == 'a&lt;b&gt;&amp;&quot;', escapeHtml('a<b>&"')
out = MdParser().render("a < b & c")
assert out == "<p>a &lt; b &amp; c</p>\n", repr(out)
