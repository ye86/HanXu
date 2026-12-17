# 参与汉序

本项目按教学稳定版维护，欢迎通过 Issue、Pull Request 或独立分支继续发展。维护者不承诺固定更新时间或回复期限。

## 报告问题

请附上 Python 版本、操作系统、最小汉序代码、预期输出和实际结果。涉及教学时请用虚构数据。翻译问题请同时给出源代码和译文。

## 提交修改

1. 从 main 创建工作分支。建议一次处理一个规则或教学问题。
2. 在 conformance/cases.json 增加正例或反例，引用对应的 HX 条款。语义变化请同步更新规范、语法和教材。
3. 用 Python 3.12 在仓库根目录执行以下命令。离线手册由源文件生成，请一并提交更新后的手册。

```text
python -B tools/archive.py --manual
python -B tools/selftest.py
```

4. 提交 PR 时写明变更理由、影响的教材或程序及测试结果。请确认你有权按项目的 [MIT](LICENSE) 和 [CC BY 4.0](LICENSE-DOCS.md) 分工授权所提交的内容。

## Contributions in English

Issues and pull requests in English are welcome. Include a minimal example, expected output, actual output and your Python version. Regenerate the manual and run both commands above before submitting. This is a stable educational snapshot with no guaranteed response time.
