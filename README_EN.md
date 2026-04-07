# Symptom-Drug Causality Graph Off-Label Early Warning System

## Project Overview

Automatically extract symptom-drug SVO (Subject-Verb-Object) triplets from anonymized medical records and construct department-level causal knowledge graphs. Using PageRank algorithm and anomaly subgraph detection to discover off-label drug use signals, with outputs provided for reference by clinical pharmacy and medical insurance offices.

## Core Features

- **SVO Triplet Extraction**: Automatically extract "symptom → drug" relationships from medical record text based on LLM
- **Department-Level Causality Graph**: Build directed weighted graphs by department, supporting subgraph extraction and statistics
- **Off-Label Detection**: Compare drug label indications, combine with PageRank to discover anomalous signals
- **Multi-Platform Delivery**: Python API service + TypeScript CLI management tool + Web visualization page

## Technical Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Web Visualization Layer (D3.js)         │
│   Symptom-Drug Relationship Network │ Signal List │ Dept Filter│
│   Threshold Slider │ Export                                  │
└─────────────────────────────────────────────────────────────────┘
                                 │
┌─────────────────────────────────────────────────────────────────┐
│                    TypeScript CLI (commander)                   │
│   extract │ build-graph │ detect │ report │ graph-stats │ health│
└─────────────────────────────────────────────────────────────────┘
                                 │
┌─────────────────────────────────────────────────────────────────┐
│                      FastAPI REST API Layer                     │
│  /extract  /graph/build  /detect/off-label  /signals  /graph/*  │
└─────────────────────────────────────────────────────────────────┘
                                 │
┌─────────────────────────────────────────────────────────────────┐
│                       Python Analytics Engine Layer              │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │ LLM      │→│ Graph    │→│ Anomaly   │→│ Report   │       │
│  │Extractor │  │ Builder  │  │ Detector  │  │ Generator│       │
│  │(OpenAI/  │  │(NetworkX)│  │(PageRank)│  │          │       │
│  │Anthropic)│  │          │  │          │  │          │       │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘       │
└─────────────────────────────────────────────────────────────────┘
                                 │
┌─────────────────────────────────────────────────────────────────┐
│                         Data Layer                               │
│   Medical Records JSON │ Drug Manual │ Dept Mapping │ Cache    │
└─────────────────────────────────────────────────────────────────┘
```

**Module Description**:

| Module | Technology | Responsibility |
|--------|-----------|----------------|
| Data Adapter | Python/Pydantic | Medical record JSON reading, drug manual structuring, data validation |
| LLM Extraction | OpenAI/Anthropic API + Mock | SVO triplet (symptom→drug relationship) extraction |
| Graph Builder | NetworkX DiGraph | Department-level directed weighted graph, PageRank computation |
| Anomaly Detection | Custom Algorithm | Off-label signal detection, anomaly score calculation |
| API Service | FastAPI + uvicorn | REST API, async processing, CORS support |
| CLI Tool | TypeScript/Node.js | Command-line management, tabular reports, retry logic |
| Visualization | D3.js Force-Directed Graph | Node-edge network graph, department filtering, signal highlighting |

## Quick Start

### One-Click Demo Mode (Recommended)

No API Key configuration needed, start a complete demo with one click:

```bash
# macOS / Linux
cd symptom-drug-causality-graph
bash scripts/demo.sh

# Windows (requires Git Bash or WSL)
bash scripts/demo.sh

# Or use Python demo script
python run_demo.py
```

Demo mode automatically:
1. Generates 50 simulated medical records containing off-label drug use signals
2. Starts FastAPI service
3. Opens Web interface

### Manual Operation

### Environment Requirements

- Python 3.10+
- Node.js 18+
- (Optional) OpenAI API Key or Anthropic API Key

### Installation

```bash
# Clone project
git clone <repo-url>
cd symptom-drug-causality-graph

# Python dependencies
cd src/python
pip install -r requirements.txt

# Node.js CLI dependencies
cd ../cli
npm install
```

### Run with Demo Data (No API Key Required)

```bash
cd symptom-drug-causality-graph

# Method 1: Use demo script (recommended, auto-generates data and runs full pipeline)
python run_demo.py

# Method 2: Manually run pipeline
cd src/python
python run_pipeline.py --input ../../data/demo_medical_records.json --drug-db ../../data/drug_manual.json --output ../../data/output --mock
```

### Generate Demo Data

```bash
# Generate 50 medical records with off-label signals
python scripts/generate_demo_data.py

# Custom quantity
python scripts/generate_demo_data.py --num-records 100 --off-label-ratio 0.5
```

### Start API Service

```bash
cd symptom-drug-causality-graph/src/python
python api_server.py
```

## Three-Step Quick Guide

### Step 1: One-Click Demo Start (Recommended Experience)

```bash
cd symptom-drug-causality-graph
python run_demo.py
```

Demo mode automatically:
1. Generates 50 simulated medical records containing off-label drug use signals
2. Starts FastAPI service (http://localhost:8000)
3. Opens Web interface (signals.html)

### Step 2: Use CLI to View Detection Results

```bash
# Enter CLI directory
cd src/cli

# Check API service health
npx ts-node src/index.ts health

# View high-risk signals
npx ts-node src/index.ts detect -n 10

# Generate detailed report
npx ts-node src/index.ts report -o report.json
```

### Step 3: Web Visualization Exploration

```bash
# After starting API, open web/signals.html directly
# Or visit http://localhost:8000/docs for API documentation
```

**Web Interface Features**:
- Force-directed graph showing drug-symptom relationship network
- Red edges indicate off-label signals
- Department dropdown filter
- Threshold slider to filter low-risk signals
- CSV export of detection results

## CLI Command Reference

```bash
cd src/cli
npx ts-node src/index.ts <command> [options]
```

| Command | Description | Required Params | Common Options |
|---------|-------------|-----------------|----------------|
| `health` | Check API service health status | - | `--verbose` |
| `extract` | Extract SVO triplets from medical record text | `-t`, `-d` | `-r <record_id>` |
| `build-graph` | Build or update causality graph | - | `-f <file>`, `-d <department>`, `--reset` |
| `detect` | Run off-label drug use detection | - | `-n <count>`, `--min-freq <frequency>`, `--min-score <score>`, `-d <department>` |
| `report` | Generate CLI report table | - | `-n <count>`, `-d <department>`, `-o <output_file>` |
| `graph-stats` | Get graph statistics | - | - |

**Global Options**:
- `-v, --verbose` — Output debug information
- Environment variable `API_BASE_URL` — API service address (default: http://localhost:8000)

**extract command examples**:
```bash
npx ts-node src/index.ts extract -t "Patient complains of headache, relieved after taking ibuprofen" -d Cardiology
npx ts-node src/index.ts extract --text "Cough for 3 days" --department Pulmonology --record-id REC001
```

**detect command examples**:
```bash
npx ts-node src/index.ts detect                        # Detect top 20 signals
npx ts-node src/index.ts detect -n 50                  # Detect top 50
npx ts-node src/index.ts detect --min-freq 3          # Minimum frequency 3
npx ts-node src/index.ts detect -d Cardiology         # Cardiology only
```

## API Endpoint Reference

API Base URL: `http://localhost:8000` (modifiable via environment variable `API_BASE_URL`)

### Health Check

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Check service status, return drug database and graph statistics |

**Response Example**:
```json
{
  "status": "ok",
  "drugs_loaded": 10,
  "graph_nodes": 45,
  "graph_edges": 120
}
```

### Extraction API

| Method | Path | Description |
|--------|------|-------------|
| POST | `/extract` | Extract SVO triplets from medical record text |

**Request Body**:
```json
{
  "text": "Patient complains of headache, relieved after taking ibuprofen",
  "department": "Cardiology",
  "record_id": "REC001"
}
```

**Response Example**:
```json
{
  "record_id": "REC001",
  "triplets": [
    {
      "symptom": "Headache",
      "drug": "Ibuprofen",
      "relation": "Relieved after treatment",
      "department": "Cardiology",
      "confidence": 0.95
    }
  ],
  "success": true,
  "processing_time": 1.23
}
```

### Graph API

| Method | Path | Description |
|--------|------|-------------|
| POST | `/graph/build` | Build or update causality graph |
| GET | `/graph/stats` | Get graph statistics |
| GET | `/graph/degree` | Get node degree statistics |
| GET | `/graph/communities` | Louvain community detection |
| GET | `/graph/export` | Export graph as JSON |

**Build Graph Request**:
```json
{
  "medical_records_path": "medical_records.json",
  "department": "Cardiology",
  "reset": false
}
```

**Graph Statistics Response**:
```json
{
  "total_nodes": 45,
  "total_edges": 120,
  "symptom_nodes": 25,
  "drug_nodes": 20,
  "departments": ["Cardiology", "Pulmonology"],
  "density": 0.056,
  "avg_degree": 5.33,
  "max_degree": 15,
  "most_connected_drugs": [...],
  "most_connected_symptoms": [...]
}
```

### Detection API

| Method | Path | Description |
|--------|------|-------------|
| POST | `/detect/off-label` | Run off-label detection |
| GET | `/signals` | Get signal list |
| GET | `/signals/history` | Get historical signal trends |

**Detection Request**:
```json
{
  "top_n": 20,
  "min_frequency": 1,
  "min_anomaly_score": 0.0,
  "department": null
}
```

**Signal Response**:
```json
{
  "total_signals": 45,
  "off_label_signals": 12,
  "high_risk_threshold": 0.75,
  "high_risk_signals": [
    {
      "drug_name": "Aspirin",
      "symptom": "Gastric Ulcer",
      "department": "Cardiology",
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

## FAQ

**Q: Shows "API service unavailable"?**
A: Make sure the API service is started:
```bash
cd src/python
python api_server.py
```

**Q: Extraction results are empty?**
A: Check if the graph has been built first, run:
```bash
npx ts-node src/index.ts build-graph -f demo_medical_records.json
```

**Q: How to increase API timeout?**
A: CLI defaults to 60 seconds timeout, adjust via environment variable:
```bash
export API_TIMEOUT=120
```

**Q: Can I use without LLM API?**
A: Yes, use `--mock` parameter or ensure `OPENAI_API_KEY`/`ANTHROPIC_API_KEY` are not set, the system will automatically use Mock mode.

**Q: How to view full API documentation?**
A: After starting API service, visit: http://localhost:8000/docs (Swagger UI)

**Q: Web page fails to load graph?**
A: Ensure API service is running and CORS is enabled. Check browser console for cross-origin errors.

## Use Cases

```bash
cd src/cli
npx ts-node src/index.ts extract --input <medical_record_file>
npx ts-node src/index.ts build-graph
npx ts-node src/index.ts detect
npx ts-node src/index.ts report --output report.csv
```

## Directory Structure

```
symptom-drug-causality-graph/
├── data/                    # Medical records and drug manuals
├── scripts/                 # Demo scripts
│   ├── generate_demo_data.py # Demo data generator
│   └── demo.sh             # One-click demo startup script
├── templates/               # Report templates
├── src/
│   ├── python/             # Python core modules
│   │   ├── data_loader.py  # Medical record reader
│   │   ├── extractor.py    # LLM extraction engine
│   │   ├── graph_builder.py # Graph builder
│   │   ├── anomaly_detector.py # Anomaly detection
│   │   └── api_server.py   # FastAPI service
│   └── cli/                # TypeScript CLI
├── web/                    # Web visualization pages
├── config.yaml             # Configuration file
├── run_demo.py             # Python demo entry
├── Dockerfile
└── docker-compose.yaml
```

## Applicable Scenarios

- Clinical pharmacy monitoring: Discover potential off-label drug use in departments
- Medical insurance office audit: Assist in identifying anomalous drug use signals
- Quality control office analysis: Compare medication patterns across multiple departments

## Disclaimer

This tool is for auxiliary reference only and does not replace professional clinical judgment. Users are responsible for final decisions.

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
