# ============================================================
# Agent Score - Docker 镜像
# 基于 python:3.12-slim，运行 FastAPI 客服 Agent
# ============================================================

FROM python:3.12-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖（chromadb 等需要）
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 先复制依赖文件，利用 Docker 缓存层
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目代码
COPY . .

# 暴露 FastAPI 服务端口
EXPOSE 8000

# 启动 FastAPI 应用
# examples/16_fastapi_agent/main.py 中的 app 对象在模块顶层创建，
# load_dotenv() 也在模块导入时执行，所以直接用 uvicorn 指向即可
CMD ["uvicorn", "examples.16_fastapi_agent.main:app", "--host", "0.0.0.0", "--port", "8000"]
