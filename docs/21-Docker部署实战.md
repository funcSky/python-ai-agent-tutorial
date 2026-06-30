# Docker 部署实战

> 目标：把你的 Agent 项目打包成 Docker 镜像，一行命令就能在任何服务器上跑起来。

## 1. 为什么需要 Docker？

你可能会遇到这种场景：在自己电脑上跑得好好的代码，换一台机器就报错——Python 版本不对、缺系统库、环境变量没配。Docker 把代码**和运行环境一起打包**，像搬家时把家具和房子一起搬走，到哪儿都能原样复原。

三个核心概念（记住这三个词就够了）：

- **镜像（Image）**：一个只读的模板，里面装着操作系统 + Python + 你的代码。类比：安装光盘。
- **容器（Container）**：镜像运行起来的实例。类比：用光盘装好的系统，正在跑。
- **Dockerfile**：一个文本文件，描述镜像怎么构建。类比：菜谱。

---

## 2. Dockerfile 逐行解释

下面是项目的 Dockerfile，每行都有注释：

```dockerfile
# ① 基础镜像：官方 Python 3.12，slim 表示精简版（体积小）
FROM python:3.12-slim

# ② 设定容器内的工作目录（所有后续操作都在这个目录下）
WORKDIR /app

# ③ 安装系统级工具（build-essential 是编译某些 Python 包需要的）
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# ④ 先复制 requirements.txt（只复制它，不改代码时这层缓存不会失效）
COPY requirements.txt .

# ⑤ 安装 Python 依赖（--no-cache-dir 不缓存，减小镜像体积）
RUN pip install --no-cache-dir -r requirements.txt

# ⑥ 复制项目所有文件
COPY . .

# ⑦ 声明容器监听 8000 端口（文档性质，实际映射由 docker run -p 决定）
EXPOSE 8000

# ⑧ 容器启动时执行的命令
CMD ["uvicorn", "examples.16_fastapi_agent.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

**关键技巧**：第④步和第⑥步分开写，是因为 Docker 会缓存每一层。如果只改了代码没改依赖，第⑤步（安装依赖）就不会重新跑，构建速度飞快。

---

## 3. docker-compose.yml 说明

`docker-compose.yml` 让你用一个 YAML 文件同时管理多个服务，比敲一堆 `docker run` 参数方便得多。

```yaml
services:
  app:
    build: .              # 用当前目录的 Dockerfile 构建
    ports:
      - "8000:8000"       # 宿主机:容器
    env_file:
      - .env              # 自动加载 .env 文件中的环境变量
    restart: unless-stopped  # 除非手动停止，否则崩溃自动重启
```

可选的 `chromadb` 服务默认已注释，需要时去掉 `#` 即可启用。

注意 `.env` 文件里至少需要：

```
DEEPSEEK_API_KEY=sk-your-key-here
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
AGENT_API_KEY=demo-key-123
```

---

## 4. 完整操作命令

### 4.1 构建镜像

```bash
# 在项目根目录执行
docker build -t agent-score:latest .
```

首次构建约 2-5 分钟（取决于网速），之后改代码再构建通常只需几秒。

### 4.2 启动服务

**方式一：docker run（快速测试）**

```bash
docker run -d \
  --name agent-score-app \
  -p 8000:8000 \
  --env-file .env \
  agent-score:latest
```

**方式二：docker-compose（推荐，方便管理）**

```bash
# 启动（-d 表示后台运行）
docker compose up -d

# 启动并重新构建（代码改了之后用这个）
docker compose up -d --build
```

### 4.3 验证服务

```bash
# 健康检查
curl http://localhost:8000/health

# 同步对话
curl -X POST http://localhost:8000/chat \
  -H "X-API-Key: demo-key-123" \
  -H "Content-Type: application/json" \
  -d '{"message": "帮我查一下订单 A10086"}'

# 查看 API 文档（浏览器打开）
open http://localhost:8000/docs
```

### 4.4 查看日志

```bash
# 实时查看
docker logs -f agent-score-app

# docker-compose 方式
docker compose logs -f app
```

### 4.5 停止服务

```bash
# docker run 方式
docker stop agent-score-app
docker rm agent-score-app

# docker-compose 方式
docker compose down
```

### 4.6 清理

```bash
# 删除停止的容器、未使用的网络和镜像
docker system prune -a
```

---

## 5. 启用 ChromaDB（RAG 场景）

如果你用到了 `examples/09_rag_with_embeddings` 或 `examples/05_rag_agent`，需要向量数据库。编辑 `docker-compose.yml`，把 `chromadb` 服务的注释去掉，然后：

```bash
docker compose up -d
```

现在你的 Agent 可以通过 `http://chromadb:8000`（容器内）访问向量数据库。

---

## 6. 常见问题排查

| 现象 | 可能原因 | 解决办法 |
|------|----------|----------|
| `docker: command not found` | 没装 Docker | 去 docker.com 下载 Docker Desktop |
| 构建时报 pip 安装失败 | 网络问题 / 依赖不兼容 | 加 `--build-arg HTTP_PROXY=...` 或用国内镜像源 |
| 容器启动后立刻退出 | 环境变量缺失（如 DEEPSEEK_API_KEY） | `docker logs agent-score-app` 看错误信息 |
| `curl: Connection refused` | 容器没起来或端口映射错了 | 检查 `docker ps`，确认 8000 端口已映射 |
| `401 Unauthorized` | API Key 不对 | 确认 .env 中 AGENT_API_KEY 和请求 Header 一致 |
| 修改代码后没生效 | 没有重新构建镜像 | 用 `docker compose up -d --build` 或 `docker build -t ... && docker run ...` |
| `no space left on device` | 磁盘被 Docker 镜像/缓存占满 | `docker system prune -a` 清理无用数据 |
| ChromeDB 连接不上 | services 不在同一网络 | 确认 docker-compose 中 networks 配置正确 |
| import error 缺某个包 | requirements.txt 没更新 | 检查是否有新依赖，更新后重新构建 |

---

## 7. 生产环境建议

- **用 Gunicorn 代替 uvicorn**：生产环境通常用 Gunicorn + Uvicorn workers 获得更好的并发能力。
- **加 Nginx 反向代理**：处理 HTTPS、限流、静态文件。
- **不要用 .env 文件**：生产环境用 Docker secrets 或 K8s ConfigMap。
- **健康检查**：docker-compose 中已配置 `/health` 端点检查。
- **日志收集**：输出到 stdout/stderr，用 ELK / Loki 收集。

---

## 8. 总结

你现在拥有了一套完整的 Docker 部署方案：

```
agent-score/
├── Dockerfile              ← 镜像构建蓝图
├── docker-compose.yml      ← 多服务编排
├── .env                    ← 环境变量（不提交到 Git！）
└── docs/21-Docker部署实战.md ← 本文档
```

**核心命令速查**：

```bash
docker compose up -d          # 启动
docker compose logs -f app    # 看日志
docker compose down           # 停止
docker compose up -d --build  # 重新构建并启动
```

恭喜，你已经可以把 Agent 部署到任何有 Docker 的机器上了！
