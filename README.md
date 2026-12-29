# wechat-article-kb — MCP Server

把微信公众号文章归档为本地知识库 Markdown 的 MCP server，供 CodeBuddy / Claude Desktop 等 AI 客户端调用。

> 本分支为 **MCP 形态**（`server.py` + 共享核心 `core.py`）。完整三形态（含 CLI / CodeBuddy Skill）见默认分支 `main`。

## 安装

```bash
git clone -b mcp https://github.com/AKAAKUNLEE/wechat-article-kb.git
cd wechat-article-kb
pip install -e ".[mcp]"    # 安装 mcp 依赖，得到 wxkb-mcp 命令
```

## 注册到客户端

CodeBuddy（`~/.codebuddy/mcp.json`）或 Claude Desktop 等：

```json
{
  "mcpServers": {
    "wechat-article-kb": {
      "command": "python",
      "args": ["-m", "wechat_article_kb.server"]
    }
  }
}
```

启动亦可：`wxkb-mcp` 或 `python -m wechat_article_kb.server`。

## 工具

| 工具 | 参数 | 作用 |
|---|---|---|
| `archive_wechat_article` | `url, save_local, category?, notes?, title?` | 抓取并归档，返回结构化 JSON |
| `check_archived` | `url, save_local` | 查询链接是否已在 INDEX（去重预检） |
| `doctor` | — | 运行环境自检（Python / 浏览器探测） |

`archive_wechat_article` 返回字段：`ok / title / author / category / relative / images_localized / extract / fetch_method`。其中 `extract` 为 `js_content`（标准文章）或 `content_noencode`（宣传/纯文本回退解析）。

## 特性

- 抓取三级回退：HTTP 微信 UA → 无头浏览器 → `content_noencode` 反转义。
- 图片本地化、按 `分类/YYYY-MM` 归档、INDEX 去重。
- 不绕过登录/付费墙；仅处理显式 URL。

MIT License.
