"""
症状-药物因果图谱超适应症预警系统 - FastAPI服务层
提供REST API供CLI和Web前端调用
"""
import os
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import uvicorn

# 添加父目录到路径以便导入模块
sys.path.insert(0, str(Path(__file__).parent))

from data_loader import MedicalRecordLoader, MedicalRecord
from drug_db import DrugDatabase
from extractor import create_extractor, BatchExtractor, ExtractionResult
from graph_builder import GraphBuilder
from anomaly_detector import AnomalyDetector, OffLabelSignal, run_detection


# ============== 全局状态 ==============
class AppState:
    """应用全局状态"""
    graph_builder: GraphBuilder
    drug_db: DrugDatabase
    extractor: BatchExtractor
    anomaly_detector: AnomalyDetector
    last_extraction_results: List[ExtractionResult]
    last_signals: List[Dict[str, Any]]
    signals_history: List[Dict[str, Any]]  # 信号历史记录

    def __init__(self):
        self.graph_builder = GraphBuilder()
        self.drug_db = DrugDatabase()
        self.extractor = None
        self.anomaly_detector = AnomalyDetector()
        self.last_extraction_results = []
        self.last_signals = []
        self.signals_history = []

    def initialize(self, data_dir: str = None, drug_db_path: str = None, use_mock: bool = True):
        """初始化组件"""
        # 加载药品数据库
        if drug_db_path and Path(drug_db_path).exists():
            self.drug_db.load_from_json(drug_db_path)
        elif data_dir:
            drug_path = Path(data_dir) / "drug_manual.json"
            if drug_path.exists():
                self.drug_db.load_from_json(str(drug_path))

        # 初始化异常检测器
        self.anomaly_detector.set_drug_db(self.drug_db)

        # 初始化抽取得引擎
        extractor = create_extractor(provider="mock" if use_mock else None)
        self.extractor = BatchExtractor(extractor)

        print(f"[API] 初始化完成 - 药品库: {len(self.drug_db.get_all_drugs())} 种")


# 全局状态实例
state = AppState()


# ============== 请求/响应模型 ==============
class ExtractRequest(BaseModel):
    """抽取请求"""
    text: str = Field(..., description="病历文本内容")
    department: str = Field(..., description="科室名称")
    record_id: Optional[str] = Field(None, description="病历ID")


class ExtractResultResponse(BaseModel):
    """抽取结果响应"""
    record_id: str
    triplets: List[Dict[str, Any]]
    success: bool
    error: Optional[str] = None
    processing_time: float


class BuildGraphRequest(BaseModel):
    """构建图谱请求"""
    medical_records_path: Optional[str] = Field(None, description="病历JSON文件路径")
    extraction_results: Optional[List[Dict[str, Any]]] = Field(None, description="已有的抽取结果")
    department: Optional[str] = Field(None, description="科室筛选（可选）")
    reset: bool = Field(False, description="是否重置现有图谱")


class GraphStatsResponse(BaseModel):
    """图谱统计响应"""
    total_nodes: int
    total_edges: int
    symptom_nodes: int
    drug_nodes: int
    departments: List[str]
    density: float
    avg_degree: float
    max_degree: float
    most_connected_drugs: List[Dict[str, Any]]
    most_connected_symptoms: List[Dict[str, Any]]


class DetectOffLabelRequest(BaseModel):
    """异常检测请求"""
    top_n: int = Field(20, description="返回前N个信号", ge=1, le=100)
    min_frequency: int = Field(1, description="最小频次阈值", ge=0)
    min_anomaly_score: float = Field(0.0, description="最小异常分数阈值", ge=0)
    department: Optional[str] = Field(None, description="科室筛选（可选）")


class OffLabelSignalResponse(BaseModel):
    """超适应症信号响应"""
    drug_name: str
    symptom: str
    department: str
    frequency: int
    evidence: List[str]
    pagerank_score: float
    anomaly_score: float
    is_indicated: bool
    indication_severity: str
    confidence: float


class SignalsResponse(BaseModel):
    """信号列表响应"""
    total_signals: int
    off_label_signals: int
    high_risk_threshold: float
    high_risk_signals: List[Dict[str, Any]]
    all_signals: List[Dict[str, Any]]


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    drugs_loaded: int
    graph_nodes: int
    graph_edges: int


class DegreeStatsResponse(BaseModel):
    """度数统计响应"""
    total_nodes: int
    drug_degrees: List[Dict[str, Any]]
    symptom_degrees: List[Dict[str, Any]]
    avg_drug_degree: float
    avg_symptom_degree: float
    max_drug_degree: int
    max_symptom_degree: int


class CommunityResponse(BaseModel):
    """社区检测响应"""
    num_communities: int
    communities: List[Dict[str, Any]]
    node_to_community: Dict[str, int]


class SignalHistoryResponse(BaseModel):
    """信号历史响应"""
    total_runs: int
    history: List[Dict[str, Any]]


# ============== FastAPI应用 ==============
@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化
    data_dir = Path(__file__).parent.parent.parent / "data"
    drug_db_path = data_dir / "drug_manual.json"
    use_mock = "OPENAI_API_KEY" not in os.environ and "ANTHROPIC_API_KEY" not in os.environ
    state.initialize(
        data_dir=str(data_dir),
        drug_db_path=str(drug_db_path) if drug_db_path.exists() else None,
        use_mock=use_mock
    )
    yield
    # 关闭时清理
    print("[API] 服务关闭")


app = FastAPI(
    title="症状-药物因果图谱API",
    description="超适应症用药信号检测REST API",
    version="1.0.0",
    lifespan=lifespan
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============== API端点 ==============
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查端点"""
    stats = state.graph_builder.graph_statistics()
    return HealthResponse(
        status="ok",
        drugs_loaded=len(state.drug_db.get_all_drugs()),
        graph_nodes=stats["total_nodes"],
        graph_edges=stats["total_edges"]
    )


@app.post("/extract", response_model=ExtractResultResponse)
async def extract_from_text(request: ExtractRequest):
    """
    从病历文本抽取SVO三元组

    - **text**: 病历文本内容
    - **department**: 科室名称
    - **record_id**: 可选的病历ID
    """
    try:
        # 创建临时病历对象
        record = MedicalRecord(
            record_id=request.record_id or f"temp_{id(request)}",
            patient_id="temp",
            department=request.department,
            department_code="",
            symptoms=[],
            drug_orders=[],
            timestamp="",
            chief_complaint=request.text
        )

        # 执行抽取
        result = state.extractor.extractor.extract_from_record(record)

        return ExtractResultResponse(
            record_id=result.record_id,
            triplets=result.triplets,
            success=result.success,
            error=result.error,
            processing_time=result.processing_time
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"抽取失败: {str(e)}")


@app.post("/graph/build")
async def build_graph(request: BuildGraphRequest):
    """
    构建或更新因果图谱

    - **medical_records_path**: 病历JSON文件路径（可选）
    - **extraction_results**: 已有的抽取结果列表（可选）
    - **department**: 科室筛选（可选）
    - **reset**: 是否重置现有图谱
    """
    try:
        if request.reset:
            state.graph_builder.reset()
            print("[API] 图谱已重置")

        edges_added = 0

        # 方式1：从文件加载病历并抽取
        if request.medical_records_path:
            data_dir = Path(__file__).parent.parent.parent / "data"
            full_path = data_dir / request.medical_records_path
            if not full_path.exists():
                raise HTTPException(status_code=404, detail=f"病历文件不存在: {full_path}")

            loader = MedicalRecordLoader(data_dir=str(data_dir))
            records = loader.load_from_json(request.medical_records_path)

            if request.department:
                records = [r for r in records if r.department == request.department]

            # 批量抽取
            results = state.extractor.extract_from_records(
                records,
                delay=0.3,
                verbose=False
            )
            state.last_extraction_results = results

            # 添加到图谱
            for result in results:
                if result.success:
                    count = state.graph_builder.add_extraction_result_to_graph(
                        result.triplets,
                        record_id=result.record_id
                    )
                    edges_added += count

        # 方式2：直接添加抽取结果
        if request.extraction_results:
            for extraction in request.extraction_results:
                triplets = extraction.get("triplets", [])
                record_id = extraction.get("record_id", "unknown")
                count = state.graph_builder.add_extraction_result_to_graph(
                    triplets,
                    record_id=record_id
                )
                edges_added += count

        stats = state.graph_builder.graph_statistics()

        return {
            "message": f"成功添加 {edges_added} 条边到图谱",
            "edges_added": edges_added,
            "graph_stats": stats
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"图谱构建失败: {str(e)}")


@app.get("/graph/stats", response_model=GraphStatsResponse)
async def get_graph_stats():
    """获取图谱统计信息"""
    try:
        stats = state.graph_builder.graph_statistics()
        return GraphStatsResponse(**stats)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取统计失败: {str(e)}")


@app.post("/detect/off-label")
async def detect_off_label(request: DetectOffLabelRequest):
    """
    运行超适应症用药检测

    - **top_n**: 返回前N个信号
    - **min_frequency**: 最小频次阈值
    - **min_anomaly_score**: 最小异常分数阈值
    - **department**: 科室筛选（可选）
    """
    try:
        graph = state.graph_builder.get_graph()
        if graph.number_of_nodes() == 0:
            raise HTTPException(status_code=400, detail="图谱为空，请先构建图谱")

        # 设置药品数据库
        state.anomaly_detector.set_drug_db(state.drug_db)

        # 按科室筛选
        if request.department:
            subgraph = state.graph_builder.get_dept_subgraph(request.department)
            signals = state.anomaly_detector.detect_off_label_signals(
                subgraph,
                top_n=request.top_n,
                min_frequency=request.min_frequency,
                min_anomaly_score=request.min_anomaly_score
            )
        else:
            signals = state.anomaly_detector.detect_off_label_signals(
                graph,
                top_n=request.top_n,
                min_frequency=request.min_frequency,
                min_anomaly_score=request.min_anomaly_score
            )

        # 生成报告
        report = state.anomaly_detector.generate_report(signals, include_indicated=False)
        state.last_signals = report.get("all_signals", [])

        # 保存到历史记录
        from datetime import datetime
        history_entry = {
            "timestamp": datetime.now().isoformat(),
            "run_params": {
                "top_n": request.top_n,
                "min_frequency": request.min_frequency,
                "min_anomaly_score": request.min_anomaly_score,
                "department": request.department
            },
            "stats": {
                "total_signals": report.get("total_signals", 0),
                "off_label_signals": report.get("off_label_signals", 0),
                "high_risk_threshold": report.get("high_risk_threshold", 0),
                "average_anomaly_score": report.get("average_anomaly_score", 0)
            },
            "top_signals": report.get("high_risk_signals", [])[:5]
        }
        state.signals_history.append(history_entry)

        return SignalsResponse(**report)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"检测失败: {str(e)}")


@app.get("/signals")
async def get_signals(
    top_n: int = Query(20, description="返回前N个信号", ge=1, le=100),
    department: Optional[str] = Query(None, description="科室筛选")
):
    """
    获取超适应症信号列表

    使用上一次检测的结果
    """
    try:
        if not state.last_signals:
            # 如果没有检测结果，先运行检测
            graph = state.graph_builder.get_graph()
            if graph.number_of_nodes() > 0:
                state.anomaly_detector.set_drug_db(state.drug_db)
                signals = state.anomaly_detector.detect_off_label_signals(graph, top_n=top_n)
                report = state.anomaly_detector.generate_report(signals, include_indicated=False)
                state.last_signals = report.get("all_signals", [])
            else:
                return SignalsResponse(
                    total_signals=0,
                    off_label_signals=0,
                    high_risk_threshold=0.0,
                    high_risk_signals=[],
                    all_signals=[]
                )

        # 按科室筛选
        filtered = state.last_signals
        if department:
            filtered = [s for s in filtered if s.get("department") == department]

        # 限制数量
        filtered = filtered[:top_n]

        # 计算高风险阈值
        import statistics
        scores = [s.get("anomaly_score", 0) for s in filtered]
        threshold = statistics.mean(scores) + statistics.stdev(scores) if len(scores) > 1 else (scores[0] if scores else 0)

        high_risk = [s for s in filtered if s.get("anomaly_score", 0) >= threshold][:10]

        return SignalsResponse(
            total_signals=len(filtered),
            off_label_signals=len([s for s in filtered if not s.get("is_indicated")]),
            high_risk_threshold=round(threshold, 4),
            high_risk_signals=high_risk,
            all_signals=filtered
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取信号失败: {str(e)}")


@app.get("/graph/export")
async def export_graph():
    """导出图谱为字典格式"""
    try:
        return state.graph_builder.to_dict()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"导出图谱失败: {str(e)}")


@app.get("/graph/degree", response_model=DegreeStatsResponse)
async def get_degree_stats():
    """
    获取节点度数统计

    返回哪些药物连接最多症状，以及各类节点的度数分布
    """
    try:
        stats = state.graph_builder.get_degree_statistics()
        return DegreeStatsResponse(**stats)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取度数统计失败: {str(e)}")


@app.get("/graph/communities")
async def get_communities(
    resolution: float = Query(1.0, description="Louvain分辨率参数", ge=0.1, le=10.0)
):
    """
    使用Louvain算法检测用药集群（社区）

    - **resolution**: 分辨率参数，越大社区越小越多
    """
    try:
        result = state.graph_builder.get_communities(resolution=resolution)
        return CommunityResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"社区检测失败: {str(e)}")


@app.get("/signals/history", response_model=SignalHistoryResponse)
async def get_signals_history():
    """
    获取历史信号趋势

    返回多次检测的结果记录，用于观察信号变化趋势
    """
    try:
        return SignalHistoryResponse(
            total_runs=len(state.signals_history),
            history=state.signals_history
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取历史信号失败: {str(e)}")


# ============== 启动脚本 ==============
def run_server(host: str = "0.0.0.0", port: int = 8000, reload: bool = False):
    """启动API服务器"""
    uvicorn.run(
        "api_server:app",
        host=host,
        port=port,
        reload=reload,
        log_level="info"
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="症状-药物因果图谱API服务")
    parser.add_argument("--host", default="0.0.0.0", help="监听地址")
    parser.add_argument("--port", type=int, default=8000, help="监听端口")
    parser.add_argument("--reload", action="store_true", help="开发模式热重载")
    args = parser.parse_args()

    run_server(host=args.host, port=args.port, reload=args.reload)