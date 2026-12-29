"""wechat_article_kb.cli — 命令行入口。

用法：
  wxkb archive <URL> --save-local DIR [--category 分类] [--notes 笔记] [--title 覆盖] [--browser auto|path]
  wxkb batch --urls-file urls.txt --save-local DIR [--category 分类] [--interval 3]
  wxkb doctor                       环境自检（Python/浏览器/依赖）
"""

from __future__ import annotations

import argparse
import json
import sys
import time

from . import core, __version__


def _emit(result: dict, out_json: bool) -> int:
    if out_json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if result.get("ok"):
            if result.get("skipped"):
                print("[skip] {}".format(result.get("reason")))
            else:
                print("[ok] 《{}》 {} → {}".format(
                    result.get("title"), result.get("category"), result.get("relative")))
        else:
            print("[fail] {} {}".format(result.get("error_code", "?"), result.get("error", "")), file=sys.stderr)
    return 0 if result.get("ok") else 1


def cmd_archive(args) -> int:
    html_override = None
    if args.from_html:
        path = args.from_html[1:] if args.from_html.startswith("@") else args.from_html
        html_override = open(path, encoding="utf-8").read()
    notes = None
    if args.notes_file:
        notes = open(args.notes_file, encoding="utf-8").read()
    elif args.notes:
        notes = args.notes
    try:
        res = core.archive(args.url, args.save_local, category=args.category,
                           browser=args.browser, title_override=args.title,
                           html_override=html_override, notes=notes)
    except core.ArticleError as e:
        res = {"ok": False, "url": args.url, "error_code": e.code, "error": str(e)}
    return _emit(res, args.json)


def cmd_batch(args) -> int:
    urls = [u.strip() for u in open(args.urls_file, encoding="utf-8") if u.strip()]
    rc = 0
    for i, u in enumerate(urls):
        try:
            res = core.archive(u, args.save_local, category=args.category, browser=args.browser)
        except core.ArticleError as e:
            res = {"ok": False, "url": u, "error_code": e.code, "error": str(e)}
        rc = _emit(res, args.json) or rc
        if i < len(urls) - 1:
            time.sleep(args.interval)
    return rc


def cmd_doctor(args) -> int:
    import shutil as _sh
    info = {
        "python": sys.version.split()[0],
        "requests": bool(_sh.which("python")),
        "browser": core._detect_browser(),
        "urllib": True,
    }
    print(json.dumps(info, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="wxkb", description="微信公众号文章 → 本地知识库 Markdown 归档")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("archive", help="归档单篇文章")
    a.add_argument("url")
    a.add_argument("--save-local", required=True, help="归档根目录")
    a.add_argument("--category", help="分类名（默认按公众号名）")
    a.add_argument("--notes", help="附加研究笔记文本")
    a.add_argument("--notes-file", help="从文件读取研究笔记")
    a.add_argument("--title", help="覆盖标题")
    a.add_argument("--browser", default="auto", help="浏览器命令，auto=自动探测")
    a.add_argument("--from-html", help="直接解析本地 HTML（@path 或字符串），跳过抓取")
    a.add_argument("--json", action="store_true", help="输出结构化 JSON")
    a.set_defaults(func=cmd_archive)

    b = sub.add_parser("batch", help="批量归档（urls.txt 每行一个）")
    b.add_argument("--urls-file", required=True)
    b.add_argument("--save-local", required=True)
    b.add_argument("--category")
    b.add_argument("--browser", default="auto")
    b.add_argument("--interval", type=float, default=3.0, help="篇间隔秒，防风控")
    b.add_argument("--json", action="store_true")
    b.set_defaults(func=cmd_batch)

    d = sub.add_parser("doctor", help="环境自检")
    d.set_defaults(func=cmd_doctor)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
