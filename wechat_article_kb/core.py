"""wechat_article_kb.core — 微信公众号文章抓取与本地 Markdown 归档引擎。

设计：抓取（HTTP 微信 UA 直抓 → 无头浏览器兜底 → content_noencode 回退解析）
     → 解析（元信息 + 正文 HTML）→ 图片本地化 → Markdown 渲染 → 分类归档 + INDEX 去重。

被 CLI（wechat_article_kb.cli）与 MCP server（wechat_article_kb.server）共用。
"""

from __future__ import annotations

import html as _html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import urllib.error

__all__ = ["archive", "fetch_html", "parse_article", "looks_like_captcha", "ArticleError"]

DEFAULT_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
    "MicroMessenger/8.0.44(0x18002c2f) NetType/WIFI Language/zh_CN"
)

# ---------------------------------------------------------------- 错误

class ArticleError(Exception):
    """带错误码的归档异常。"""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def _unescape(s: str) -> str:
    return _html.unescape(s) if s else s


def _norm_url(u):
    if not u:
        return u
    u = u.strip()
    if u.startswith("//"):
        return "https:" + u
    return u


# ---------------------------------------------------------------- 抓取

def _http_get(url: str, ua: str = DEFAULT_UA, timeout: int = 25) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


CAPTCHA_HINTS = (
    "appmsgcaptcha", "wappoc_appmsgcaptcha", "环境异常", "去验证",
    "请在微信客户端打开", "该内容已被发布者删除",
)


def looks_like_captcha(html_text: str) -> bool:
    return any(h in html_text for h in CAPTCHA_HINTS[:3]) or "该内容已被发布者删除" in html_text


def _detect_browser() -> str | None:
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    pf86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
    lf = os.environ.get("LOCALAPPDATA", "")
    cands = [
        os.path.join(pf86, r"Microsoft\Edge\Application\msedge.exe"),
        os.path.join(pf, r"Microsoft\Edge\Application\msedge.exe"),
        os.path.join(lf, r"Microsoft\Edge\Application\msedge.exe"),
        os.path.join(pf, r"Google\Chrome\Application\chrome.exe"),
        os.path.join(pf86, r"Google\Chrome\Application\chrome.exe"),
    ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    for name in ("chromium", "google-chrome", "chrome", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    for pat in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                "/usr/bin/chromium-browser", "/usr/bin/chromium"):
        if os.path.exists(pat):
            return pat
    return None


def fetch_via_browser(url: str, browser_cmd: str | None, workdir: str) -> str:
    exe = (browser_cmd or "").strip() or _detect_browser()
    if not exe:
        raise ArticleError("E-FETCH-002", "未检测到 Chrome/Edge，无法使用浏览器兜底。")
    udd = os.path.join(workdir, "udd")
    os.makedirs(udd, exist_ok=True)
    base = [exe] if not any(ch in exe for ch in " \t") else exe.split()
    base += ["--headless=new", "--disable-gpu", "--no-sandbox",
             "--user-data-dir=" + udd, "--user-agent=" + DEFAULT_UA,
             "--virtual-time-budget=15000", "--hide-scrollbars", "--dump-dom", url]
    r = subprocess.run(base, capture_output=True, timeout=90)
    dom = r.stdout.decode("utf-8", "replace")
    if len(dom) < 500 or not re.search(r"<(html|body)[\s>]", dom, re.I):
        raise ArticleError("E-FETCH-001", "浏览器 dump-dom 失败。")
    return dom


def fetch_html(url: str, browser: str | None = "auto", workdir: str | None = None) -> tuple[str, str]:
    """返回 (html, method)。HTTP 优先，浏览器兜底。"""
    try:
        return _http_get(url), "http"
    except Exception as e:  # noqa: BLE001
        log("[fallback] HTTP 抓取失败({})，尝试浏览器兜底".format(e))
        workdir = workdir or tempfile.mkdtemp(prefix="wxkb_")
        return fetch_via_browser(url, browser if browser and browser != "auto" else None, workdir), "browser"


# ---------------------------------------------------------------- 正文回退：content_noencode

def _decode_content_noencode(raw_html: str) -> str | None:
    """部分宣传/纯文本文章无渲染后的 #js_content，正文以转义 JS 串 content_noencode 存在。

    仅还原 \\xNN（中文已是真 UTF-8，不做 latin1 重编码），返回正文 HTML。
    """
    m = re.search(r"content_noencode:\s*'(.*?)',\n", raw_html, re.S) or \
        re.search(r"content_noencode:\s*'(.*?)',", raw_html, re.S)
    if not m:
        return None
    cn = m.group(1)
    cn = re.sub(r"\\x([0-9a-fA-F]{2})", lambda mm: chr(int(mm.group(1), 16)), cn)
    cn = cn.replace("\\'", "'").replace("\\/", "/").replace("\\n", "\n")
    return _unescape(cn)


# ---------------------------------------------------------------- 解析

def _extract_meta(html_text: str) -> dict:
    def rx1(pat, flags=re.S):
        m = re.search(pat, html_text, flags)
        return _unescape(m.group(1)).strip() if m else None

    meta = {}
    m = re.search(r'<h1[^>]*class="[^"]*rich_media_title[^"]*"[^>]*>(.*?)</h1>', html_text, re.S) or \
        re.search(r'<h1[^>]*>(.*?)</h1>', html_text, re.S)
    title = _unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip() if m else None
    meta["title"] = title or rx1(r'var\s+msg_title\s*=\s*[\'"](.*?)[\'"]') or \
        rx1(r'<meta\s+property="og:title"\s+content="([^"]*)"')
    meta["author"] = rx1(r'<meta\s+name="author"\s+content="([^"]*)"') or \
        rx1(r'var\s+nickname\s*=\s*[\'"](.*?)[\'"]') or \
        rx1(r'<meta\s+property="og:article:author"\s+content="([^"]*)"')
    pt = rx1(r'var\s+createTime\s*=\s*[\'"](.*?)[\'"]') or rx1(r'var\s+ct\s*=\s*"?(\d{10})')
    if pt and pt.isdigit():
        pt = time.strftime("%Y-%m-%d %H:%M", time.localtime(int(pt)))
    meta["publish_time"] = pt
    meta["desc"] = rx1(r'<meta\s+property="og:description"\s+content="([^"]*)"')
    meta["cover_image_url"] = _norm_url(rx1(r'<meta\s+property="og:image"\s+content="([^"]*)"') or
                                        rx1(r'var\s+msg_cdn_url\s*=\s*[\'"](.*?)[\'"]'))
    return meta


def _clean_content(content: str) -> str:
    # 懒加载图 data-src -> src
    def img_repl(mm):
        tag = mm.group(0)
        src = re.search(r'data-src=["\']([^"\']+)["\']', tag) or re.search(r'(?<![w-])src=["\']([^"\']+)["\']', tag)
        if not src:
            return tag
        u = _norm_url(src.group(1))
        tag = re.sub(r'\s+data-src=["\'][^"\']*["\']', "", tag)
        tag = re.sub(r'(?<![w-])src=["\'][^"\']*["\']', "", tag, count=1)
        return tag.replace("<img", '<img src="{}"'.format(u), 1)

    content = re.sub(r"<img\b[^>]*>", img_repl, content)
    return content


def parse_article(html_text: str, base_url: str) -> dict:
    """返回 doc = {meta, content_html, method}。无正文时抛 ArticleError。"""
    meta = _extract_meta(html_text)
    if not meta.get("title"):
        raise ArticleError("E-PARSE-002", "未提取到标题（非文章页或需登录/验证）。")

    content = None
    method = "js_content"
    m = re.search(r'<div[^>]*\bid=["\']js_content["\'][^>]*>(.*?)(?=<script|<div[^>]+id=["\']js_tags)', html_text, re.S)
    if not m:
        m0 = re.search(r'<div[^>]*\bid=["\']js_content["\'][^>]*>', html_text, re.S)
        if m0:
            end = html_text.find("</body>", m0.end())
            content = re.sub(r"(?:\s*</div>)+\s*$", "", html_text[m0.end(): end if end != -1 else len(html_text)], flags=re.I)
    else:
        content = m.group(1)

    if content is None or len(re.sub(r"<[^>]+>", "", content).strip()) < 30:
        cn = _decode_content_noencode(html_text)  # 回退：纯文本宣传文
        if cn and len(re.sub(r"<[^>]+>", "", cn).strip()) >= 20:
            content, method = cn, "content_noencode"

    if content is None or len(re.sub(r"<[^>]+>", "", content).strip()) < 20:
        raise ArticleError("E-PARSE-001", "正文缺失或过短（js_content 与 content_noencode 均未取到）。")

    return {"meta": meta, "content_html": _clean_content(content), "extract": method}


# ---------------------------------------------------------------- Markdown 渲染

def html_to_markdown(content_html: str, img_map: dict) -> str:
    s = content_html
    s = re.sub(r"<\s*(script|style)[^>]*>.*?<\s*/\s*\1\s*>", "", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</p\s*>", "\n\n", s, flags=re.I)
    s = re.sub(r"<p[^>]*>", "", s, flags=re.I)
    s = re.sub(r"</(div|section|article)\s*>", "\n", s, flags=re.I)
    s = re.sub(r"<(div|section|article|span)[^>]*>", "", s, flags=re.I)

    def img_repl(mm):
        tag = mm.group(0)
        src = re.search(r'src=["\']([^"\']+)["\']', tag) or re.search(r'data-src=["\']([^"\']+)["\']', tag)
        alt = re.search(r'alt=["\']([^"\']*)["\']', tag)
        u = _norm_url(src.group(1)) if src else ""
        local = img_map.get(u) or img_map.get(u.split("?")[0])
        return "\n![{}]({})\n".format(alt.group(1) if alt else "", local or u)

    s = re.sub(r"<img\b[^>]*>", img_repl, s, flags=re.I)
    s = re.sub(r'<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
               lambda mm: "[{}]({})".format(re.sub(r"<[^>]+>", "", mm.group(2)).strip(), _norm_url(mm.group(1))),
               s, flags=re.S | re.I)
    s = re.sub(r"<(h[1-6])[^>]*>(.*?)</\1>", lambda mm: "\n\n" + "#" * int(mm.group(1)[1]) + " " + re.sub(r"<[^>]+>", "", mm.group(2)).strip() + "\n\n", s, flags=re.S | re.I)
    s = re.sub(r"<(?:strong|b)[^>]*>(.*?)</(?:strong|b)>", r"**\1**", s, flags=re.S | re.I)
    s = re.sub(r"<(?:em|i)[^>]*>(.*?)</(?:em|i)>", r"*\1*", s, flags=re.S | re.I)
    s = re.sub(r"<li[^>]*>(.*?)</li>", lambda mm: "- " + re.sub(r"<[^>]+>", "", mm.group(1)).strip() + "\n", s, flags=re.S | re.I)
    s = re.sub(r"<blockquote[^>]*>(.*?)</blockquote>", lambda mm: "\n" + "\n".join("> " + ln for ln in re.sub(r"<[^>]+>", "", mm.group(1)).strip().splitlines()) + "\n", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = _unescape(s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


# ---------------------------------------------------------------- 图片本地化

_EXT = {"jpeg": ".jpg", "jpg": ".jpg", "png": ".png", "gif": ".gif", "webp": ".webp", "svg": ".svg", "bmp": ".bmp"}


def localize_images(content_html: str, assets_dir: str, base_url: str) -> tuple[dict, int, int]:
    urls = re.findall(r'(?:data-src|src)=["\'](https?://[^"\']+)["\']', content_html)
    urls = [u for u in dict.fromkeys(urls) if "qpic.cn" in u or "mmbiz" in u]
    img_map, ok, fail = {}, 0, 0
    if urls:
        os.makedirs(assets_dir, exist_ok=True)
    for i, u in enumerate(urls):
        fmt = re.search(r"wx_fmt=([a-zA-Z0-9]+)", u)
        ext = _EXT.get(fmt.group(1).lower() if fmt else "", ".png")
        fname = "img_{:02d}{}".format(i + 1, ext)
        fpath = os.path.join(assets_dir, fname)
        try:
            req = urllib.request.Request(u, headers={"User-Agent": DEFAULT_UA, "Referer": base_url})
            data = urllib.request.urlopen(req, timeout=25).read()
            if len(data) < 100:
                raise OSError("empty")
            with open(fpath, "wb") as f:
                f.write(data)
            img_map[u] = "assets/" + fname
            img_map.setdefault(u.split("?")[0], "assets/" + fname)
            ok += 1
        except Exception:  # noqa: BLE001
            fail += 1
    return img_map, ok, fail


# ---------------------------------------------------------------- 归档

def _safe_name(name: str, maxlen: int = 80) -> str:
    name = re.sub(r'[<>:"/\\|?*\n\r\t]', "", name).strip().strip(".")
    return (name[:maxlen] or "untitled")


def index_has_url(root: str, url: str) -> bool:
    idx = os.path.join(root, "INDEX.md")
    if not os.path.isfile(idx):
        return False
    with open(idx, encoding="utf-8") as f:
        return url in f.read()


def _append_index(root: str, row: str) -> None:
    idx = os.path.join(root, "INDEX.md")
    header = "# 微信公众号文章归档索引\n\n| 归档日期 | 公众号 | 标题 | 分类 | 文件 | 原文 |\n|---|---|---|---|---|---|\n"
    if not os.path.isfile(idx):
        with open(idx, "w", encoding="utf-8") as f:
            f.write(header)
    with open(idx, "a", encoding="utf-8") as f:
        f.write(row + "\n")


def archive(url: str, save_local: str, category: str | None = None,
            browser: str = "auto", title_override: str | None = None,
            html_override: str | None = None, notes: str | None = None) -> dict:
    """抓取并归档单篇文章，返回结构化结果。"""
    workdir = tempfile.mkdtemp(prefix="wxkb_")
    try:
        if html_override:
            html_text, method = html_override, "from-html"
        else:
            if index_has_url(save_local, url):
                return {"ok": True, "url": url, "skipped": True,
                        "reason": "INDEX 中已存在该链接（去重）", "save_local": save_local}
            html_text, method = fetch_html(url, browser, workdir)
        if looks_like_captcha(html_text) and not html_override:
            raise ArticleError("E-FETCH-003", "命中风控/验证页或文章已删除。")

        doc = parse_article(html_text, url)
        meta = doc["meta"]
        title = title_override or meta.get("title") or url
        author = meta.get("author") or "未知公众号"
        cat = category or author
        pt = meta.get("publish_time") or ""
        date_obj = time.localtime()
        ym = (pt[:7] if re.match(r"\d{4}-\d{2}", pt) else time.strftime("%Y-%m", date_obj))
        stamp = (pt[:10].replace("-", "") if re.match(r"\d{4}-\d{2}-\d{2}", pt) else time.strftime("%Y%m%d", date_obj))

        folder = os.path.join(save_local, _safe_name(cat), ym)
        os.makedirs(folder, exist_ok=True)
        assets = os.path.join(folder, "assets")
        img_map, ok, fail = localize_images(doc["content_html"], assets, url)
        body_md = html_to_markdown(doc["content_html"], img_map)

        md_name = "{}-{}.md".format(stamp, _safe_name(title))
        md_path = os.path.join(folder, md_name)
        fm = [
            "---",
            'title: "{}"'.format(title.replace('"', "'")),
            'author: "{}"'.format(author),
            'publish_time: "{}"'.format(pt),
            "source: {}".format(url),
            'category: "{}"'.format(cat),
            'archived_at: "{}"'.format(time.strftime("%Y-%m-%d %H:%M:%S", date_obj)),
            "---", "", "# " + title, "", "> {} {}".format(author, pt).strip(), "",
            "> 原文链接：{}".format(url), "", body_md,
        ]
        if notes:
            fm += ["", "---", "", "## 研究笔记", "", notes.strip(), ""]
        with open(md_path, "w", encoding="utf-8") as f:
            f.write("\n".join(fm))
        with open(os.path.splitext(md_path)[0] + ".html", "w", encoding="utf-8") as f:
            f.write(html_text)

        rel = os.path.join(_safe_name(cat), ym, md_name).replace("\\", "/")
        _append_index(save_local, "| {} | {} | {} | {} | [{}]({}) | {} |".format(
            stamp, author, title, cat, rel, rel, url))

        return {
            "ok": True, "url": url, "skipped": False,
            "title": title, "author": author, "publish_time": pt,
            "category": cat, "extract": doc.get("extract"), "fetch_method": method,
            "save_local": save_local, "markdown": md_path, "relative": rel,
            "images_localized": ok, "images_failed": fail,
            "index": os.path.join(save_local, "INDEX.md"),
        }
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


if __name__ == "__main__":  # pragma: no cover
    if len(sys.argv) >= 3:
        print(json.dumps(archive(sys.argv[1], sys.argv[2]), ensure_ascii=False, indent=2))
