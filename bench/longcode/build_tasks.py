#!/usr/bin/env python3
"""Deterministically build the 4 long-code A/B tasks under bench/longcode/tasks/.

Sources are pure-python packages already installed on the host. Each task gets an
anonymized repo snapshot (with an injected bug), hidden checks and reference diffs.
Token counts use the Qwen3.8 tokenizer when `tokenizers` is importable
(`uv run --no-project --with tokenizers python bench/longcode/build_tasks.py`),
else chars/3.6 (recorded as `token_method`).
"""
import io, json, os, re, shutil, subprocess, sys, tokenize
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_ab import render_messages  # noqa: E402

DIST = Path("/usr/lib/python3/dist-packages")
TOKENIZER = Path("/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local/tokenizer.json")
TOK_MIN, TOK_TARGET, TOK_MAX = 150_000, 170_000, 200_000

# (src dir, anonymized dir, version, license)
TASKS = {
    "t1": {
        "packages": [("click", "cmdtool", "8.1.6", "BSD-3-Clause"),
                     ("typer", "climaker", "0.9.0", "MIT"),
                     ("colorama", "termpaint", "0.4.6", "BSD-3-Clause"),
                     ("pathspec", "globmatch", "0.12.1", "MPL-2.0")],
        "names": {r"\bclick\b": "cmdtool", r"\bClick\b": "Cmdtool", r"\btyper\b": "climaker",
                  r"\bTyper\b": "Climaker", r"\bcolorama\b": "termpaint", r"\bColorama\b": "Termpaint",
                  r"\bpathspec\b": "globmatch", r"\bPallets\b|\bpallets\b": "acme",
                  r"\btiangolo\b": "acme",
                  "_substr": {"click": "cmdtool", "Click": "Cmdtool", "CLICK": "CMDTOOL", "typer": "climaker", "Typer": "Climaker"}},
        "bug": ("cmdtool/types.py",
                "return self._clamp(self.max, -1, self.max_open)",
                "return self._clamp(self.min, -1, self.max_open)"),
        "issue": "IntRange/FloatRange with clamp=True return a wrong value when the input is above "
                 "the maximum: `cmdtool.IntRange(0, 10, clamp=True).convert(15, None, None)` should "
                 "return 10 but does not. Fix the bug.",
        "feat": [("cmdtool/utils.py",
                  "def make_default_short_help(help: str, max_length: int = 45) -> str:",
                  'def make_default_short_help(help: str, max_length: int = 45, suffix: str = "...") -> str:'),
                 ("cmdtool/utils.py", '    total_length += len("...")', "    total_length += len(suffix)"),
                 ("cmdtool/utils.py", '    return " ".join(words[:i]) + "..."', '    return " ".join(words[:i]) + suffix')],
        "issue2": "Add a keyword parameter `suffix: str = \"...\"` to `cmdtool.utils.make_default_short_help` "
                  "that replaces the hard-coded \"...\" truncation marker (also in the length accounting). "
                  "Default behaviour must stay unchanged.",
        "check": """
import cmdtool
r = cmdtool.IntRange(0, 10, clamp=True)
assert r.convert(15, None, None) == 10, r.convert(15, None, None)
assert r.convert(-3, None, None) == 0
assert r.convert(5, None, None) == 5
f = cmdtool.FloatRange(0.0, 1.5, clamp=True)
assert f.convert(9.0, None, None) == 1.5
""",
        "check2": """
from cmdtool.utils import make_default_short_help as m
t = "one two three four five six seven"
assert m(t, max_length=12) == "one two...", m(t, max_length=12)
out = m(t, max_length=12, suffix="~")
assert out.endswith("~") and not out.endswith("...") and len(out) <= 12, out
assert out == "one two~", out
assert m("short", suffix="~") == "short"
""",
    },
    "t2": {
        "packages": [("pyparsing", "grammarlib", "3.1.1", "MIT"),
                     ("packaging", "verlib", "24.0", "Apache-2.0 OR BSD-2-Clause"),
                     ("toml", "cfgtext", "0.10.2", "MIT"),
                     ("tomli", "cfgread", "2.0.1", "MIT"),
                     ("yaml", "dataser", "6.0.1", "MIT")],
        "names": {r"\bpyparsing\b": "grammarlib", r"\bPyparsing\b|\bPyParsing\b": "Grammarlib",
                  r"\bpackaging\b": "verlib", r"\btomli\b": "cfgread", r"\btoml\b": "cfgtext",
                  r"\bTOML\b": "CFGTEXT", r"\byaml\b": "dataser", r"\bYAML\b": "DATASER",
                  r"\bMcGuire\b|\bPaul\b": "Anon",
                  "_substr": {"pyparsing": "grammarlib", "PyParsing": "Grammarlib", "Pyparsing": "Grammarlib", "PYPARSING": "GRAMMARLIB"}},
        "bug": ("grammarlib/util.py",
                '    return strg.count("\\n", 0, loc) + 1',
                '    return strg.count("\\n", 0, loc)'),
        "issue": "`grammarlib.lineno(loc, s)` is off by one: line numbers must start at 1 "
                 "(`grammarlib.lineno(0, \"ab\\ncd\")` must be 1). Parse error messages report wrong lines. Fix it.",
        "feat": [("grammarlib/util.py", "def line(loc: int, strg: str) -> str:",
                  "def line(loc: int, strg: str, keepends: bool = False) -> str:"),
                 ("grammarlib/util.py",
                  "    return strg[last_cr + 1 : next_cr] if next_cr >= 0 else strg[last_cr + 1 :]",
                  "    if next_cr >= 0:\n        return strg[last_cr + 1 : next_cr + 1 if keepends else next_cr]\n"
                  "    return strg[last_cr + 1 :]")],
        "issue2": "Add a keyword parameter `keepends: bool = False` to `grammarlib.util.line`. When True, the "
                  "returned line includes its trailing newline character if it has one. Default unchanged.",
        "check": """
import grammarlib as g
assert g.lineno(0, "ab\\ncd") == 1, g.lineno(0, "ab\\ncd")
assert g.lineno(3, "ab\\ncd") == 2
try:
    g.Word(g.nums).parse_string("\\n\\n  abc")
    raise SystemExit("expected ParseException")
except g.ParseException as e:
    assert e.lineno == 3, e.lineno
""",
        "check2": """
from grammarlib.util import line
s = "ab\\ncd"
assert line(0, s) == "ab" and line(3, s) == "cd"
assert line(0, s, keepends=True) == "ab\\n", repr(line(0, s, keepends=True))
assert line(3, s, keepends=True) == "cd"
""",
    },
    "t3": {
        "packages": [("jinja2", "tmplengine", "3.1.2", "BSD-3-Clause"),
                     ("markupsafe", "safetext", "2.1.5", "BSD-3-Clause"),
                     ("babel", "localekit", "2.10.3", "BSD-3-Clause")],
        "names": {r"\bjinja2\b": "tmplengine", r"\bJinja2\b|\bJinja\b": "Tmplengine", r"\bjinja\b": "tmplengine",
                  r"\bmarkupsafe\b": "safetext", r"\bMarkupSafe\b": "SafeText", r"\bbabel\b": "localekit",
                  r"\bBabel\b": "Localekit", r"\bPallets\b|\bpallets\b": "acme",
                  "_substr": {"jinja": "tmplengine", "Jinja": "Tmplengine", "JINJA": "TMPLENGINE"}},
        "bug": ("tmplengine/filters.py", "    return soft_str(value).center(width)",
                "    return soft_str(value).center(width - 1)"),
        "issue": "The `center` template filter produces a field one character too narrow: "
                 "`{{ 'ab'|center(6) }}` must render as `'  ab  '` (width 6). Fix it.",
        "feat": [("tmplengine/filters.py", 'def do_center(value: str, width: int = 80) -> str:',
                  'def do_center(value: str, width: int = 80, fillchar: str = " ") -> str:'),
                 ("tmplengine/filters.py", "    return soft_str(value).center(width)",
                  "    return soft_str(value).center(width, fillchar)")],
        "issue2": "Extend the `center` filter with an optional third argument `fillchar` (default a space) "
                  "so that `{{ 'ab'|center(6, '*') }}` renders `**ab**`.",
        "check": """
from tmplengine import Environment
r = Environment().from_string("[{{ 'ab'|center(6) }}]").render()
assert r == "[  ab  ]", repr(r)
""",
        "check2": """
from tmplengine import Environment
e = Environment()
assert e.from_string("{{ 'ab'|center(6, '*') }}").render() == "**ab**"
assert e.from_string("[{{ 'ab'|center(6) }}]").render() == "[  ab  ]"
""",
    },
    "t4": {
        "packages": [("markdown_it", "mdparse", "3.0.0", "MIT"),
                     ("mdurl", "urlnorm", "0.1.2", "MIT"),
                     ("dateutil", "datetools", "2.8.2", "Apache-2.0 OR BSD-3-Clause"),
                     ("idna", "hostcodec", "3.6", "BSD-3-Clause"),
                     ("html5lib", "htmltree", "1.1", "MIT")],
        "names": {r"\bmarkdown_it\b": "mdparse", r"\bMarkdownIt\b": "MdParser", r"\bmarkdown-it\b": "md-parse",
                  r"\bhtml5lib\b": "htmltree",
                  r"\bmdurl\b": "urlnorm", r"\bdateutil\b": "datetools", r"\bidna\b": "hostcodec",
                  r"\bIDNA\b": "HOSTCODEC",
                  "_substr": {"markdown_it": "mdparse", "MarkdownIt": "MdParser", "markdown-it": "md-parse"}},
        "bug": ("mdparse/common/utils.py",
                '    raw = raw.replace("&", "&amp;")  # Must be done first!\n'
                '    raw = raw.replace("<", "&lt;")\n',
                '    raw = raw.replace("<", "&lt;")\n'
                '    raw = raw.replace("&", "&amp;")\n'),
        "issue": "HTML escaping is broken: rendering `a < b & c` produces `&amp;lt;` instead of `&lt;`. "
                 "`mdparse.common.utils.escapeHtml` must escape `&`, `<`, `>`, `\"` exactly once. Fix it.",
        "feat": [("mdparse/common/utils.py", "def escapeHtml(raw: str) -> str:",
                  "def escapeHtml(raw: str, quote: bool = True) -> str:"),
                 ("mdparse/common/utils.py", "    raw = raw.replace('\"', \"&quot;\")\n",
                  "    if quote:\n        raw = raw.replace('\"', \"&quot;\")\n")],
        "issue2": "Add a keyword parameter `quote: bool = True` to `mdparse.common.utils.escapeHtml`; when "
                  "False, double quotes are left unescaped. Default behaviour must stay unchanged.",
        "check": """
from mdparse import MdParser
from mdparse.common.utils import escapeHtml
assert escapeHtml('a<b>&"') == 'a&lt;b&gt;&amp;&quot;', escapeHtml('a<b>&"')
out = MdParser().render("a < b & c")
assert out == "<p>a &lt; b &amp; c</p>\\n", repr(out)
""",
        "check2": """
from mdparse.common.utils import escapeHtml
assert escapeHtml('"<&', quote=False) == '"&lt;&amp;'
assert escapeHtml('"<&') == '&quot;&lt;&amp;'
""",
    },
}

CHECK_HEAD = ("import os, sys\nsys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 "
              "else os.path.join(os.path.dirname(__file__), 'repo')))\nsys.dont_write_bytecode = True\n")
URL = re.compile(r"https?://[^\s\"'`<>)\]]+")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
META = re.compile(r"(?i)\b(author|maintainer|copyright|\(c\)|email)\b")
DUNDER = re.compile(r'^(__(?:author|email|maintainer|url|copyright)__\s*=\s*).*$', re.M)


def anonymize(src, names):
    """Strip author/email/URL/copyright text in comments + strings, then rename identifiers."""
    lines = src.splitlines(keepends=True)
    offs = [0]
    for ln in lines:
        offs.append(offs[-1] + len(ln))
    edits = []
    try:
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type not in (tokenize.COMMENT, tokenize.STRING):
                continue
            a = offs[tok.start[0] - 1] + tok.start[1]
            b = offs[tok.end[0] - 1] + tok.end[1]
            text = src[a:b]
            if tok.type == tokenize.COMMENT and (META.search(text) or URL.search(text) or EMAIL.search(text)):
                new = "#"
            elif tok.type == tokenize.STRING and len(text) > 40 and ('"""' in text or "'''" in text):
                new = "".join(l for l in text.splitlines(keepends=True) if not META.search(l))
                new = EMAIL.sub("<redacted>", URL.sub("<url>", new)) if new.strip() else text
            else:
                continue
            if new != text:
                edits.append((a, b, new))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    for a, b, new in reversed(edits):
        src = src[:a] + new + src[b:]
    src = DUNDER.sub(r'\1"anonymous"', src)
    for pat, rep in names.items():
        if pat == "_substr":
            continue
        src = re.sub(pat, rep, src)
    return subs(src, names)


def subs(text, names):
    """Second pass: substring renames of distinctive identifiers (e.g. `_click7`, `pyparsing_common`)."""
    for old, new in names.get("_substr", {}).items():
        text = text.replace(old, new)
    return text


def count_tokens(text):
    try:
        from tokenizers import Tokenizer
        tk = count_tokens.tk = getattr(count_tokens, "tk", None) or Tokenizer.from_file(str(TOKENIZER))
        return len(tk.encode(text, add_special_tokens=False).ids), "qwen3.8-tokenizer"
    except Exception:
        return int(len(text) / 3.6), "chars/3.6"


def replace_once(repo, rel, old, new):
    p = repo / rel
    s = p.read_text()
    assert s.count(old) == 1, f"{rel}: expected exactly one match for {old!r}, got {s.count(old)}"
    p.write_text(s.replace(old, new))


def udiff(a, b, rel):
    r = subprocess.run(["diff", "-u", "--label", f"a/{rel}", "--label", f"b/{rel}", str(a), str(b)],
                       capture_output=True, text=True)
    assert r.returncode == 1, r.stderr
    return r.stdout


def run_check(script, repo):
    return subprocess.run([sys.executable, "-B", str(script), str(repo)], capture_output=True,
                          text=True, timeout=60, cwd="/tmp").returncode


def build(tid, spec, out):
    tdir = out / tid
    shutil.rmtree(tdir, ignore_errors=True)
    repo = tdir / "repo"
    names = spec["names"]
    files = []  # (rel, text, primary)
    for i, (src, dst, _, _) in enumerate(spec["packages"]):
        for p in sorted((DIST / src).rglob("*.py")):
            if "__pycache__" in p.parts or "tests" in p.relative_to(DIST / src).parts:
                continue
            rel = subs(f"{dst}/{p.relative_to(DIST / src).as_posix()}", names)
            files.append((rel, anonymize(p.read_text(encoding="utf-8"), names), i == 0))
    # Primary package: always complete. Fillers: add whole files until the token target.
    chosen, est = [], 0
    for rel, text, primary in files:
        n = count_tokens(f"### {rel}\n```python\n{text}\n```\n")[0]
        if primary or est + n <= TOK_TARGET:
            chosen.append((rel, text))
            est += n
    for rel, text in chosen:
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text)
    # Fixed (pristine) -> reference for turn 1; feature -> turn 2.
    fixed = tdir / "_fixed"
    shutil.copytree(repo, fixed)
    rel, good, bad = spec["bug"]
    replace_once(repo, rel, good, bad)
    sol1 = udiff(repo / rel, fixed / rel, rel)
    feat = tdir / "_feat"
    shutil.copytree(fixed, feat)
    for frel, old, new in spec["feat"]:
        replace_once(feat, frel, old, new)
    sol2 = "".join(udiff(fixed / r, feat / r, r) for r in sorted({f[0] for f in spec["feat"]}))
    (tdir / "check.py").write_text(CHECK_HEAD + spec["check"].lstrip())
    (tdir / "check2.py").write_text(CHECK_HEAD + spec["check2"].lstrip())
    (tdir / "solution1.diff").write_text(sol1)
    (tdir / "solution2.diff").write_text(sol2)
    # Self-validation of the oracle: bug fails check, fix passes, feature fails/passes check2.
    rc = {"bugged_check": run_check(tdir / "check.py", repo), "fixed_check": run_check(tdir / "check.py", fixed),
          "fixed_check2": run_check(tdir / "check2.py", fixed), "feat_check2": run_check(tdir / "check2.py", feat),
          "feat_check": run_check(tdir / "check.py", feat)}
    assert rc["bugged_check"] != 0 and rc["fixed_check"] == 0, (tid, rc)
    assert rc["fixed_check2"] != 0 and rc["feat_check2"] == 0 and rc["feat_check"] == 0, (tid, rc)
    shutil.rmtree(fixed)
    shutil.rmtree(feat)
    task = {"id": tid, "issue": spec["issue"], "issue2": spec["issue2"],
            "files": [r for r, _ in chosen], "bug": {"file": rel, "original": good, "injected": bad},
            "sources": [{"package": s, "anonymized_as": d, "version": v, "license": l,
                         "path": str(DIST / s)} for s, d, v, l in spec["packages"]],
            "oracle_selfcheck_rc": rc}
    msgs = render_messages(task, repo)
    ntok, method = count_tokens("\n".join(m["content"] for m in msgs))
    task.update(prompt_tokens=ntok, token_method=method, prompt_chars=sum(len(m["content"]) for m in msgs))
    assert TOK_MIN <= ntok <= TOK_MAX, f"{tid}: prompt {ntok} tokens outside [{TOK_MIN},{TOK_MAX}]"
    (tdir / "task.json").write_text(json.dumps(task, indent=1) + "\n")
    print(f"{tid}: {len(chosen)} files, {ntok} tokens ({method}), oracle ok")


def main():
    out = HERE / "tasks"
    out.mkdir(exist_ok=True)
    for tid, spec in TASKS.items():
        build(tid, spec, out)


if __name__ == "__main__":
    main()
