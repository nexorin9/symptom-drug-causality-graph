# 部署说明文档

## 症状-药物因果图谱超适应症预警系统

本文档提供 Docker 部署的详细说明。

## 系统要求

- Docker 20.10+
- Docker Compose 2.0+
- 最低配置：2 CPU cores, 4GB RAM
- 推荐配置：4 CPU cores, 8GB RAM

## 快速部署

### 1. 克隆项目

```bash
git clone <repository-url>
cd symptom-drug-causality-graph
```

### 2. 配置环境变量（可选）

```bash
cp .env.example .env
# 编辑 .env 文件填入您的 API Key
```

| 环境变量 | 说明 | 默认值 |
|---------|------|-------|
| OPENAI_API_KEY | OpenAI API Key（可选，不填则使用Mock模式） | 空 |
| ANTHROPIC_API_KEY | Anthropic API Key（可选） | 空 |
| LLM_PROVIDER | LLM提供商：openai/anthropic/mock | mock |
| LLM_MODEL | 模型名称 | gpt-4 |

### 3. 启动服务

```bash
# 启动所有服务（API + Web）
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f
```

### 4. 验证部署

访问 Web 界面：http://localhost:3000

API 健康检查：
```bash
curl http://localhost:8000/health
```

## 服务说明

### API 服务 (symptom-drug-api)

- **端口**: 8000
- **主要端点**:
  - `GET /health` - 健康检查
  - `POST /extract` - 病历文本抽取
  - `POST /graph/build` - 构建因果图谱
  - `POST /detect/off-label` - 超适应症检测
  - `GET /signals` - 获取信号列表
  - `GET /graph/stats` - 图谱统计
  - `GET /graph/degree` - 节点度数
  - `GET /graph/communities` - 社区检测

### Web 服务 (symptom-drug-web)

- **端口**: 3000
- **功能**:
  - 症状-药物因果图谱可视化
  - 科室过滤
  - 异常信号高亮
  - 信号列表查看

## Docker 命令

### 完整重建

```bash
docker-compose down -v
docker-compose build --no-cache
docker-compose up -d
```

### 进入容器调试

```bash
# API 容器
docker exec -it symptom-drug-api /bin/bash

# Web 容器
docker exec -it symptom-drug-web /bin/sh
```

### 数据持久化

病历数据和输出结果存储在 `./data` 目录，挂载到容器内 `/app/data`。

## 故障排除

### API 服务启动失败

1. 检查端口占用：
```bash
netstat -an | grep 8000
```

2. 查看日志：
```bash
docker-compose logs api
```

3. 检查数据目录权限：
```bash
ls -la data/
```

### Web 页面无法访问

1. 确认 nginx 服务运行：
```bash
docker-compose logs web
```

2. 检查 nginx.conf 是否正确挂载：
```bash
docker exec symptom-drug-web cat /etc/nginx/conf.d/default.conf
```

### 健康检查失败

1. 等待服务完全启动（约10秒）
2. 手动检查：
```bash
curl http://localhost:8000/health
```

3. 检查容器内网络：
```bash
docker exec symptom-drug-api curl -f http://localhost:8000/health
```

## 生产环境部署

### 使用外部数据库

修改 docker-compose.yaml 添加 MySQL/PostgreSQL 服务。

### 配置 HTTPS

在前端使用 nginx 反向代理配置 SSL 证书。

### 扩展 API 服务

```yaml
services:
  api:
    deploy:
      replicas: 2
```

### 日志管理

配置日志轮转：
```yaml
services:
  api:
    logging:
      driver: "json-file"
      options:
        max-size: "10m"
        max-file: "3"
```

## 开发模式

### 单独运行 API

```bash
cd src/python
pip install -r requirements.txt
python api_server.py --host 0.0.0.0 --port 8000
```

### 单独运行 Web

```bash
cd web
python -m http.server 3000
```

### 使用 Mock LLM

无需配置任何 API Key，默认使用 Mock 模式：

```bash
docker-compose up -d
```

## 清理

```bash
# 停止服务
docker-compose down

# 删除数据卷（谨慎操作）
docker-compose down -v

# 删除构建镜像
docker-compose down --rmi local
```