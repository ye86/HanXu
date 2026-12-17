"""Run the conformance manifest against both execution paths."""
import io
import json
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hanxu import VERSION
from hanxu.compiler import Program
from hanxu.frontend import Error
from hanxu.runtime import Fault


def normalized(program):
    return [(t.kind if t.kind not in {"kw", "op"} else "symbol",
             t.value if t.kind == "str" else t.text)
            for t in program.parser.tokens]


def check(case, exported):
    out = io.StringIO()
    inp = io.StringIO(case.get("stdin", ""))
    source = case["source"] if "source" in case else (ROOT/case["file"]).read_bytes().decode()
    kind = case["kind"]
    code = None
    location = None
    try:
        program = Program(source)
        if not exported and kind != "compile_error":
            formatted = program.parser.formatted()
            parsed = Program(formatted)
            if (formatted != case.get("formatted", formatted) or parsed.parser.formatted() != formatted
                    or normalized(program) != normalized(parsed)):
                raise AssertionError(repr(formatted))
            if kind == "format":
                return
        warnings = [w.code for w in program.warnings]
        if "warnings" in case and case["warnings"] != warnings:
            raise AssertionError(warnings)
        if exported:
            scope = {"__name__": "example"}
            exec(compile(program.export(case["id"]), "<export>", "exec"), scope)
            try:
                scope["execute"](scope["_program"], inp, out, 100000)
            except scope["Fault"] as exc:
                raise Fault(exc.code, exc.pos, exc.message) from exc
        else:
            program.run(inp, out)
        actual = "run"
    except Error as exc:
        actual, code = "compile_error", exc.code
        location = [exc.token.row, exc.token.col, exc.token.end]
    except Fault as exc:
        actual, code, location = "runtime_error", exc.code, list(exc.pos)
    if (actual, code, out.getvalue()) != (kind, case.get("code"), case.get("stdout", "")):
        raise AssertionError((actual, code, out.getvalue()))
    if "span" in case and case["span"] != location:
        raise AssertionError(location)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    data = json.loads((ROOT/"conformance/cases.json").read_text(encoding="utf8"))
    cases = data["cases"]
    failed = 0
    for case in cases:
        try:
            check(case, False)
            if case["kind"] in ("run", "runtime_error"):
                check(case, True)
        except Exception as exc:
            print(case["id"], repr(exc))
            failed += 1
    print(VERSION, len(cases)-failed, "/", len(cases), dict(Counter(c["kind"] for c in cases)))
    sys.exit(int(bool(failed) or data["standard"] != VERSION))
