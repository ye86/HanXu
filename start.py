"""从解压目录浏览示例、运行和查看源码。"""
from pathlib import Path
import subprocess
import sys

from hanxu.runtime import streams

ROOT = Path(__file__).resolve().parent


def start():
    streams()
    examples = sorted((ROOT / "examples").glob("*.hx"))
    print("汉序   中文编程教学版\n")
    while True:
        for i in range(0, len(examples), 3):
            print("    ".join(p.stem for p in examples[i:i+3]))
        print("\n输入示例编号查看并运行，或输入自己写的 .hx 文件路径。")
        answer = input("输入 T 自检，Q 退出 > ").strip().strip('"')
        if answer.lower() == "q":
            return
        if answer.lower() == "t":
            subprocess.run([sys.executable, "-B", "tools/selftest.py"], cwd=ROOT)
        else:
            path = (examples[int(answer)-1] if answer.isascii() and answer.isdigit()
                    and len(answer) <= 2 and 1 <= int(answer) <= len(examples)
                    else Path(answer).resolve())
            try:
                if path.suffix.lower() != ".hx":
                    print("请输入 1 到 50，或指定一个 .hx 文件。")
                    continue
                print("\n程序\n" + path.read_text(encoding="utf-8-sig") + "\n运行结果", flush=True)
                subprocess.run([sys.executable, "-B", "-m", "hanxu", str(path)], cwd=ROOT)
            except (OSError, UnicodeError) as exc:
                print("无法读取程序。", exc)
        if input("\n回车返回目录，Q 退出 > ").strip().lower() == "q":
            return


if __name__ == "__main__":
    try:
        start()
    except (EOFError, KeyboardInterrupt):
        pass
