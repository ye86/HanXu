"""从经过静态检查的树生成 Python。生成名只使用绑定编号。"""
from pathlib import Path
from . import runtime
from .frontend import Parser, Error
from .checker import Checker


def pos(t):
    return (t.row, t.col, t.end)


class Emitter:
    def __init__(self):
        self.lines = ["def _program(rt):"]
        self.level = 1
        self.mapping = {}
        self.current = None

    def line(self, code):
        self.lines.append("    "*self.level + code)
        self.mapping[len(self.lines)] = pos(self.current)

    def expr(self, n):
        t, a, tag = n.tok, n.args, n.tag
        p, op = pos(t), t.text
        if tag == "lit":
            if t.kind == "str":
                return ascii(t.value)
            if t.kind == "num":
                return f"integer({op!r})" if n.typ == "整数" else f"decimal_value({p}, {op!r})"
            return {"真": "True", "假": "False", "无": "None"}[op]
        if tag == "id":
            return n.slot
        if tag == "group":
            return self.expr(a[0])
        if tag == "dict":
            result = "{}"
            for key, value in a:
                result = f"insert({pos(key.tok)}, {result}, {self.expr(key)}, {self.expr(value)})"
            return result
        args = [self.expr(x) for x in a]
        if tag == "call":
            if hasattr(n, "slot"):
                return f"{n.slot}({', '.join(args)})"
            return "rt.call(" + ", ".join([str(p), repr(op), *args]) + ")"
        if tag == "list":
            return "[" + ", ".join(args) + "]"
        if tag == "index":
            return f"read_at({p}, {args[0]}, {args[1]})"
        if tag == "unary":
            x = args[0]
            return {"反": f"(not {x})", "+": x, "-": f"negate({x})"}[op]
        x, y = args
        if op in ("且", "或"):
            return f"({x} {'and' if op == '且' else 'or'} {y})"
        return f"binary({p}, {op!r}, {x}, {y})"

    def nested(self, body):
        self.level += 1
        self.block(body)
        self.level -= 1

    def assign(self, n):
        left, right = n.args
        op = n.tok.text
        value = self.expr(right)
        if left.tag == "index":
            obj, key = left.args
            p = pos(left.tok)
            self.line(f"_obj, _key = {self.expr(obj)}, {self.expr(key)}")
            old = f"read_at({p}, _obj, _key)"
        else:
            old = left.slot
        if op != "=":
            value = f"binary({pos(n.tok)}, {op[:-1]!r}, {old}, {value})"
        if left.tag == "index":
            self.line(f"write_at({p}, _obj, _key, {value})")
        else:
            self.line(f"{left.slot} = {value}")

    def block(self, body):
        for n in body:
            self.current = n.tok
            p, tag, a = pos(n.tok), n.tag, n.args
            if tag == "fn":
                continue
            self.line(f"rt.tick({p})")
            if tag == "decl" and a[1]:
                self.line(f"{n.slot} = {self.expr(a[1])}")
            elif tag == "set":
                self.assign(n)
            elif tag == "do":
                self.line(self.expr(a[0]))
            elif tag in ("跳出", "继续", "跳过"):
                self.line({"跳出": "break", "继续": "continue", "跳过": "pass"}[tag])
            elif tag == "返回":
                self.line("return " + (self.expr(a[0]) if a else "None"))
            elif tag == "if":
                for i, (test, child) in enumerate(a[0]):
                    self.current = test.tok
                    self.line(f"{'elif' if i else 'if'} {self.expr(test)}:")
                    self.nested(child)
                if a[1]:
                    self.current = n.tok
                    self.line("else:")
                    self.nested(a[1])
            elif tag in ("range", "while", "each"):
                if tag == "while":
                    self.line(f"while {self.expr(a[0])}:")
                else:
                    if tag == "range":
                        edges = ", ".join(self.expr(x) if x else "1" for x in a[:-1])
                        seq = f"inclusive({p}, {edges})"
                    else:
                        seq = f"list({self.expr(a[0])})"
                    self.line(f"for {n.slot} in {seq}:")
                self.nested(a[-1])

    def generate(self, body):
        for n in body:
            if n.tag == "fn":
                self.current = n.tok
                self.line(f"def {n.slot}({', '.join(n.params)}):")
                self.nested(n.args[-1])
        self.block(body)
        if len(self.lines) == 1:
            self.lines.append("    pass")
        return "\n".join(self.lines) + "\n"


class Program:
    def __init__(self, source):
        self.source = source
        self.parser = Parser(source)
        tree = self.parser.parse()
        self.warnings = Checker().check(tree)
        self.emitter = Emitter()
        self.code = self.emitter.generate(tree)
        try:
            self.compiled = compile(self.code, "<汉序>", "exec")
        except (SyntaxError, RecursionError) as exc:
            raise Error("E5901", self.parser.seq[0], "超出 Python 后端的嵌套或表达式限制。") from exc

    def run(self, stdin, stdout, limit=100000):
        env = vars(runtime).copy()
        exec(self.compiled, env)
        runtime.execute(env["_program"], stdin, stdout, limit)

    def export(self, filename, limit=100000):
        root = Path(runtime.__file__).resolve().parents[1]
        notice = (root / "LICENSE").read_text(encoding="utf-8")
        header = "".join("# " + line + "\n" for line in notice.splitlines())
        header += Path(runtime.__file__).read_text(encoding="utf-8") + "\n\n"
        start = header.count("\n")
        locations = {start+i: p for i, p in self.emitter.mapping.items()}
        return header + self.code + f'''
# 生成行号对应原文件的行、起始列、右开结束列
SOURCE = {ascii(str(filename))}
HANXU_SOURCE = {ascii(self.source)}
HANXU_LIMIT = {limit!r}
SOURCE_MAP = {locations!r}
if __name__ == "__main__":
    streams()
    try:
        execute(_program, sys.stdin, sys.stdout, {limit!r})
    except Fault as exc:
        print(SOURCE, exc, file=sys.stderr)
        sys.exit(2)
'''
