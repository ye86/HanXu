# 汉序 HanXu · 中文编程语言

0.1-edu.1 · 2026-12-17

用中文写第一个程序，逐步学会变量、判断、循环和函数。汉序提供中文错误提示、50 个可运行示例和两条学习路线。用 Python 3.12 即可离线运行，还能导出独立的 Python 程序。

[下载教学包](https://github.com/ye86/HanXu/releases/download/v0.1-edu.1/HanXu-0.1-edu.1.zip) · [练习与答案](docs/teaching/练习与答案.md) · [参与项目](CONTRIBUTING.md)

```text
总数 = 0
循环 项 到 5:
    总数 += 项
显示(总数)
```

这段程序从 1 加到 5，输出 15。汉序的范围循环包含终点，列表第一项的下标是 1。

## English quick start

HanXu is a Chinese-language programming project for beginners. It includes a language specification, a type checker, a formatter, 50 runnable examples and a Python backend. The reverse translator accepts a small teaching subset of Python. The runtime uses only the Python standard library.

Extract the release ZIP, open a terminal in the extracted directory and run `python -B start.py` with Python 3.12. Enter 03 to run the example above, or run `python -B tools/selftest.py` to verify the distribution. The lessons and diagnostics are in Chinese.

## 第一次使用

1. 如果收到压缩包，先把整个目录解压到可写位置。只想阅读时，双击 [汉序离线手册](汉序离线手册.html)，可以直接搜索、打印和对照练习。
2. 运行示例需要命令行能找到 Python。已实测 Windows 上的 CPython 3.12.10。双击 [双击开始.cmd](双击开始.cmd)，也可以进入本目录运行 `python -B start.py`。
3. 输入 `10`，预期看到「合格人数：3」。输入 `12`，先输入 abc，再输入 21，预期看到重试提示和 42。输入 `T` 进行自检，输入 `Q` 退出。
4. 在文本编辑器中把下面三行保存成 UTF-8 的「我的练习.hx」。在菜单里输入该文件的完整路径，或在项目目录执行 `python -B -m hanxu 我的练习.hx`。

```text
姓名 = "小林"
显示("你好，" + 姓名)
显示(1 + 2)
```

输出为「你好，小林」和「3」。若提示找不到 python，请确认 Python 3.12 已安装并加入 PATH。若是引号错误，请用半角双引号或单引号，中文弯引号可以写在文本内部。

## 常用命令

在本目录执行。格式化和反向翻译把文本写到屏幕，保留原文件。导出目标必须是新文件，且包含原始汉序文本及注释。

```text
python -B -m hanxu examples/01-你好.hx
python -B -m hanxu --check examples/10-综合统计.hx
python -B -m hanxu --format examples/31-全角输入.hx
python -B -m hanxu --python 统计.py examples/10-综合统计.hx
python -B 统计.py
python -B -m hanxu --from-python 统计.py
python -B tools/database_demo.py
python -B tools/selftest.py
```

运行前先检查整个程序。静态错误退出码为 1，运行错误为 2。默认预算为 100000 次语句进入，可用 `--limit 500000` 调整。预算不限制内存和等待输入的时间。请只运行可信的本地练习，工具没有为任意外来程序提供沙箱。

## 查阅与保存

- [语言标准](docs/spec/汉序语言标准-0.1.md) 和 [形式语法](grammar/hanxu.ebnf) 定义当前规则。
- [教学大纲](docs/teaching/入门与试点.md) 和 [分轨练习与答案](docs/teaching/练习与答案.md) 适用于中小学生和成人零基础学习者。
- [翻译约定](docs/spec/跨语言翻译-0.1.md) 说明原文恢复、普通 Python 教学子集和限制。[数据库边界](docs/spec/数据库与记录.md) 解释空值、精度和查询失败。
- [验收记录](docs/REVIEW.md) 与 [测试说明](conformance/README.md) 说明哪些结果经过程序验证。

## 维护与许可

这是教学稳定版，欢迎社区继续改进和独立维护。作者不承诺持续更新。使用 .hx 作为示例后缀，无需更改系统文件关联。本版尚未开展真人教学试点或外部标准认证。

代码和示例采用 [MIT](LICENSE)，规范和教材采用 [CC BY 4.0](LICENSE-DOCS.md)。欢迎阅读[贡献指南](CONTRIBUTING.md)。
