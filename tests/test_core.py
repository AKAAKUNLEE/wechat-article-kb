"""wechat_article_kb 离线单元测试（不联网）。

覆盖：解析两条路径（js_content / content_noencode 回退）、元信息提取、
Markdown 渲染、风控页识别、去重索引、archive 端到端（mock 抓取）。
"""
import os

import pytest

from wechat_article_kb import core


JS_HTML = (
    "<html><head>"
    '<meta property="og:title" content="测试标题">'
    '<meta name="author" content="测试公众号">'
    "</head><body>"
    '<h1 class="rich_media_title" id="activity-name">测试标题</h1>'
    '<div id="js_content"><p>'
    "这是一段足够长的正文内容用来通过解析器的最小长度阈值校验，写满三十个字符以上。"
    "</p><img data-src=\"https://mmbiz.qpic.cn/x.png?wx_fmt=png\">"
    "</div><script>var x=1</script>"
    "</body></html>"
)

NOENCODE_HTML = (
    '<html><head><meta property="og:title" content="从选岗到复盘，Buddy帮你自动化求职">'
    "</head><body>"
    "<script>"
    "var content = {"
    "content_noencode: '求职在前\\x0a试试让WorkBuddy当你的小助理，"
    "把琐碎步骤通通交给它，建立求职进度表并设置定时任务自动抓取岗位入库。\\x0a',\n"
    "};"
    "</script></body></html>"
)


def test_parse_js_content():
    doc = core.parse_article(JS_HTML, "http://x/s/1")
    assert doc["extract"] == "js_content"
    assert doc["meta"]["title"] == "测试标题"
    assert doc["meta"]["author"] == "测试公众号"
    assert "mmbiz.qpic.cn/x.png" in doc["content_html"]  # data-src -> src


def test_parse_content_noencode_fallback():
    doc = core.parse_article(NOENCODE_HTML, "http://x/s/2")
    assert doc["extract"] == "content_noencode"
    assert "WorkBuddy" in doc["content_html"]
    assert "求职在前" in doc["content_html"]


def test_parse_missing_title_raises():
    with pytest.raises(core.ArticleError) as e:
        core.parse_article("<html><body>空</body></html>", "http://x/s/3")
    assert e.value.code == "E-PARSE-002"


def test_html_to_markdown_basics():
    md = core.html_to_markdown(
        "<p>你好<strong>世界</strong></p><img src=\"https://mmbiz.qpic.cn/a.jpg\">"
        "<a href=\"https://m/1\">链接</a>",
        {"https://mmbiz.qpic.cn/a.jpg": "assets/a.jpg"},
    )
    assert "**世界**" in md
    assert "![世界](assets/a.jpg)" in md or "assets/a.jpg" in md
    assert "[链接](https://m/1)" in md


def test_looks_like_captcha():
    assert core.looks_like_captcha("...appmsgcaptcha...")
    assert core.looks_like_captcha("该内容已被发布者删除")
    assert not core.looks_like_captcha("<div>正常正文</div>")


def test_safe_name():
    assert "/" not in core._safe_name("a/b:c*d")
    assert core._safe_name("") == "untitled"


def test_archive_end_to_end(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "fetch_html", lambda url, browser=None, workdir=None: (JS_HTML, "http"))
    root = str(tmp_path / "kb")
    res = core.archive("http://x/s/new", root, category="科技资讯", notes="要点：测试。")
    assert res["ok"] is True
    assert res["category"] == "科技资讯"
    md_path = os.path.join(root, res["relative"].replace("/", os.sep))
    assert os.path.isfile(md_path)
    body = open(md_path, encoding="utf-8").read()
    assert "测试标题" in body
    assert "研究笔记" in body
    assert os.path.isfile(os.path.join(root, "INDEX.md"))


def test_archive_dedup(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "fetch_html", lambda url, browser=None, workdir=None: (JS_HTML, "http"))
    root = str(tmp_path / "kb")
    core.archive("http://x/s/dup", root, category="c")
    res2 = core.archive("http://x/s/dup", root, category="c")
    assert res2["ok"] is True and res2["skipped"] is True
