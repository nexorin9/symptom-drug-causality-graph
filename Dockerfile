# 症状-药物因果图谱超适应症预警系统 - 多阶段构建Dockerfile
# Stage 1: Python API 服务构建
FROM python:3.10-slim AS python-stage

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 复制Python依赖文件
COPY src/python/requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制Python源代码
COPY src/python/ .

# 创建数据目录
RUN mkdir -p /app/data /app/data/output

# 暴露端口
EXPOSE 8000

# Stage 2: Node.js CLI 构建
FROM node:18-slim AS node-stage

WORKDIR /app

# 安装构建工具
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    make \
    g++ \
    && rm -rf /var/lib/apt/lists/*

# 复制CLI源代码
COPY src/cli/package*.json ./
COPY src/cli/tsconfig.json ./

# 安装所有依赖（包括devDependencies用于编译）
RUN npm ci

# 复制TypeScript源代码
COPY src/cli/src ./src

# 构建TypeScript
RUN npm run build

# ===================
# 最终运行阶段
# ===================
FROM python:3.10-slim AS final

WORKDIR /app

# 安装运行时依赖（包括curl用于healthcheck）
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    nodejs \
    npm \
    && rm -rf /var/lib/apt/lists/*

# 从Python阶段复制
COPY --from=python-stage /app /app

# 从Node.js阶段复制编译后的CLI
COPY --from=node-stage /app/dist /app/dist
COPY --from=node-stage /app/node_modules /app/node_modules

# 复制配置文件
COPY config.yaml .
COPY .env.example .env

# 复制数据目录结构
COPY data /app/data

# 创建非root用户
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# 暴露端口
EXPOSE 8000

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# 启动命令
CMD ["python", "api_server.py", "--host", "0.0.0.0", "--port", "8000"]