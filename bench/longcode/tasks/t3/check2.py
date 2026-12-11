import os, sys
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), 'repo')))
sys.dont_write_bytecode = True
from tmplengine import Environment
e = Environment()
assert e.from_string("{{ 'ab'|center(6, '*') }}").render() == "**ab**"
assert e.from_string("[{{ 'ab'|center(6) }}]").render() == "[  ab  ]"
