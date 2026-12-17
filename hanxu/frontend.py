"""汉序 0.1 的源位置、词法、格式化和递归下降解析。"""
from dataclasses import dataclass
import re
import unicodedata as ud

WORDS = set("""声明变量 为 函数 返回 时 另外 否则 循环 从 到 步长 在 当 跳出 继续 跳过
且 或 反 整除 等于 不等于 大于 小于 大于等于 小于等于 不在 真 假 整数 小数 布尔 文本
列表 字典 类 自己 初始化 尝试 捕获 善后 抛出 导入 无 可空""".split())
ALIAS = dict(zip("整除 等于 不等于 大于 小于 大于等于 小于等于".split(), "// == != > < >= <=".split()))
FULL = str.maketrans("：，（）【】｛｝", ":,()[]{}")
INT = r"(?:0|[1-9][0-9]*)"
NUMBER = re.compile(INT + r"(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
SYMBOL = re.compile(r"//=?|[+*/%=<>!-]=|[+*/%=<>(){}\[\],:-]")
PREC = {op: n for n, group in enumerate(
    ("或", "且", "", "== != < <= > >= 在 不在", "+ -", "* / // %"), 1)
    for op in group.split()}
ASSIGN = {"=", "+=", "-=", "*=", "/=", "//=", "%="}
BASE = {"整数", "小数", "文本", "布尔"}
TYPES = BASE | {"列表", "字典", "可空"}
ESC = {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", "'": "'", '"': '"'}
REVERSE = {v: "\\" + k for k, v in ESC.items() if k != "'"}


@dataclass(frozen=True)
class Token:
    kind: str
    text: str
    row: int
    col: int
    end: int
    value: str = ""


class Error(Exception):
    def __init__(self, code, token, message):
        self.code, self.token, self.message = code, token, message
        super().__init__(f"{code} {token.row}:{token.col} {message}")

    def render(self, name, source):
        t = self.token
        lines = source.removeprefix("\ufeff").split("\n")
        line = lines[t.row - 1].rstrip("\r") if t.row <= len(lines) else ""
        return (f"{name}({t.row},{t.col}–{t.row},{t.end}) {self.code} {self.message}\n"
                f"    {line}")


def quote(s):
    return '"' + "".join(REVERSE.get(c, f"\\u{{{ord(c):X}}}" if ord(c) < 32 or ord(c) == 127
                                      else c) for c in s) + '"'


def string(line, i, row):
    start, sep = i, line[i]
    i += 1
    result = []
    while i < len(line):
        c = line[i]
        if c == sep:
            return i + 1, "".join(result)
        if c == "\\":
            if line[i+1:i+2] in ESC:
                result.append(ESC[line[i+1]])
                i += 2
                continue
            m = re.match(r"\\u\{([0-9a-fA-F]{1,6})\}", line[i:])
            if m:
                number = int(m[1], 16)
                if number <= 0x10ffff and not 0xd800 <= number <= 0xdfff:
                    result.append(chr(number))
                    i += len(m[0])
                    continue
            raise Error("E1005", Token("", c, row, i+1, i+2), "转义无效。反斜杠本身请写成两个反斜杠。")
        if ord(c) < 32 or ord(c) == 127:
            raise Error("E1005", Token("", c, row, i+1, i+2), "控制字符需要转义。")
        result.append(c)
        i += 1
    raise Error("E1004", Token("", sep, row, start+1, start+2), f"文本未结束，请补上半角 {sep}")


def xid(c):
    # Exclude invisible XID continuations, including variation selectors.
    n = ord(c)
    return not (n in (0x34f, 0x115f, 0x1160, 0x3164, 0xffa0)
                or 0x17b4 <= n <= 0x17b5 or 0x180b <= n <= 0x180f
                or 0xfe00 <= n <= 0xfe0f or 0xe0100 <= n <= 0xe01ef
                or ud.category(c) == "Cf")


def lex(source):
    tokens, groups, depth = [], [], 0
    lines = source.removeprefix("\ufeff").replace("\r\n", "\n").split("\n")
    for row, line in enumerate(lines, 1):
        def emit(kind, text, a, b, value=""):
            tokens.append(Token(kind, text, row, a+1, b+1, value))

        if "\r" in line:
            i = line.index("\r")
            raise Error("E1001", Token("", "", row, i+1, i+2), "换行请用 LF 或 CRLF。")
        i = len(line) - len(line.lstrip(" "))
        if i == len(line):
            continue
        if line[i] == "#":
            emit("comment", line[i:], i, len(line))
            continue
        if not groups:
            if i % 4 or i > depth + 4 or (i > depth and not any(t.kind == "nl" for t in tokens)):
                raise Error("E1003", Token("", "", row, 1, i+1), "每层缩进用四个空格。")
            if i > depth:
                emit("indent", "", 0, i)
            for _ in range(i, depth, 4):
                emit("dedent", "", i, i)
            depth = i
        while i < len(line):
            c, start = line[i], i
            if c == " ":
                i += 1
                continue
            if c == "#":
                emit("comment", line[i:], i, len(line))
                break
            if c in "'\"":
                i, value = string(line, i, row)
                emit("str", line[start:i], start, i, value)
                continue
            loc = Token("", c, row, i+1, i+2)
            if c in "“”‘’":
                raise Error("E1004", loc, "文本外层请用成对的半角引号，如 \"张三\"。")
            if c.isspace():
                raise Error("E1003", loc, "代码间隔和缩进只用半角空格。")
            if "0" <= c <= "9":
                i = NUMBER.match(line, i).end()
                if i < len(line) and ("_"+line[i]).isidentifier():
                    raise Error("E1002", loc, "数字格式不完整或缺少词间空格。")
                emit("num", line[start:i], start, i)
                continue
            if c.isidentifier() and xid(c):
                i += 1
                while i < len(line) and ("_"+line[i]).isidentifier() and xid(line[i]):
                    i += 1
                name = ud.normalize("NFC", line[start:i])
                if name.startswith("__"):
                    raise Error("E2002", loc, "双下划线开头的名字保留给实现。")
                emit("kw" if name in WORDS else "id", ALIAS.get(name, name), start, i)
                continue
            m = SYMBOL.match(line, i)
            op = m[0] if m else c.translate(FULL)
            if not m and c == op:
                raise Error("E1002", loc, f"无法识别字符 {c!r}。")
            i += len(op)
            if op in "([{":
                groups.append((op, loc))
            elif op in ")]}":
                if not groups or groups.pop()[0] != dict(zip(")]}", "([{"))[op]:
                    raise Error("E1002", loc, "左右括号不匹配。")
            emit("op", op, start, i)
        if not groups:
            emit("nl", "", len(line), len(line))
    if groups:
        raise Error("E1002", groups[-1][1], "括号没有闭合。")
    for _ in range(0, depth, 4):
        emit("dedent", "", len(line), len(line))
    emit("end", "", len(line), len(line))
    return tokens


@dataclass
class Node:
    tag: str
    tok: Token
    args: tuple


class Parser:
    def __init__(self, source):
        self.tokens = lex(source)
        self.seq = [t for t in self.tokens if t.kind != "comment"]
        self.pos = 0
        self.unary = set()
        self.initializers = set()

    @property
    def t(self):
        return self.seq[self.pos]

    def take(self, text=None, kind=None):
        t = self.t
        if (text is not None and t.text != text) or (kind and t.kind != kind):
            expected = text or dict(id="名称", nl="换行", indent="四空格缩进的代码块").get(kind, kind)
            code = "E1003" if kind == "indent" or t.kind == "indent" else "E1002"
            raise Error(code, t, f"这里需要{expected}，遇到{t.text or '行尾或块边界'}。")
        self.pos += 1
        return t

    def accept(self, text):
        if self.t.text == text:
            return self.take()
        return None

    def parse(self):
        body = []
        while self.t.kind != "end":
            body.append(self.statement(True))
        return body

    def block(self):
        self.take(":")
        self.take(kind="nl")
        self.take(kind="indent")
        body = [self.statement()]
        while self.t.kind != "dedent":
            body.append(self.statement())
        self.take()
        return body

    def typ(self):
        t = self.t
        if t.text not in TYPES:
            raise Error("E1002", t, "这里需要类型名。")
        name = self.take().text
        if name in BASE:
            return name
        self.take("[")
        inner = self.typ()
        if name == "字典":
            if inner not in ("整数", "文本"):
                raise Error("E1002", t, "字典键须为整数或文本。")
            self.take(",")
            result = (name, inner, self.typ())
        else:
            if name == "可空" and inner[0] == "可空":
                raise Error("E2001", t, "无需嵌套可空类型。")
            result = (name, inner)
        self.take("]")
        return result

    def series(self, close, read):
        items = []
        while self.t.text != close:
            items.append(read())
            if not self.accept(","):
                break
        self.take(close)
        return items

    def param(self):
        name = self.take(kind="id")
        self.take("为")
        return name, self.typ()

    def statement(self, top=False):
        t = self.t
        if top and self.accept("函数"):
            name = self.take(kind="id")
            self.take("(")
            params = self.series(")", self.param)
            ret = self.typ() if self.accept("返回") else None
            return Node("fn", name, (params, ret, self.block()))
        if self.accept("循环"):
            if self.accept("当"):
                return Node("while", t, (self.expr(), self.block()))
            var = self.take(kind="id")
            if self.accept("在"):
                return Node("each", var, (self.expr(), self.block()))
            start = self.expr() if self.accept("从") else None
            self.take("到")
            stop = self.expr()
            step = self.expr() if self.accept("步长") else None
            return Node("range", var, (start, stop, step, self.block()))
        if self.accept("声明变量"):
            name = self.take(kind="id")
            self.take("为")
            typ = self.typ()
            if self.t.kind != "nl":
                self.initializers.add(self.t)
            node = Node("decl", name, (typ, None if self.t.kind == "nl" else self.expr()))
        elif t.text in ("跳出", "继续", "跳过", "返回"):
            self.take()
            node = Node(t.text, t, (self.expr(),) if t.text == "返回" and self.t.kind != "nl" else ())
        else:
            left = self.expr()
            if self.accept("时"):
                branches = [(left, self.block())]
                while self.accept("另外"):
                    test = self.expr()
                    self.take("时")
                    branches.append((test, self.block()))
                fallback = self.block() if self.accept("否则") else []
                return Node("if", t, (branches, fallback))
            if self.t.text in ASSIGN:
                root = left
                while root.tag == "index":
                    root = root.args[0]
                if root.tag != "id":
                    raise Error("E1002", t, "赋值左侧应为变量或变量下标。")
                node = Node("set", self.take(), (left, self.expr()))
            elif left.tag == "call":
                node = Node("do", t, (left,))
            else:
                raise Error("E1002", t, "这里需要赋值或调用。条件后请加「时:」。")
        self.take(kind="nl")
        return node

    def entry(self):
        key = self.expr()
        self.take(":")
        return key, self.expr()

    def expr(self, minimum=1):
        t = self.t
        op = t.text
        if op in ("+", "-", "反"):
            if op == "反" and minimum > 3:
                raise Error("E1002", t, "请用括号包围逻辑取反。")
            self.unary.add(self.take())
            left = Node("unary", t, (self.expr(3 if op == "反" else 7),))
        else:
            if self.accept("("):
                left = Node("group", t, (self.expr(),))
                self.take(")")
            elif self.accept("["):
                left = Node("list", t, tuple(self.series("]", self.expr)))
            elif self.accept("{"):
                left = Node("dict", t, tuple(self.series("}", self.entry)))
            elif t.kind in ("str", "num") or op in ("真", "假", "无"):
                left = Node("lit", self.take(), ())
            elif t.kind == "id" or op in TYPES - {"可空"}:
                self.take()
                if self.accept("("):
                    left = Node("call", t, tuple(self.series(")", self.expr)))
                elif t.kind == "id":
                    left = Node("id", t, ())
                else:
                    raise Error("E1002", t, "类型名不能单独作值。")
            else:
                raise Error("E1002", t, "这里需要一个值、变量或函数调用。")
            while bracket := self.accept("["):
                left = Node("index", bracket, (left, self.expr()))
                self.take("]")
        compared = False
        while (level := PREC.get(self.t.text, 0)) >= minimum:
            op = self.take()
            if level == 4 and compared:
                raise Error("E1002", op, "比较不能连写，请用「且」连接两个比较。")
            compared |= level == 4
            left = Node("binary", op, (left, self.expr(level+1)))
        return left

    def formatted(self):
        lines, prev = {}, None
        for t in self.tokens:
            if t.kind in {"nl", "indent", "dedent", "end"}:
                continue
            s = quote(t.value) if t.kind == "str" else t.text
            if t.row not in lines:
                lines[t.row] = " " * (t.col-1)
            else:
                tight = (s in {")", "]", "}", ",", ":"} or prev.text in {"(", "[", "{"}
                         or (prev in self.unary and prev.text != "反")
                         or (s == "(" and (prev.kind == "id" or prev.text in TYPES))
                         or (s == "[" and (prev.kind in {"id", "str", "num"} or
                                           prev.text in {"]", ")", "}", "列表", "字典", "可空"})))
                if t.kind == "comment":
                    lines[t.row] += "  "
                elif not tight or t in self.initializers:
                    lines[t.row] += " "
            lines[t.row] += s
            prev = t
        return "\n".join(lines.get(i, "") for i in range(1, max(lines, default=0)+1)) + "\n"
