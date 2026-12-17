"""命令行、导出、双向翻译及资源边界的回归检查。"""
from pathlib import Path
import io
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hanxu.compiler import Program
from hanxu.frontend import Error
from hanxu.from_python import Unsupported, translate
from hanxu.runtime import Fault


def command(*args, cwd=ROOT, data=b""):
    return subprocess.run([sys.executable, "-B", *args], cwd=cwd, input=data,
                          capture_output=True, timeout=15)


class Integration(unittest.TestCase):
    def test_roundtrip(self):
        samples = [
            "total = 0\nfor i in range(1,6):\n    total = total + i\nprint(total)",
            'a = "你好"\nif a != "":\n    print(a+"！")\nelse:\n    print("空")',
            'x = 1\nprint(x > 0 and not False)\nprint(-5 // 2)\nprint(-5 % 2)',
            'print("他说：\\"你好\\"\\n下一行")',
            'n = 0\nfor i in range(0):\n    n = n + i\nprint(n)',
            'n = 0\nfor i in range(3):\n    for j in range(3):\n        n = n + i*j\nprint(n)',
        ]
        for py in samples:
            with self.subTest(source=py):
                original = command("-X", "utf8", "-c", py)
                self.assertEqual(original.returncode, 0, original.stderr)
                out = io.StringIO()
                Program(translate(py)).run(io.StringIO(), out)
                self.assertEqual(out.getvalue(), original.stdout.decode().replace("\r\n", "\n"))

    def test_refuse(self):
        for py in ["x = 1.0", "import os", "x = None", "print(1 / 2)",
                   'x = 3\nx = "值"', "for i in range(3):\n    pass\nprint(i)",
                   "if 1:\n    print(2)", "print(1 // 0)", "print = 1"]:
            with self.subTest(source=py), self.assertRaises((Unsupported, Error)):
                translate(py)

    def test_cli(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            source = Path(tmp) / "临时.hx"
            source.write_bytes(b"\xff")
            invalid = command("-m", "hanxu", source)
            self.assertEqual(invalid.returncode, 1)
            self.assertIn(b"E1001", invalid.stderr)
            out = Path(tmp) / "独立.py"
            generated = command("-m", "hanxu", "examples/12-输入重试.hx", "--python", out)
            self.assertEqual(generated.returncode, 0, generated.stderr)
            self.assertNotEqual(command("-m", "hanxu", "examples/01-你好.hx",
                                        "--python", out).returncode, 0)
            actual = command("-I", out, cwd=tmp, data=b"bad\n4\n")
            self.assertEqual(actual.returncode, 0, actual.stderr)
            self.assertEqual(actual.stdout.decode(), "请输入整数\n格式错误，请重试\n请输入整数\n8\n")
            reverse = Path(tmp) / "不会执行.py"
            reverse.write_bytes(b'print(2+3)')
            converted = command("-m", "hanxu", "--from-python", reverse)
            self.assertEqual(converted.stdout.decode(), "显示((2 + 3))\n")
            source.write_bytes("显示(1 // 0)".encode())
            error = command("-m", "hanxu", source)
            self.assertEqual(error.returncode, 2)
            self.assertIn(b"E5001", error.stderr)

    def test_budget(self):
        with self.assertRaises(Fault) as caught:
            Program("循环 当 真:\n    跳过").run(io.StringIO(), io.StringIO(), 5)
        self.assertEqual(caught.exception.code, "E5901")

    def test_format(self):
        expected = '声明变量 甲 为 列表[整数] []\n添加(甲, 5)\n显示(甲[1])  # 中文：（）\n'
        p = Program(expected.replace("] []", "][]"))
        self.assertEqual(p.parser.formatted(), expected)
        self.assertEqual(Program(expected).parser.formatted(), expected)

    def test_restore(self):
        for path in (ROOT/"examples").glob("*.hx"):
            hx = path.read_text(encoding="utf8")
            py = Program(hx).export(path.name)
            self.assertEqual(translate(py), hx)
            with self.assertRaises(Unsupported):
                translate(py + "# modified\n")

    def test_large_int(self):
        x = "9" * 5000
        out = io.StringIO()
        Program(f"显示({x}+1)").run(io.StringIO(), out)
        self.assertEqual(out.getvalue(), "1" + "0"*5000 + "\n")

    def test_menu(self):
        menu = command("start.py", data=b"10\nq\n")
        self.assertEqual(menu.returncode, 0, menu.stderr)
        self.assertIn("合格人数：3", menu.stdout.decode())


if __name__ == "__main__":
    unittest.main()
