"""wechat_article_kb.server — MCP server（FastMCP）。

暴露工具：
  - archive_wechat_article(url, save_local, category?, notes?, title?)  抓取并归档单篇
  - check_archived(url, save_local)                                     查询某链接是否已归档
  - doctor()                                                            环境自检

运行： python -m wechat_article_kb.server   或   wxkb-mcp （pyproject 入口）
"""

from __future__ import annotations

import json

from . import core, __version__

try:
    from mcp.server.fastmcp import FastMCP
except Exception as e:  # noqa: BLE001  pragma: no cover
    raise SystemExit("需要 mcp 包： pip install mcp （{}）".format(e))

mcp = FastMCP("wechat-article-kb")


@mcp.tool()
def archive_wechat_article(url: str, save_local: str, category: str = "",
                           notes: str = "", title: str = "") -> str:
    """抓取微信公众号文章并归档为本地 Markdown（图片本地化、按 分类/年-月 归档、INDEX 去重）。

    url: mp.weixin.qq.com/s/... 文章链接
    save_local: 归档根目录绝对路径
    category: 分类名，留空则按公众号名自动分类
    notes: 可选，附加到归档 MD 末尾的研究笔记（Markdown）
    title: 可选，覆盖抓到的标题
    返回 JSON 字符串：ok/title/category/relative/images_localized 等。
    """
    try:
        res = core.archive(url, save_local, category=category or None,
                           notes=notes or None, title_override=title or None)
    except core.ArticleError as e:
        res = {"ok": False, "url": url, "error_code": e.code, "error": str(e)}
    return json.dumps(res, ensure_ascii=False)


@mcp.tool()
def check_archived(url: str, save_local: str) -> str:
    """查询某文章链接是否已存在于归档 INDEX.md（去重预检）。"""
    return json.dumps({"url": url, "archived": core.index_has_url(save_local, url),
                       "index": f"{save_local}/INDEX.md"}, ensure_ascii=False)


@mcp.tool()
def doctor() -> str:
    """返回运行环境自检结果（Python 版本、浏览器探测）。"""
    return json.dumps({"version": __version__, "browser": core._detect_browser()},
                      ensure_ascii=False)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
