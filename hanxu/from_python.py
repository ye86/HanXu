"""受限教学翻译。只处理可静态确定的整数、文本、布尔和简单控制流。"""
import ast
from .frontend import quote, WORDS
from .checker import BUILTINS
from .compiler import Program
from .runtime import digits

OPS = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.FloorDiv: "//", ast.Mod: "%",
       ast.Eq: "==", ast.NotEq: "!=", ast.Lt: "<", ast.LtE: "<=",
       ast.Gt: ">", ast.GtE: ">="}


class Unsupported(ValueError):
    def __init__(self, node, reason):
        super().__init__(f"第 {getattr(node, 'lineno', 1)} 行无法保证等价。{reason}")


class Translator:
    def __init__(self):
        self.types = {}
        self.lines = []

    def expr(self, node):
        if isinstance(node, ast.Constant):
            v = node.value
            if type(v) is bool:
                return ("真" if v else "假"), bool
            if type(v) is int:
                return digits(v), int
            if isinstance(v, str) and not any(0xd800 <= ord(c) <= 0xdfff for c in v):
                return quote(v), str
        if isinstance(node, ast.Name) and node.id in self.types:
            return node.id, self.types[node.id]
        if isinstance(node, ast.UnaryOp):
            x, typ = self.expr(node.operand)
            if isinstance(node.op, ast.Not) and typ is bool:
                return f"(反 {x})", bool
            if isinstance(node.op, ast.USub) and typ is int:
                return f"(-{x})", int
        if isinstance(node, ast.BoolOp):
            args = [self.expr(arg) for arg in node.values]
            if all(t is bool for _, t in args):
                op = " 且 " if isinstance(node.op, ast.And) else " 或 "
                return "(" + op.join(x for x, _ in args) + ")", bool
        if isinstance(node, ast.BinOp) or isinstance(node, ast.Compare) and len(node.ops) == 1:
            comparison = isinstance(node, ast.Compare)
            op = OPS.get(type(node.ops[0] if comparison else node.op))
            a, ta = self.expr(node.left)
            b, tb = self.expr(node.comparators[0] if comparison else node.right)
            if op and ta is tb and (ta is int or ta is str and (comparison or op == "+")
                                    or ta is bool and op in ("==", "!=")):
                if op in ("//", "%") and not (isinstance(node.right, ast.Constant)
                                               and node.right.value != 0):
                    raise Unsupported(node, "整除和取余仅接受非零整数字面量除数。")
                return f"({a} {op} {b})", bool if comparison else ta
        raise Unsupported(node, f"表达式 {type(node).__name__} 超出教学子集。")

    def block(self, body, level=0):
        prefix = "    " * level
        for n in body:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                name = n.targets[0].id
                if name in WORDS | BUILTINS | {"print", "range"} or name.startswith("__"):
                    raise Unsupported(n, "名称与保留词或内置能力冲突。")
                x, typ = self.expr(n.value)
                if name not in self.types and level:
                    raise Unsupported(n, "块内新增变量在两种语言中的作用域不同。")
                if self.types.get(name, typ) is not typ:
                    raise Unsupported(n, "变量会改变类型。")
                self.types[name] = typ
                self.lines.append(f"{prefix}{name} = {x}")
            elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
                call = n.value
                if not (isinstance(call.func, ast.Name) and call.func.id == "print"
                        and len(call.args) == 1 and not call.keywords):
                    raise Unsupported(n, "仅接受单参数 print。")
                x, typ = self.expr(call.args[0])
                if typ is bool:
                    self.lines.extend([prefix+x+" 时:", prefix+'    显示("True")',
                                       prefix+"否则:", prefix+'    显示("False")'])
                else:
                    self.lines.append(f"{prefix}显示({x})")
            elif isinstance(n, ast.If):
                x, typ = self.expr(n.test)
                if typ is not bool:
                    raise Unsupported(n, "条件需要布尔值。")
                self.lines.append(prefix + x + " 时:")
                self.block(n.body, level+1)
                if n.orelse:
                    self.lines.append(prefix+"否则:")
                    self.block(n.orelse, level+1)
            elif isinstance(n, ast.For) and isinstance(n.target, ast.Name):
                call = n.iter
                name = n.target.id
                if (n.orelse or not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name)
                        or call.func.id != "range" or call.keywords or not 1 <= len(call.args) <= 2
                        or name in self.types or name in WORDS | BUILTINS | {"range", "print"}
                        or name.startswith("__")):
                    raise Unsupported(n, "只接受独立循环变量和一至两个参数的 range。")
                edges = [self.expr(arg) for arg in call.args]
                if not all(t is int for _, t in edges):
                    raise Unsupported(n, "范围参数必须是整数。")
                first = "0" if len(edges) == 1 else edges[0][0]
                self.lines.append(f"{prefix}循环 {name} 从 {first} 到 ({edges[-1][0]} - 1):")
                self.types[name] = int
                self.block(n.body, level+1)
                del self.types[name]
            elif isinstance(n, ast.Pass):
                self.lines.append(prefix+"跳过")
            else:
                raise Unsupported(n, f"语句 {type(n).__name__} 超出教学子集。")


def translate(source):
    tr = Translator()
    tree = ast.parse(source)
    # Only restore complete, reproducible exports. Never execute imported text.
    fields = {}
    for n in tree.body:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
            if isinstance(n.value, ast.Constant):
                fields[n.targets[0].id] = n.value.value
    if {"SOURCE", "HANXU_SOURCE", "HANXU_LIMIT"} <= fields.keys():
        hx, file, limit = (fields[k] for k in ("HANXU_SOURCE", "SOURCE", "HANXU_LIMIT"))
        if (type(hx) is str and type(file) is str and (limit is None or type(limit) is int)
                and Program(hx).export(file, limit) == source.replace("\r\n", "\n")):
            return hx
        raise Unsupported(tree, "导出文件已变化，无法按原文还原。")
    tr.block(tree.body)
    result = "\n".join(tr.lines) + "\n"
    Program(result)
    return result
