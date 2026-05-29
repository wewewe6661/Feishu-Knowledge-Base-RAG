# Feishu Knowledge Base RAG

基于飞书多维表格的企业知识库问答系统。项目将飞书表格中的文档记录、正文内容和附件同步到本地知识库，经文本解析、分块、Embedding 和向量检索后，通过 Streamlit 提供带来源引用的问答页面。

这个项目主要解决团队资料分散、文档查找成本高、回答缺少来源依据的问题。飞书多维表格负责资料维护，应用侧负责同步、索引、检索和问答生成。

## 功能特性

- 飞书多维表格记录读取：支持读取文档标题、分类、正文、更新时间、附件等字段。
- 文档解析：支持 TXT、Markdown、PDF、Word 等常见资料格式。
- 文本分块：按固定窗口和重叠长度切分长文本，降低召回时的上下文噪声。
- 向量检索：使用 OpenAI 兼容 Embedding 接口生成向量，并通过 Chroma 持久化索引。
- 问答生成：检索相关片段后调用 OpenAI 兼容 Chat Completions 接口生成回答。
- 来源引用：回答时保留文档标题、片段来源和相关度，方便回溯原始资料。
- 同步状态：记录每条飞书记录的同步状态、更新时间和分块数量。
- 存储兼容：默认使用本地 JSON 保存元数据，也可切换 MySQL。
- 部署支持：提供 Docker Compose 与 Nginx 反向代理配置示例。

## 技术栈

- Python 3.9+
- Streamlit
- Feishu Open Platform API
- ChromaDB
- OpenAI-compatible Chat Completions API
- OpenAI-compatible Embeddings API
- PyMuPDF / python-docx
- MySQL / local JSON
- Docker Compose

## 系统流程

```text
飞书多维表格
    -> 读取记录与附件
    -> 解析正文和文档内容
    -> 文本清洗与分块
    -> Embedding 向量化
    -> 写入 Chroma
    -> 用户提问
    -> 向量检索召回片段
    -> 大模型生成回答
    -> 展示引用来源
```

## 目录结构

```text
feishu_knowledge_rag/
  app.py                 # Streamlit 页面入口
  config.py              # 环境变量和路径配置
  feishu.py              # 飞书开放平台客户端
  sync_service.py        # 知识库同步流程
  document_loader.py     # 附件解析
  text_processing.py     # 文本分块
  vector_store.py        # 本地检索和 Chroma 检索
  qa_service.py          # RAG 问答服务
  storage.py             # JSON / MySQL 元数据存储
  models.py              # 数据模型
  tests/                 # 单元测试
```

## 本地运行

```powershell
cd feishu_knowledge_rag
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
streamlit run app.py
```

启动后访问：

```text
http://127.0.0.1:8501
```

如果没有配置飞书和模型密钥，应用会使用内置样例数据，便于先验证页面、同步和问答流程。

## 环境变量

复制 `.env.example` 为 `.env` 后填写配置。

### 飞书配置

```env
FEISHU_APP_ID=
FEISHU_APP_SECRET=
FEISHU_APP_TOKEN=
FEISHU_TABLE_ID=
```

多维表格建议字段：

```text
文档标题 | 分类 | 文档内容 | 附件 | 文档链接 | 更新时间 | 同步状态
```

飞书应用需要开通多维表格读取、附件或云文档素材下载等权限。具体权限范围应根据实际资料类型最小化配置。

### 大模型配置

```env
LLM_API_KEY=
LLM_BASE_URL=https://api.openai.com/v1
LLM_MODEL=gpt-4o-mini
```

### Embedding 与 Chroma 配置

```env
EMBEDDING_API_KEY=
EMBEDDING_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
EMBEDDING_MODEL=text-embedding-v4
EMBEDDING_DIMENSIONS=1024
CHROMA_COLLECTION=feishu_knowledge_base
```

### MySQL 配置

不配置 MySQL 时使用本地 JSON 文件保存同步状态和问答历史。

```env
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_USER=rag_user
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=feishu_rag
```

## 同步与问答

1. 在飞书多维表格中准备知识库记录。
2. 在 `.env` 中填写飞书应用和表格配置。
3. 启动 Streamlit 页面。
4. 点击侧边栏的“同步飞书知识库”。
5. 同步完成后输入问题，系统会检索知识库并生成带引用来源的回答。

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

## 实现要点

- `.env` 读取兼容 UTF-8 BOM，避免 Windows 编辑器保存后首个环境变量无法识别。
- 相对路径统一解析到项目目录，避免从不同工作目录启动时 Chroma 索引读写分裂。
- 同步时不仅比较飞书记录更新时间，也检查向量库中是否已有对应记录；当元数据存在但索引缺失时会自动重建。
- 检索层抽象为统一接口，可在无 Embedding Key 时使用本地轻量检索，在生产配置中切换到 Chroma。
- 元数据存储支持 JSON 与 MySQL 两种实现，便于本地演示和服务端部署切换。

## 注意事项

- 不要将 `.env`、Chroma 数据目录、上传文件或真实业务资料提交到 Git。
- 线上部署时建议给页面增加访问密码或接入网关认证。
- 飞书应用权限建议按最小权限原则配置。
