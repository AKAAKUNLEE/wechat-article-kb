# wechat-article-kb — CodeBuddy / Agent Skill

让 AI Agent 在对话中直接把微信公众号文章抓取、研究、归档到本地知识库的技能定义。

> 本分支为 **Skill 形态**（`SKILL.md` + 共享核心 `core.py` + `cli.py`）。完整三形态（含独立 CLI / MCP server）见默认分支 `main`。

## 安装为技能

把本分支内容放到技能目录（CodeBuddy 示例）：

```bash
git clone -b skill https://github.com/AKAAKUNLEE/wechat-article-kb.git
# 复制到 ~/.codebuddy/skills/wechat-article-kb/
pip install -e .   # 安装后 Agent 可直接调用 wxkb 命令
```

或在支持的客户端里用 `/wechat-article-kb <URL>` 触发。

## 这个 Skill 能做什么

当用户给出 `mp.weixin.qq.com/s/...` 链接并要求「研究一下 / 分类 / 导入本地知识库 / 导出 Markdown」时，Agent 按 `SKILL.md` 工作流：

1. **研究** —— 读正文，提炼文章性质、核心要点、与知识库的相关性，写成一段笔记；
2. **抓取归档** —— 调用 `wxkb archive` 生成保排版 Markdown（图片本地化、按 `分类/YYYY-MM` 归档、INDEX 去重），并把研究笔记注入文末；
3. **反馈** —— 转述 `title / category / relative / images_localized / extract` 等关键字段。

## 触发条件

用户给出一个或多个微信公众号文章 URL，并要求保存到本地 / 导出 Markdown / 归档 / 导入本地知识库 / 建文章库。

## 关键约束

- 仅处理显式 URL，不能枚举公众号历史文章列表（无登录态 key）。
- 批量 >10 篇用 `wxkb batch --interval 3` 防风控；命中验证页报错而非存垃圾。
- 不绕过登录/付费墙；尊重版权，仅用于个人知识库。

详见本目录 `SKILL.md` 完整工作流。MIT License.
