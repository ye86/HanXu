"""汉序 0.1 运行支持。可随生成的 Python 文件独立使用。"""
import decimal as dec
import operator
import re
import sys


class Fault(Exception):
    def __init__(self, code, pos, message):
        self.code, self.pos, self.message = code, pos, message
        super().__init__(f"{code} {pos[0]}:{pos[1]} {message}")


def digits(n):
    if n < 0:
        return "-" + digits(-n)
    if n < 10**18:
        return str(n)
    parts = []
    while n:
        n, part = divmod(n, 10**18)
        parts.append(f"{part:018}")
    return "".join(reversed(parts)).lstrip("0")


def integer(s):
    raw = s.lstrip("+-")
    n = 0
    for i in range(0, len(raw), 18):
        chunk = raw[i:i+18]
        n = n * (10**len(chunk)) + int(chunk)
    return -n if s.startswith("-") else n


def display(x):
    if isinstance(x, bool):
        return "真" if x else "假"
    if isinstance(x, int):
        return digits(x)
    if isinstance(x, dec.Decimal):
        s = format(x, "f")
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        return s if "." in s else s + ".0"
    return x


def decimal_value(pos, x, y=None, op=None):
    ctx = dec.Context(prec=28, rounding=dec.ROUND_HALF_EVEN, Emin=-99999, Emax=99999,
                      traps=[dec.Overflow, dec.InvalidOperation, dec.Underflow])
    try:
        if op:
            z = {"/": ctx.divide, "*": ctx.multiply, "+": ctx.add, "-": ctx.subtract}[op](x, y)
        else:
            z = ctx.plus(dec.Decimal(x))
        if z.is_finite() and (not z or -999 <= z.adjusted() <= 999):
            return z if z else dec.Decimal(0)
    except (dec.DecimalException, ValueError, OverflowError):
        pass
    raise Fault("E5004", pos, "小数超出可表示范围。")


def numeric(pos, raw, as_int):
    pattern = r"[+-]?(?:0|[1-9][0-9]*)"
    if not as_int:
        pattern += r"(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?"
    if not re.fullmatch(pattern, raw):
        raise Fault("E5008", pos, "文本不符合数字格式。可用尝试整数或尝试小数检查。")
    return integer(raw) if as_int else decimal_value(pos, raw)


OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "//": operator.floordiv,
       "%": operator.mod, "==": operator.eq, "!=": operator.ne, "<": operator.lt,
       ">": operator.gt, "<=": operator.le, ">=": operator.ge,
       "在": lambda a, b: a in b, "不在": lambda a, b: a not in b}


def binary(pos, op, a, b):
    if op in ("/", "//", "%") and b == 0:
        raise Fault("E5001", pos, "除数不能为零。")
    if op == "/" or (isinstance(a, dec.Decimal) and op in ("+", "-", "*")):
        return decimal_value(pos, a, b, op)
    return OPS[op](a, b)


def negate(x):
    return x.copy_negate() if isinstance(x, dec.Decimal) and x else -x if x else x


def offset(pos, obj, key):
    if isinstance(obj, dict):
        return key
    if not 1 <= key <= len(obj):
        raise Fault("E5002", pos, f"下标 {digits(key)} 越界，长度为 {len(obj)}，首项下标为 1。")
    return key - 1


def read_at(pos, obj, key):
    if isinstance(obj, dict) and key not in obj:
        raise Fault("E5003", pos, "字典中没有这个键，请先用「在」判断。")
    return obj[offset(pos, obj, key)]


def write_at(pos, obj, key, value):
    obj[offset(pos, obj, key)] = value


def insert(pos, obj, key, value):
    if key in obj:
        raise Fault("E5005", pos, "字典里重复写了同一个键。")
    obj[key] = value
    return obj


def inclusive(pos, start, stop, step):
    if not step:
        raise Fault("E5006", pos, "循环步长不能为零。")
    return range(start, stop + (1 if step > 0 else -1), step)


class Runtime:
    def __init__(self, stdin, stdout, limit=None):
        self.stdin, self.stdout, self.left = stdin, stdout, limit
        self.pos = (1, 1, 1)

    def tick(self, pos):
        self.pos = pos
        if self.left is not None:
            self.left -= 1
            if self.left < 0:
                raise Fault("E5901", pos, "超过本次执行的语句上限，请检查循环条件。")

    def call(self, pos, name, *args):
        self.pos = pos
        if name == "显示":
            self.stdout.write(display(args[0]) + "\n")
            self.stdout.flush()
            return
        if name in ("输入", "尝试输入"):
            line = self.stdin.readline()
            if not line:
                if name == "尝试输入":
                    return None
                raise Fault("E5007", pos, "输入已经结束。")
            return line[:-2] if line.endswith("\r\n") else line.removesuffix("\n")
        x = args[0]
        if name == "文本":
            return display(x)
        if name in ("整数", "小数", "尝试整数", "尝试小数"):
            if isinstance(x, str):
                try:
                    return numeric(pos, x, name.endswith("整数"))
                except Fault:
                    if name.startswith("尝试"):
                        return None
                    raise
            return int(x) if name == "整数" else decimal_value(pos, x)
        if name == "计数":
            return len(x)
        if name == "添加":
            return x.append(args[1])
        if name == "移除":
            return x.pop(offset(pos, x, args[1]))
        if name == "复制":
            return x.copy()
        if name == "键列表":
            return list(x)
        raise AssertionError(name)


def execute(main, stdin, stdout, limit):
    rt = Runtime(stdin, stdout, limit)
    try:
        main(rt)
    except (OSError, UnicodeError, MemoryError, RecursionError, KeyboardInterrupt) as exc:
        raise Fault("E5901", rt.pos, "资源限制、运行取消或输入输出错误。") from exc


def streams():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", newline="\n")
