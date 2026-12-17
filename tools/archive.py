"""重新生成离线手册和归档包。只收录已登记的项目文件。"""
import hashlib
from html import escape
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from hanxu import VERSION

SECTIONS = [
    ("开始使用", "README.md"),
    ("入门与试点", "docs/teaching/入门与试点.md"),
    ("练习与答案", "docs/teaching/练习与答案.md"),
    ("50 个示例", "examples"),
    ("语言标准", "docs/spec/汉序语言标准-0.1.md"),
    ("翻译规则", "docs/spec/跨语言翻译-0.1.md"),
    ("数据库与记录", "docs/spec/数据库与记录.md"),
    ("形式语法", "grammar/hanxu.ebnf"),
    ("验收记录", "docs/REVIEW.md"),
]
STYLE = """
*{box-sizing:border-box}body{margin:0;background:#faf9f5;color:#20343c;font:17px/1.85 "Microsoft YaHei",sans-serif}
main{max-width:1180px;margin:auto;display:grid;grid-template-columns:220px minmax(0,1fr);gap:5%;padding:3vw}
aside{position:sticky;top:30px;align-self:start}aside a{display:block;border-bottom:1px solid #d8ded9;padding:6px}
a{color:#086b65;text-underline-offset:4px}aside a{text-decoration:none}a:hover{color:#ad441b}
header{padding:2em;background:#123e43;border-radius:16px;color:white}header strong{font: bold 38px/1.4 serif}
header small{color:#ace3cf}h1,h2,h3{line-height:1.45;color:#124942;margin:1.8em 0 .65em}
section{border-bottom:2px solid #aac2ba;padding:0 0 3em;scroll-margin:30px;min-width:0}
pre,code{font: .94em/1.65 Consolas,"Microsoft YaHei",monospace;white-space:pre-wrap;overflow-wrap:anywhere}
code{background:#e1eeea;padding:2px 4px;border-radius:4px}pre{background:#162f38;color:#f0f8f4;border-radius:10px;padding:18px}
pre.output{background:#e4f0e9;color:#154b3e}table{border-collapse:collapse;width:100%;font-size:94%}
td,th{padding:8px;border-bottom:1px solid #c3d5ce;text-align:left;overflow-wrap:anywhere}th{background:#dceae3}
article{min-width:0}p{margin:.8em 0}details{padding:8px 0;border-bottom:1px solid #cddbd8}summary{cursor:pointer;color:#155957}
@media(max-width:760px){main{display:block;padding:5vw}aside{position:static;margin-bottom:2em}aside a{display:inline-block}body{font-size:15px}}
@media print{main{display:block;padding:0}aside{display:none}body{font-size:11pt;background:white}
section{break-before:page}pre,header{background:white!important;color:black!important;border:1px solid #aaa}
pre,tr,h2,h3{break-inside:avoid}h2,h3{break-after:avoid}details{break-inside:avoid}}
"""


def inline(s):
    chunks = s.split(chr(96))
    for i, raw in enumerate(chunks):
        part = escape(raw)
        if i % 2:
            chunks[i] = "<code>" + part + "</code>"
            continue
        part = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", part)

        def link(m):
            name, target = m.groups()
            for j, (_, path) in enumerate(SECTIONS):
                if Path(path).name == Path(target).name:
                    return f'<a href="#s{j}">{name}</a>'
            if target.startswith("https://"):
                return f'<a href="{target}">{name}</a>'
            return name

        chunks[i] = re.sub(r"\[(.+?)\]\(([^)]+)\)", link, part)
    return "".join(chunks)


def render(md):
    lines, result, code, table = md.splitlines(), [], None, False
    for line in lines + [""]:
        if line.startswith(chr(96)*3):
            if code is None:
                code = []
            else:
                result.append("<pre>" + escape("\n".join(code)) + "</pre>")
                code = None
            continue
        if code is not None:
            code.append(line)
            continue
        if line.startswith("|"):
            if re.fullmatch(r"[ |:-]+", line):
                continue
            cell = "td" if table else "th"
            if not table:
                result.append("<table>")
                table = True
            result.append("<tr>" + "".join(f"<{cell}>{inline(x.strip())}</{cell}>"
                          for x in line.strip("|").split("|")) + "</tr>")
            continue
        if table:
            result.append("</table>")
            table = False
        if not line:
            continue
        head = re.match(r"^(#+) (.*)", line)
        tag = "h" + str(len(head[1])) if head else "p"
        content = head[2] if head else re.sub(r"^- ", "• ", line)
        result.append(f"<{tag}>{inline(content)}</{tag}>")
    return "\n".join(result)


def manual(cases):
    nav = "".join(f'<a href="#s{i}">{i+1:02}　{title}</a>' for i, (title, _) in enumerate(SECTIONS))
    out = [f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>汉序 · 中文编程教学手册</title><style>{STYLE}</style>
<main><aside><b>汉序　/　目录</b>{nav}</aside>
<article><header><small>中文编程　 /　 {VERSION}</small><br>
<strong>从第一行中文程序开始</strong><br>读程序，猜结果，再运行。手册可离线阅读和打印。</header>"""]
    for i, (title, path) in enumerate(SECTIONS):
        out.append(f'<section id="s{i}">')
        if path == "examples":
            out.append(f"<h1>{title}</h1>")
            for case in cases:
                if "file" not in case:
                    continue
                f = ROOT/case["file"]
                out.append(f"<h3>{f.stem}</h3><pre>{escape(f.read_text(encoding='utf8'))}</pre>")
                if "stdin" in case:
                    out.append("<b>输入</b><pre class=output>"+escape(repr(case["stdin"]))+"</pre>")
                out.append("<b>预期输出</b><pre class=output>"+escape(case["stdout"])+"</pre>")
        elif path.endswith(".ebnf"):
            out.append("<h1>形式语法</h1><pre>"+escape((ROOT/path).read_text(encoding="utf8"))+"</pre>")
        else:
            out.append(render((ROOT/path).read_text(encoding="utf8")))
        out.append("</section>")
    return "\n".join(out) + "</article></main></html>"


if __name__ == "__main__":
    cases = json.loads((ROOT/"conformance/cases.json").read_text(encoding="utf8"))["cases"]
    html = ROOT/"汉序离线手册.html"
    html.write_text(manual(cases), encoding="utf8", newline="\n")
    if "--manual" in sys.argv:
        sys.exit()
    files = ["README.md", "LICENSE", "LICENSE-DOCS.md", "CONTRIBUTING.md",
             "start.py", "双击开始.cmd", html.name, "conformance/README.md", "conformance/cases.json",
             *[p for _, p in SECTIONS[1:] if p != "examples"],
             *[c["file"] for c in cases if "file" in c],
             *["hanxu/"+s+".py" for s in "__init__ __main__ frontend checker compiler runtime from_python".split()],
             *["tools/"+s+".py" for s in "archive check_standard verify selftest integration database_demo".split()]]
    archive = ROOT/f"HanXu-{VERSION}.zip"
    with ZipFile(archive, "w") as z:
        for path in sorted(set(files)):
            if path.startswith("examples/") and (Path(path).parent != Path("examples") or not path.endswith(".hx")):
                raise ValueError(path)
            if not (ROOT/path).resolve().is_relative_to(ROOT):
                raise ValueError(path)
            raw = (ROOT/path).read_bytes().replace(b"\r\n", b"\n")
            if path.endswith(".cmd"):
                raw = raw.replace(b"\n", b"\r\n")
            z.writestr(ZipInfo(path), raw, compress_type=ZIP_DEFLATED)
    print(len(set(files)), "files", hashlib.sha256(archive.read_bytes()).hexdigest())
