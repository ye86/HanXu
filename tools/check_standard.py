"""Check the standard package's structure, not Hanxu program semantics."""
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hanxu import VERSION
sys.stdout.reconfigure(encoding="utf8")
errors = []


def require(condition, message):
    if not condition:
        errors.append(message)


spec = (ROOT / "docs/spec/汉序语言标准-0.1.md").read_text(encoding="utf-8")
rule_list = re.findall(r"\*\*(HX-\d{3})\s", spec)
rules = set(rule_list)
require(len(rules) == len(rule_list), "Duplicate normative rule IDs")
codes = set(re.findall(r"^\| ([EW]\d{4}) \|", spec, re.M))
data = json.loads((ROOT / "conformance/cases.json").read_text(encoding="utf-8"))
require(data["standard"] == VERSION, "Wrong case version")
for path in [ROOT / "README.md", ROOT / "grammar/hanxu.ebnf",
             *(ROOT / "docs/spec").glob("*-0.1.md")]:
    require(VERSION in path.read_text(encoding="utf8"), f"Version mismatch in {path}")
require(data["status"] == "expected-behavior-only", "Case status must not imply executed tests")
seen = set()
covered = set()
files = set()
for case in data["cases"]:
    cid = case["id"]
    require(cid not in seen, f"Duplicate case: {cid}")
    seen.add(cid)
    require(bool(case["rules"]), f"No rule references: {cid}")
    for rule in case["rules"]:
        require(rule in rules, f"Unknown rule {rule}: {cid}")
        covered.add(rule)
    require(("file" in case) != ("source" in case), f"Need exactly one source: {cid}")
    if "file" in case:
        path = ROOT / case["file"]
        require(path.is_file(), f"Missing source: {cid}")
        files.add(case["file"])
    kind = case["kind"]
    require(kind in {"run", "compile_error", "runtime_error", "format"}, f"Unknown kind: {cid}")
    if kind in {"compile_error", "runtime_error"}:
        require(case.get("code") in codes, f"Unknown diagnostic: {cid}")
    require(set(case.get("warnings", [])) <= codes, f"Unknown warning: {cid}")
    if kind in {"run", "runtime_error"}:
        require(isinstance(case.get("stdout"), str), f"Missing stdout: {cid}")
    if kind == "format":
        require(isinstance(case.get("formatted"), str), f"Missing formatted value: {cid}")

examples = {p.relative_to(ROOT).as_posix() for p in (ROOT / "examples").glob("*.hx")}
require(files == examples, "Example/case file list differs")
for rel in examples:
    raw = (ROOT / rel).read_bytes()
    require(b"\r" not in raw and b"\t" not in raw, f"Nonstandard whitespace: {rel}")
    require(raw.endswith(b"\n"), f"No final newline: {rel}")
    raw.decode("utf-8")

for path in [*ROOT.glob("*.md"), ROOT / "conformance/README.md", *sorted((ROOT / "docs").rglob("*.md"))]:
    text = path.read_text(encoding="utf-8")
    for target in re.findall(r"\]\(([^)]+)\)", text):
        if "://" in target or target.startswith("#"):
            continue
        require((path.parent / target.split("#")[0]).exists(), f"Broken link in {path.name}: {target}")
    for rule in re.findall(r"\bHX-\d{3}\b", text):
        require(rule in rules, f"Unknown rule in {path.name}: {rule}")

grammar = (ROOT / "grammar/hanxu.ebnf").read_text(encoding="utf-8")
grammar = re.sub(r"\(\*.*?\*\)", "", grammar, flags=re.S)
grammar = re.sub(r'"[^"\n]*"', '""', grammar)
definitions = re.findall(r"^([a-z_]+)\s*=", grammar, flags=re.M)
require(len(definitions) == len(set(definitions)), "Duplicate grammar definition")
references = set(re.findall(r"\b[a-z_]+\b", grammar))
require(references <= set(definitions), f"Undefined grammar references: {references - set(definitions)}")
tokens = set(re.findall(r"\b[A-Z]+\b", grammar))
require(tokens <= {"NL", "INDENT", "DEDENT", "EOF", "IDENT", "INT", "DECIMAL", "STRING"}, "Unknown lexical token")
require(grammar.count(";") == len(definitions), "Grammar statement terminators mismatch")

if errors:
    print("FAILED structural checks:")
    for error in errors:
        print("-", error)
    sys.exit(1)
print(f"PASS structural checks: {len(rules)} rules, {len(seen)} cases, {len(examples)} examples, {len(definitions)} EBNF productions.")
print(f"Rules referenced by starter cases: {len(covered)}/{len(rules)}.")
print("Not referenced by starter cases:", ", ".join(sorted(rules - covered)))
print("Structure only. Run tools/verify.py for executable cases.")
