"""内存 SQLite 往返示例。没有外部文件、网络连接和第三方依赖。"""
from dataclasses import dataclass
from decimal import Decimal
from io import StringIO
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from hanxu.compiler import Program
from hanxu.frontend import quote
from hanxu.runtime import decimal_value, Fault, streams


@dataclass(frozen=True)
class Student:
    name: str
    score: int | None
    balance: str

    def __post_init__(self):
        if type(self.name) is not str or (self.score is not None and type(self.score) is not int):
            raise ValueError("姓名或成绩类型不符")
        if type(self.balance) is not str:
            raise ValueError("余额应从精确文本读取")
        value = Decimal(self.balance)
        if not value.is_finite() or decimal_value((1, 1, 1), value) != value:
            raise ValueError("余额超出精度，拒绝舍入")


def summarize(rows):
    # Typed literals only. Database text is quoted as data, never used as an identifier.
    scores = ", ".join("无" if row.score is None else str(row.score) for row in rows)
    names = ", ".join(quote(row.name) for row in rows)
    source = f"""声明变量 名单 为 列表[文本] [{names}]
声明变量 成绩 为 列表[可空[整数]] [{scores}]
循环 序号 到 计数(名单):
    分数 = 成绩[序号]
    分数 == 无 时:
        显示(名单[序号] + " 未录入")
    否则:
        显示(名单[序号] + " " + 文本(分数))
"""
    out = StringIO()
    Program(source).run(StringIO(), out)
    return out.getvalue()


def demo(db):
    db.execute("CREATE TABLE student(name TEXT, score INTEGER DEFAULT 60, balance TEXT)")
    db.executemany("INSERT INTO student VALUES (?, ?, ?)",
                   [("小林", None, "12.50"), ("小周", 0, "0.00")])
    db.execute("INSERT INTO student(name, balance) VALUES (?, ?)", ("小陈", "1.20"))
    rows = [Student(*row) for row in db.execute("SELECT * FROM student ORDER BY rowid")]
    result = summarize(rows)
    if result != "小林 未录入\n小周 0\n小陈 60\n":
        raise AssertionError(result)
    if summarize(list(db.execute("SELECT * FROM student WHERE name=?", ("无人",)))) != "":
        raise AssertionError("零行处理错误")
    try:
        Student("小李", 1, "12345678901234567890123456789")
    except (ValueError, Fault):
        pass
    else:
        raise AssertionError("没有拦截精度损失")
    try:
        db.execute("SELECT * FROM missing_table")
    except sqlite3.OperationalError:
        print(result, end="")
        print("通过。零行、NULL、零、默认值、精度溢出和查询失败均已区分。")
    else:
        raise AssertionError("应报告查询失败")


if __name__ == "__main__":
    streams()
    db = sqlite3.connect(":memory:")
    try:
        demo(db)
    finally:
        db.close()
