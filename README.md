# 症状-药物因果图谱超适应症预警系统

## 项目概述

从脱敏病历中自动抽取症状-药物 SVO（主语-谓语-宾语）三元组，构建科室级因果知识图谱。通过 PageRank 算法与异常子图检测，发现超适应症用药信号，输出给临床药学和医保办参考。

## 核心功能

- **SVO 三元组抽取**：基于 LLM 从病历文本中自动提取「症状 → 药物」关联关系
- **科室级因果图谱**：按科室构建有向加权图，支持子图提取和统计
- **超适应症检测**：对比药品说明书适应症，结合 PageRank 发现异常信号
- **多端交付**：Python API 服务 + TypeScript CLI 管理工具 + Web 可视化页面

## 技术架构

```
┌─────────────────────────────────────────────────────────────────┐
│                         Web 可视化层 (D3.js)                      │
│   症状-药物关系网络图 │ 信号列表 │ 科室过滤 │ 阈值滑块 │ 导出    │
└─────────────────────────────────────────────────────────────────┘
                                 │
┌─────────────────────────────────────────────────────────────────┐
│                    TypeScript CLI (commander)                    │
│   extract │ build-graph │ detect │ report │ graph-stats │ health│
└─────────────────────────────────────────────────────────────────┘
                                 │
┌─────────────────────────────────────────────────────────────────┐
│                      FastAPI REST API 层                          │
│  /extract  /graph/build  /detect/off-label  /signals  /graph/*  │
└─────────────────────────────────────────────────────────────────┘
                                 │
┌─────────────────────────────────────────────────────────────────┐
│                       Python 分析引擎层                           │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │ LLM抽取器 │→│ 图谱构建  │→│异常检测器 │→│  报告生成 │       │
│  │(OpenAI/  │  │(NetworkX)│  │(PageRank)│  │          │       │
│  │Anthropic)│  │          │  │          │  │          │       │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘       │
└─────────────────────────────────────────────────────────────────┘
                                 │
┌─────────────────────────────────────────────────────────────────┐
│                         数据层                                    │
│   病历JSON  │  药品说明书  │  科室映射  │  抽取结果缓存            │
└─────────────────────────────────────────────────────────────────┘
```

**模块说明**：

| 模块 | 技术选型 | 职责 |
|------|---------|------|
| 数据适配 | Python/Pydantic | 病历JSON读取、药品说明书结构化、数据校验 |
| LLM抽取 | OpenAI/Anthropic API + Mock | SVO三元组（症状→药物关系）抽取 |
| 图谱构建 | NetworkX DiGraph | 科室级有向加权图、PageRank计算 |
| 异常检测 | 自研算法 | 超适应症信号检测、异常分数计算 |
| API服务 | FastAPI + uvicorn | REST API、异步处理、CORS支持 |
| CLI工具 | TypeScript/Node.js | 命令行管理、表格报告、重试逻辑 |
| 可视化 | D3.js 力导向图 | 节点-边网络图、科室过滤、信号高亮 |

## 快速开始

### 一键演示模式（推荐）

无需配置任何 API Key，一键启动完整演示：

```bash
# macOS / Linux
cd symptom-drug-causality-graph
bash scripts/demo.sh

# Windows (需要 Git Bash 或 WSL)
bash scripts/demo.sh

# 或者使用 Python 演示脚本
python run_demo.py
```

演示模式会自动：
1. 生成 50 条包含超适应症用药信号的模拟病历
2. 启动 FastAPI 服务
3. 打开 Web 界面

### 手动运行

### 环境要求

- Python 3.10+
- Node.js 18+
- （可选）OpenAI API Key 或 Anthropic API Key

### 安装

```bash
# 克隆项目
git clone <repo-url>
cd symptom-drug-causality-graph

# Python 依赖
cd src/python
pip install -r requirements.txt

# Node.js CLI 依赖
cd ../cli
npm install
```

### 使用演示数据运行（无需 API Key）

```bash
cd symptom-drug-causality-graph

# 方式1: 使用演示脚本（推荐，自动生成数据并运行完整流程）
python run_demo.py

# 方式2: 手动运行流水线
cd src/python
python run_pipeline.py --input ../../data/demo_medical_records.json --drug-db ../../data/drug_manual.json --output ../../data/output --mock
```

### 生成演示数据

```bash
# 生成 50 条带超适应症信号的病历
python scripts/generate_demo_data.py

# 自定义数量
python scripts/generate_demo_data.py --num-records 100 --off-label-ratio 0.5
```

### 启动 API 服务

```bash
cd symptom-drug-causality-graph/src/python
python api_server.py
```

## 三步上手指南

### 第一步：一键启动演示（推荐体验）

```bash
cd symptom-drug-causality-graph
python run_demo.py
```

演示模式会自动：
1. 生成 50 条包含超适应症信号的模拟病历
2. 启动 FastAPI 服务（http://localhost:8000）
3. 打开 Web 界面（signals.html）

### 第二步：使用 CLI 查看检测结果

```bash
# 进入CLI目录
cd src/cli

# 检查API服务状态
npx ts-node src/index.ts health

# 查看高风险信号
npx ts-node src/index.ts detect -n 10

# 生成详细报告
npx ts-node src/index.ts report -o report.json
```

### 第三步：Web 可视化探索

```bash
# 启动API后，直接打开 web/signals.html
# 或访问 http://localhost:8000/docs 查看API文档
```

**Web 界面功能**：
- 力导向图展示药物-症状关系网络
- 红色边表示超适应症信号
- 科室下拉过滤
- 阈值滑块过滤低风险信号
- CSV 导出检测结果

## CLI 命令参考

```bash
cd src/cli
npx ts-node src/index.ts <command> [options]
```

| 命令 | 说明 | 必填参数 | 常用选项 |
|------|------|---------|---------|
| `health` | 检查API服务健康状态 | - | `--verbose` |
| `extract` | 从病历文本抽取SVO三元组 | `-t`, `-d` | `-r <病历ID>` |
| `build-graph` | 构建或更新因果图谱 | - | `-f <文件>`, `-d <科室>`, `--reset` |
| `detect` | 运行超适应症用药检测 | - | `-n <数量>`, `--min-freq <频次>`, `--min-score <分数>`, `-d <科室>` |
| `report` | 生成CLI报告表格 | - | `-n <数量>`, `-d <科室>`, `-o <输出文件>` |
| `graph-stats` | 获取图谱统计信息 | - | - |

**全局选项**：
- `-v, --verbose` — 输出调试信息
- 环境变量 `API_BASE_URL` — API服务地址（默认: http://localhost:8000）

**extract 命令示例**：
```bash
npx ts-node src/index.ts extract -t "患者主诉头痛，服用布洛芬后缓解" -d 心内科
npx ts-node src/index.ts extract --text "咳嗽3天" --department 呼吸内科 --record-id REC001
```

**detect 命令示例**：
```bash
npx ts-node src/index.ts detect                        # 检测前20个信号
npx ts-node src/index.ts detect -n 50                  # 检测前50个
npx ts-node src/index.ts detect --min-freq 3           # 最小频次3
npx ts-node src/index.ts detect -d 心内科              # 仅检测心内科
```

## API 端点说明

API Base URL: `http://localhost:8000`（可通过环境变量 `API_BASE_URL` 修改）

### 健康检查

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 检查服务状态，返回药品库和图谱统计 |

**响应示例**：
```json
{
  "status": "ok",
  "drugs_loaded": 10,
  "graph_nodes": 45,
  "graph_edges": 120
}
```

### 抽取接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/extract` | 从病历文本抽取SVO三元组 |

**请求体**：
```json
{
  "text": "患者主诉头痛，服用布洛芬后缓解",
  "department": "心内科",
  "record_id": "REC001"
}
```

**响应示例**：
```json
{
  "record_id": "REC001",
  "triplets": [
    {
      "symptom": "头痛",
      "drug": "布洛芬",
      "relation": "治疗后缓解",
      "department": "心内科",
      "confidence": 0.95
    }
  ],
  "success": true,
  "processing_time": 1.23
}
```

### 图谱接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/graph/build` | 构建或更新因果图谱 |
| GET | `/graph/stats` | 获取图谱统计信息 |
| GET | `/graph/degree` | 获取节点度数统计 |
| GET | `/graph/communities` | Louvain社区检测 |
| GET | `/graph/export` | 导出图谱为JSON |

**构建图谱请求**：
```json
{
  "medical_records_path": "medical_records.json",
  "department": "心内科",
  "reset": false
}
```

**图谱统计响应**：
```json
{
  "total_nodes": 45,
  "total_edges": 120,
  "symptom_nodes": 25,
  "drug_nodes": 20,
  "departments": ["心内科", "呼吸内科"],
  "density": 0.056,
  "avg_degree": 5.33,
  "max_degree": 15,
  "most_connected_drugs": [...],
  "most_connected_symptoms": [...]
}
```

### 检测接口

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/detect/off-label` | 运行超适应症检测 |
| GET | `/signals` | 获取信号列表 |
| GET | `/signals/history` | 获取历史信号趋势 |

**检测请求**：
```json
{
  "top_n": 20,
  "min_frequency": 1,
  "min_anomaly_score": 0.0,
  "department": null
}
```

**信号响应**：
```json
{
  "total_signals": 45,
  "off_label_signals": 12,
  "high_risk_threshold": 0.75,
  "high_risk_signals": [
    {
      "drug_name": "阿司匹林",
      "symptom": "胃溃疡",
      "department": "心内科",
      "frequency": 8,
      "pagerank_score": 0.023,
      "anomaly_score": 0.89,
      "is_indicated": false,
      "confidence": 0.92
    }
  ],
  "all_signals": [...]
}
```

## 常见问题 FAQ

**Q: 提示 "API服务不可用"？**
A: 确保已启动 API 服务：
```bash
cd src/python
python api_server.py
```

**Q: 抽取结果为空？**
A: 检查是否已构建图谱，先运行：
```bash
npx ts-node src/index.ts build-graph -f demo_medical_records.json
```

**Q: 如何增加 API 超时时间？**
A: CLI 默认 60 秒超时，可通过环境变量调整：
```bash
export API_TIMEOUT=120
```

**Q: 能否不使用 LLM API？**
A: 可以，使用 `--mock` 参数或确保没有设置 `OPENAI_API_KEY`/`ANTHROPIC_API_KEY`，系统会自动使用 Mock 模式。

**Q: 如何查看完整API文档？**
A: 启动 API 服务后访问：http://localhost:8000/docs（Swagger UI）

**Q: Web 页面无法加载图谱？**
A: 确保 API 服务运行中，且 CORS 已启用。检查浏览器控制台是否有跨域错误。

## 适用场景

```bash
cd src/cli
npx ts-node src/index.ts extract --input <病历文件>
npx ts-node src/index.ts build-graph
npx ts-node src/index.ts detect
npx ts-node src/index.ts report --output report.csv
```

## 目录结构

```
symptom-drug-causality-graph/
├── data/                    # 病历数据和药品说明书
├── scripts/                 # 演示脚本
│   ├── generate_demo_data.py # 演示数据生成器
│   └── demo.sh              # 一键演示启动脚本
├── templates/                # 报告模板
├── src/
│   ├── python/              # Python 核心模块
│   │   ├── data_loader.py   # 病历读取器
│   │   ├── extractor.py     # LLM 抽取引擎
│   │   ├── graph_builder.py # 图谱构建
│   │   ├── anomaly_detector.py # 异常检测
│   │   └── api_server.py    # FastAPI 服务
│   └── cli/                 # TypeScript CLI
├── web/                     # Web 可视化页面
├── config.yaml              # 配置文件
├── run_demo.py              # Python 演示入口
├── Dockerfile
└── docker-compose.yaml
```

## 适用场景

- 临床药学监控：发现科室潜在超适应症用药
- 医保办审核：辅助识别异常用药信号
- 质控办分析：多科室用药模式对比

## 免责声明

本工具仅供辅助参考，不替代专业临床判断。使用者需对最终决策负责。

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
