"""python -m hanxu examples/01-你好.hx"""
import argparse
from pathlib import Path
import sys

from . import VERSION
from .compiler import Program
from .frontend import Error, Token
from .runtime import Fault, streams
from .from_python import translate, Unsupported


def main():
    streams()
    cli = argparse.ArgumentParser(description="汉序教学版。直接给出 .hx 文件即可运行。")
    cli.add_argument("file", type=Path, help="UTF-8 汉序源文件")
    cli.add_argument("--version", action="version", version=VERSION)
    cli.add_argument("--limit", type=int, default=100000, help="语句上限，0 表示不限")
    modes = cli.add_mutually_exclusive_group()
    modes.add_argument("--from-python", action="store_true", help="把受支持的 Python 教学片段转为汉序")
    modes.add_argument("--check", action="store_true", help="仅检查")
    modes.add_argument("--format", action="store_true", help="输出规范排版，原文件不变")
    modes.add_argument("--python", metavar="OUT.py", type=Path, help="导出独立 Python 文件")
    args = cli.parse_args()
    if args.limit < 0:
        cli.error("语句上限不能为负。")
    source = ""
    try:
        source = args.file.read_bytes().decode("utf-8")
        if args.from_python:
            sys.stdout.write(translate(source.removeprefix("\ufeff")))
            return 0
        program = Program(source)
        for warning in program.warnings:
            print(warning.render(args.file, source), file=sys.stderr)
        if args.check:
            print("检查通过")
        elif args.format:
            sys.stdout.write(program.parser.formatted())
        elif args.python:
            if args.python.suffix.lower() != ".py":
                cli.error("输出文件请使用 .py 扩展名。")
            with args.python.open("x", encoding="utf-8", newline="\n") as out:
                out.write(program.export(args.file.name, args.limit or None))
        else:
            program.run(sys.stdin, sys.stdout, args.limit or None)
        return 0
    except (Unsupported, SyntaxError) as exc:
        print(f"无法翻译 {args.file}。{exc}", file=sys.stderr)
    except UnicodeDecodeError as exc:
        print(f"{args.file} E1001 第 {exc.start+1} 字节附近不是有效 UTF-8。", file=sys.stderr)
    except Error as exc:
        print(exc.render(args.file, source), file=sys.stderr)
    except Fault as exc:
        print(Error(exc.code, Token("", "", *exc.pos), exc.message).render(args.file, source),
              file=sys.stderr)
        return 2
    except (OSError, RecursionError, MemoryError) as exc:
        print(f"E5901 无法处理文件或超出资源限制。{exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
