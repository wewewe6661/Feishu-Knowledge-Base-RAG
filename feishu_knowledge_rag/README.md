# 飞书知识库智能问答系统

这是一个适合简历展示的 AI 应用项目：使用飞书多维表格作为知识库入口，系统同步表格中的文档附件，解析后构建本地检索索引，并通过 Streamlit 提供智能问答页面。

## 功能

- 接入飞书多维表格记录读取和附件下载。
- 支持 PDF、Word、TXT、Markdown 等文档解析。
- 对长文档进行清洗、分块和本地检索索引构建。
- 基于 RAG 流程实现问答，并展示引用来源。
- 使用 MySQL 保存文档同步状态和问答历史；未配置 MySQL 时自动使用本地 JSON。
- 支持 Docker + Nginx 部署到 Linux 云服务器做公网演示。

## 本地运行

```powershell
cd feishu_knowledge_rag
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```

如果还没有配置飞书和大模型密钥，页面会使用 `Cloud Server Sample Data` 和 `Cloud Server Preview Mode`，方便先跑通流程。

## 飞书多维表格字段建议

```text
文档标题 | 分类 | 附件 | 文档链接 | 更新时间 | 同步状态
```

飞书开放平台需要配置多维表格读取、云文档素材下载等权限。线上演示建议使用测试飞书空间和模拟文档，不要接入真实企业资料。

## MySQL 初始化

创建数据库后，在 `.env` 中填写：

```env
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=rag_user
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=feishu_rag
```

应用启动后会自动创建 `documents` 和 `qa_history` 两张表。

## 大模型配置

项目使用 OpenAI 兼容的 `/chat/completions` 接口。通义千问等兼容服务可以通过 `LLM_BASE_URL` 切换。

```env
LLM_API_KEY=sk-xxx
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

## Docker 部署

```bash
cd feishu_knowledge_rag
cp .env.example .env
docker compose up -d --build
```

Nginx 反向代理示例见 `nginx.conf.example`。

## 测试

```powershell
$env:PYTEST_DISABLE_PLUGIN_AUTOLOAD='1'
python -m pytest tests -q
```

## 简历描述

> 基于 Streamlit、LangChain 思路、飞书开放平台 API 和向量检索实现企业知识库智能问答系统。系统支持从飞书多维表格同步文档资料，经过解析、分块、向量化检索后，为用户提供带引用来源的智能回答，并部署至云服务器提供公网演示。
