"""名称绑定、类型和控制流分析。把绑定编号和静态类型写在语法节点上。"""
from .frontend import BASE, TYPES, Error
from .runtime import Fault, decimal_value

BUILTINS = TYPES | set("显示 输入 尝试输入 尝试整数 尝试小数 计数 添加 移除 复制 键列表".split())


def label(t):
    if isinstance(t, tuple):
        return t[0] + "[" + ", ".join(map(label, t[1:])) + "]"
    return t or "无返回值"


def optional(t):
    return isinstance(t, tuple) and t[0] == "可空"


def match(t, expected, tok):
    if t != expected and not (optional(expected) and t == expected[1]):
        raise Error("E2001", tok, f"需要{label(expected)}，实际为{label(t)}。请检查类型或先判断是否为无。")


def operation(op, a, b, tok):
    if op in ("在", "不在"):
        if b == "文本":
            match(a, b, tok)
            return "布尔"
        if isinstance(b, tuple) and not optional(b):
            match(a, b[1], tok)
            return "布尔"
    if a == b:
        if op in ("==", "!="):
            return "布尔"
        if op in ("<", ">", "<=", ">=") and a in ("文本", "小数", "整数"):
            return "布尔"
        if op in ("且", "或") and a == "布尔":
            return "布尔"
        if op == "+" and a == "文本":
            return a
        if a in ("整数", "小数") and op in ("+", "-", "*", "/"):
            return "小数" if op == "/" else a
        if a == "整数" and op in ("//", "%"):
            return a
    raise Error("E2001", tok, f"{label(a)} 和 {label(b)} 不能直接用 {op} 运算。")


def plain(n):
    while n.tag == "group":
        n = n.args[0]
    return n


def is_null(n):
    return plain(n).tag == "lit" and plain(n).tok.text == "无"


class Checker:
    def __init__(self):
        self.funcs = {}
        self.warnings = []
        self.symbols = {}
        self.reads = set()
        self.result = False

    def bind(self, tok, typ, readonly=False, warn=True):
        name = tok.text
        if name in self.env or name in BUILTINS or name in self.funcs:
            raise Error("E2002", tok, f"「{name}」已被使用，请换一个名字。")
        slot = f"v{len(self.symbols)}"
        self.env[name] = slot
        self.symbols[slot] = (typ, readonly, tok, warn)
        return slot

    def check(self, body):
        for n in body:
            if n.tag == "fn":
                name = n.tok.text
                if name in self.funcs or name in BUILTINS:
                    raise Error("E2002", n.tok, f"「{name}」已有定义。")
                n.slot = f"f{len(self.funcs)}"
                self.funcs[name] = n
        for n in self.funcs.values():
            self.env, self.init, self.present = {}, set(), set()
            self.live = True
            params, self.result, block = n.args
            n.params = [self.bind(tok, typ, warn=False) for tok, typ in params]
            self.init.update(n.params)
            self.block(block)
            if self.live and self.result:
                raise Error("E3002", n.tok, "有些路径没有返回值，请补上返回语句。")
        self.env, self.init, self.present = {}, set(), set()
        self.result, self.live = False, True
        self.block(body)
        for slot, (_, _, tok, warn) in self.symbols.items():
            if warn and slot not in self.reads and tok.text != "_":
                self.warnings.append(Error("W2002", tok, f"「{tok.text}」从未被读取，请核对变量名。"))
        return self.warnings

    def lookup(self, n, read=True):
        name = n.tok.text
        if name not in self.env:
            raise Error("E2003", n.tok, f"找不到变量「{name}」，请检查名称、空格和作用域。")
        n.slot = self.env[name]
        if read:
            if self.live and n.slot not in self.init:
                raise Error("E3001", n.tok, f"「{name}」在某些路径上还没有赋值。")
            self.reads.add(n.slot)
        return self.symbols[n.slot][0]

    def expr(self, n, expected=None, discard=False):
        n.typ = self.infer(n, expected, discard)
        if n.typ is None and not discard:
            raise Error("E2005", n.tok, "这个过程没有返回值，只能单独调用。")
        if expected:
            match(n.typ, expected, n.tok)
        return n.typ

    def infer(self, n, expected, discard):
        tag, tok, args = n.tag, n.tok, n.args
        s = tok.text
        if tag == "group":
            return self.expr(args[0], expected)
        if tag == "lit":
            if s == "无":
                if not optional(expected):
                    raise Error("E2001", tok, "无需要明确的可空类型，如 可空[整数]。")
                return expected
            if tok.kind == "str":
                return "文本"
            if tok.kind == "num":
                if any(c in s for c in ".eE"):
                    try:
                        decimal_value((tok.row, tok.col, tok.end), s)
                    except Fault as e:
                        raise Error("E1006", tok, e.message) from e
                    return "小数"
                return "整数"
            return "布尔"
        if tag == "id":
            typ = self.lookup(n)
            return typ[1] if n.slot in self.present else typ
        if tag == "call":
            return self.call(n)
        if tag in ("list", "dict"):
            kind = "列表" if tag == "list" else "字典"
            if optional(expected):
                expected = expected[1]
            if expected and expected[0] != kind:
                raise Error("E2001", tok, f"需要{label(expected)}，实际为{kind}。")
            if not args and not expected:
                raise Error("E2004", tok, "空容器需要类型，如 声明变量 成绩 为 列表[整数] []。")
            for item in args:
                row = (item,) if tag == "list" else item
                types = tuple(self.expr(x, expected[i+1] if expected else None)
                              for i, x in enumerate(row))
                if tag == "dict" and types[0] not in ("整数", "文本"):
                    raise Error("E2001", tok, "字典键须为整数或文本。")
                if expected is None:
                    expected = (kind, *types)
            return expected
        if tag == "index":
            obj = self.expr(args[0])
            if obj == "文本" or obj[0] == "列表":
                self.expr(args[1], "整数")
                return "文本" if obj == "文本" else obj[1]
            if obj[0] == "字典":
                self.expr(args[1], obj[1])
                return obj[2]
            raise Error("E2001", tok, f"{label(obj)}不能直接使用下标。")
        if tag == "unary":
            t = self.expr(args[0])
            if t not in (("布尔",) if s == "反" else ("整数", "小数")):
                raise Error("E2001", tok, f"{s} 不能作用于{label(t)}。")
            return t
        a, b = args
        if s in ("==", "!=") and (is_null(a) or is_null(b)):
            target, null = (b, a) if is_null(a) else (a, b)
            typ = self.expr(target)
            if plain(target).tag == "id":
                typ = self.symbols[plain(target).slot][0]
            self.expr(null, typ)
            return "布尔"
        left = self.expr(a)
        saved = self.present.copy()
        if s in ("且", "或"):
            self.refine(a, s == "且")
        right = self.expr(b)
        self.present = saved
        return operation(s, left, right, tok)

    def refine(self, node, truth):
        n = plain(node)
        if n.tag == "unary" and n.tok.text == "反":
            self.refine(n.args[0], not truth)
        if n.tag != "binary":
            return
        a, b = map(plain, n.args)
        op = n.tok.text
        if (op == "且" and truth) or (op == "或" and not truth):
            self.refine(a, truth)
            self.refine(b, truth)
        if op in ("==", "!=") and (is_null(a) or is_null(b)):
            target = b if is_null(a) else a
            if target.tag == "id":
                if truth == (op == "!="):
                    self.present.add(target.slot)
                else:
                    self.present.discard(target.slot)

    def call(self, n):
        name, args = n.tok.text, n.args
        fn = self.funcs.get(name)
        if not fn and name not in BUILTINS and name not in self.env:
            raise Error("E2003", n.tok, f"没有名为「{name}」的函数。")
        arity = len(fn.args[0]) if fn else (0 if name in ("输入", "尝试输入") else
                                          2 if name in ("添加", "移除") else 1)
        if len(args) != arity or name in self.env or name in ("布尔", "列表", "字典"):
            raise Error("E2006", n.tok, f"无法这样调用「{name}」，请核对函数名和参数个数。")
        if fn:
            n.slot = fn.slot
            for arg, (_, typ) in zip(args, fn.args[0]):
                self.expr(arg, typ)
            return fn.args[1]
        if name == "输入":
            return "文本"
        if name.startswith("尝试"):
            if args:
                self.expr(args[0], "文本")
            return ("可空", {"尝试输入": "文本", "尝试整数": "整数", "尝试小数": "小数"}[name])
        x = self.expr(args[0])
        if name in ("显示", "文本") and x in BASE:
            return None if name == "显示" else "文本"
        if name in ("整数", "小数") and x in ("整数", "小数", "文本"):
            return name
        if name == "计数" and (x == "文本" or x[0] in ("列表", "字典")):
            return "整数"
        if name == "复制" and x[0] in ("列表", "字典"):
            return x
        if name == "键列表" and x[0] == "字典":
            return ("列表", x[1])
        if x[0] == "列表" and name in ("添加", "移除"):
            self.expr(args[1], x[1] if name == "添加" else "整数")
            return None if name == "添加" else x[1]
        raise Error("E2001", n.tok, f"「{name}」不能直接处理{label(x)}。")

    def assign(self, n):
        left, value = n.args
        op = n.tok.text
        if left.tag == "id":
            if op == "=" and left.tok.text not in self.env:
                typ = self.expr(value)
                left.slot = self.bind(left.tok, typ)
            else:
                typ = self.lookup(left, op != "=")
                if self.symbols[left.slot][1]:
                    raise Error("E2002", left.tok, "循环变量不能重新赋值。")
                if op == "=":
                    self.expr(value, typ)
            self.init.add(left.slot)
            self.present.discard(left.slot)
        else:
            typ = self.expr(left)
            if left.args[0].typ == "文本":
                raise Error("E2001", left.tok, "不能修改文本的某个字符。")
            if op == "=":
                self.expr(value, typ)
        if op != "=":
            match(operation(op[:-1], typ, self.expr(value), n.tok), typ, n.tok)

    def block(self, body, loop=False):
        outer = self.env.copy()
        for n in body:
            tag, t, a = n.tag, n.tok, n.args
            if tag == "decl":
                typ, value = a
                if value:
                    self.expr(value, typ)
                n.slot = self.bind(t, typ)
                if value:
                    self.init.add(n.slot)
            elif tag == "set":
                self.assign(n)
            elif tag == "do":
                if self.expr(a[0], discard=True):
                    self.warnings.append(Error("W2001", t, "调用的返回值未使用。"))
            elif tag == "if":
                before, exits = (self.init.copy(), self.live), []
                remaining = self.present.copy()
                branches, other = a
                for test, child in [*branches, (None, other)]:
                    self.init, self.live = before[0].copy(), before[1]
                    self.present = remaining.copy()
                    if test:
                        self.expr(test, "布尔")
                        self.refine(test, False)
                        remaining, self.present = self.present, remaining.copy()
                        self.refine(test, True)
                    self.block(child, loop)
                    if self.live:
                        exits.append((self.init, self.present))
                self.live = bool(exits)
                if exits:
                    self.init = set.intersection(*(i for i, _ in exits))
                    self.present = set.intersection(*(p for _, p in exits))
            elif tag in ("each", "range", "while"):
                saved = self.env.copy(), self.init.copy(), self.live
                if tag == "while":
                    self.present.clear()
                    self.expr(a[0], "布尔")
                    self.refine(a[0], True)
                else:
                    if tag == "each":
                        x = self.expr(a[0])
                        if x != "文本" and x[0] not in ("列表", "字典"):
                            raise Error("E2001", t, "只能遍历文本、列表或字典。")
                        typ = "文本" if x == "文本" else x[1]
                    else:
                        for edge in a[:-1]:
                            if edge:
                                self.expr(edge, "整数")
                        typ = "整数"
                    self.present.clear()
                    n.slot = self.bind(t, typ, readonly=True, warn=False)
                    self.init.add(n.slot)
                self.block(a[-1], True)
                self.env, self.init, self.live = saved
                self.present.clear()
            elif tag in ("跳出", "继续", "返回"):
                if (tag == "返回" and self.result is False) or (tag != "返回" and not loop):
                    raise Error("E3003", t, f"这里不能使用「{tag}」。")
                if tag == "返回":
                    if bool(a) != bool(self.result):
                        raise Error("E3002", t, "请核对返回类型及返回值。")
                    if a:
                        self.expr(a[0], self.result)
                self.live = False
        self.env = outer
