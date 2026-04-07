"""
症状-药物因果图谱异常检测引擎
使用PageRank+异常子图检测发现超适应症用药信号
"""
import networkx as nx
from typing import Dict, List, Optional, Any, Tuple, Set
from dataclasses import dataclass, field
from collections import defaultdict

from graph_schema import NodeType, EdgeType, parse_node_id
from drug_db import DrugDatabase, Drug


@dataclass
class OffLabelSignal:
    """超适应症信号"""
    drug_name: str
    symptom: str
    department: str
    frequency: int  # 频次
    evidence: List[str] = field(default_factory=list)  # 证据列表（病历ID）
    pagerank_score: float = 0.0
    anomaly_score: float = 0.0
    is_indicated: bool = False  # 是否为正式适应症
    indication_severity: str = ""  # 适应症严重度
    confidence: float = 0.0  # 综合置信度

    def to_dict(self) -> Dict[str, Any]:
        return {
            "drug_name": self.drug_name,
            "symptom": self.symptom,
            "department": self.department,
            "frequency": self.frequency,
            "evidence": self.evidence,
            "pagerank_score": round(self.pagerank_score, 6),
            "anomaly_score": round(self.anomaly_score, 6),
            "is_indicated": self.is_indicated,
            "indication_severity": self.indication_severity,
            "confidence": round(self.confidence, 6)
        }


class AnomalyDetector:
    """异常检测引擎"""

    def __init__(self, drug_db: DrugDatabase = None):
        """
        初始化异常检测引擎

        Args:
            drug_db: 药品数据库（包含说明书适应症信息）
        """
        self.drug_db = drug_db
        self._pagerank_scores: Dict[str, float] = {}
        self._drug_symptom_freq: Dict[Tuple[str, str], Dict[str, Any]] = defaultdict(lambda: {
            "frequency": 0,
            "evidence": [],
            "departments": set(),
            "total_weight": 0.0
        })

    def set_drug_db(self, drug_db: DrugDatabase) -> None:
        """设置药品数据库"""
        self.drug_db = drug_db

    def compute_pagerank(
        self,
        graph: nx.DiGraph,
        alpha: float = 0.85,
        max_iter: int = 100
    ) -> Dict[str, float]:
        """
        计算药物节点PageRank

        Args:
            graph: NetworkX有向图
            alpha: 阻尼系数
            max_iter: 最大迭代次数

        Returns:
            节点ID -> PageRank分数 字典
        """
        if graph.number_of_nodes() == 0:
            return {}

        try:
            # PageRank计算
            pagerank = nx.pagerank(graph, alpha=alpha, max_iter=max_iter)
            self._pagerank_scores = pagerank
        except Exception:
            # 如果PageRank收敛失败，使用度中心性作为fallback
            pagerank = nx.degree_centrality(graph)
            # 归一化
            max_degree = max(pagerank.values()) if pagerank else 1
            pagerank = {k: v / max_degree for k, v in pagerank.items()}
            self._pagerank_scores = pagerank

        return self._pagerank_scores

    def get_drug_pagerank(self, drug_name: str, department: str = None) -> float:
        """
        获取特定药物的PageRank分数

        Args:
            drug_name: 药物名称
            department: 科室（可选）

        Returns:
            PageRank分数
        """
        # 构建可能的节点ID
        if department:
            node_id = f"drug:{department}:{drug_name}"
            if node_id in self._pagerank_scores:
                return self._pagerank_scores[node_id]

        # 尝试无科室的节点ID
        node_id = f"drug:{drug_name}"
        if node_id in self._pagerank_scores:
            return self._pagerank_scores[node_id]

        # 模糊匹配
        for nid, score in self._pagerank_scores.items():
            if drug_name in nid and nid.startswith("drug:"):
                return score

        return 0.0

    def compare_with_drug_manual(
        self,
        drug_name: str,
        symptom: str
    ) -> Tuple[bool, str]:
        """
        将图谱中的药物-症状关联与说明书适应症比对

        Args:
            drug_name: 药物名称
            symptom: 症状名称

        Returns:
            (是否有适应症, 适应症严重度)
        """
        if not self.drug_db:
            return False, ""

        drug = self.drug_db.get_drug_by_name(drug_name)
        if not drug:
            return False, ""

        # 检查是否在适应症列表中
        for indication in drug.indications:
            if symptom.lower() in indication.symptom.lower() or \
               indication.symptom.lower() in symptom.lower():
                return True, indication.severity

        return False, ""

    def _collect_drug_symptom_stats(self, graph: nx.DiGraph) -> None:
        """
        收集图中药物-症状关联的统计数据

        Args:
            graph: NetworkX有向图
        """
        self._drug_symptom_freq.clear()

        for source, target, edge_data in graph.edges(data=True):
            source_type, source_dept, source_name = parse_node_id(source)
            target_type, target_dept, target_name = parse_node_id(target)

            if source_type != NodeType.DRUG or target_type != NodeType.SYMPTOM:
                continue

            key = (source_name, target_name)
            self._drug_symptom_freq[key]["frequency"] += 1
            self._drug_symptom_freq[key]["total_weight"] += edge_data.get("weight", 1.0)
            self._drug_symptom_freq[key]["departments"].add(source_dept or "unknown")

            evidence = edge_data.get("evidence", [])
            if isinstance(evidence, list):
                self._drug_symptom_freq[key]["evidence"].extend(evidence)
            else:
                self._drug_symptom_freq[key]["evidence"].append(str(evidence))

    def anomaly_scoring(
        self,
        drug_name: str,
        symptom: str,
        frequency: int,
        pagerank_score: float,
        evidence_count: int,
        is_indicated: bool,
        indication_severity: str = ""
    ) -> float:
        """
        计算综合异常分数

        公式：频次 × PageRank权重 × 证据强度 × 适应症系数

        Args:
            drug_name: 药物名称
            symptom: 症状
            frequency: 出现频次
            pagerank_score: PageRank分数
            evidence_count: 证据数量
            is_indicated: 是否为正式适应症
            indication_severity: 适应症严重度

        Returns:
            异常分数
        """
        # 基础分数 = 频次
        base_score = float(frequency)

        # PageRank权重因子（0.1 - 1.0）
        pagerank_factor = 0.1 + pagerank_score * 0.9

        # 证据强度因子（log平滑）
        import math
        evidence_factor = 1.0 + math.log1p(evidence_count)

        # 适应症系数：非适应症信号获得更高权重
        if is_indicated:
            if indication_severity == "main":
                indication_factor = 0.1  # 主要适应症，极低异常
            else:
                indication_factor = 0.3  # 次要适应症，低异常
        else:
            indication_factor = 2.0  # 非适应症，高异常

        # 综合分数
        anomaly_score = base_score * pagerank_factor * evidence_factor * indication_factor

        return anomaly_score

    def detect_off_label_signals(
        self,
        graph: nx.DiGraph,
        top_n: int = 20,
        min_frequency: int = 1,
        min_anomaly_score: float = 0.0
    ) -> List[OffLabelSignal]:
        """
        检测超适应症信号

        Args:
            graph: NetworkX有向图
            top_n: 返回前N个可疑信号
            min_frequency: 最小频次阈值
            min_anomaly_score: 最小异常分数阈值

        Returns:
            超适应症信号列表，按异常分数降序
        """
        if graph.number_of_nodes() == 0:
            return []

        # 1. 计算PageRank
        self.compute_pagerank(graph)

        # 2. 收集药物-症状统计
        self._collect_drug_symptom_stats(graph)

        # 3. 生成信号列表
        signals: List[OffLabelSignal] = []

        for (drug_name, symptom), stats in self._drug_symptom_freq.items():
            frequency = stats["frequency"]
            departments = stats["departments"]
            evidence_list = stats["evidence"]

            if frequency < min_frequency:
                continue

            # 获取PageRank分数
            primary_dept = list(departments)[0] if departments else None
            pagerank = self.get_drug_pagerank(drug_name, primary_dept)

            # 与药品说明书比对
            is_indicated, indication_severity = self.compare_with_drug_manual(
                drug_name, symptom
            )

            # 计算异常分数
            anomaly_score = self.anomaly_scoring(
                drug_name=drug_name,
                symptom=symptom,
                frequency=frequency,
                pagerank_score=pagerank,
                evidence_count=len(evidence_list),
                is_indicated=is_indicated,
                indication_severity=indication_severity
            )

            if anomaly_score < min_anomaly_score:
                continue

            # 为每个科室生成独立信号
            for dept in departments:
                signal = OffLabelSignal(
                    drug_name=drug_name,
                    symptom=symptom,
                    department=dept,
                    frequency=frequency,
                    evidence=evidence_list.copy(),
                    pagerank_score=pagerank,
                    anomaly_score=anomaly_score,
                    is_indicated=is_indicated,
                    indication_severity=indication_severity,
                    confidence=min(1.0, frequency / 10.0 + pagerank * 0.3)
                )
                signals.append(signal)

        # 4. 按异常分数降序排序
        signals.sort(key=lambda s: s.anomaly_score, reverse=True)

        # 5. 返回TOP N
        return signals[:top_n]

    def get_off_label_by_department(
        self,
        graph: nx.DiGraph,
        department: str,
        top_n: int = 10
    ) -> List[OffLabelSignal]:
        """
        按科室获取超适应症信号

        Args:
            graph: NetworkX有向图
            department: 科室名称
            top_n: 返回前N个

        Returns:
            该科室的超适应症信号列表
        """
        all_signals = self.detect_off_label_signals(graph, top_n=top_n * 2)
        dept_signals = [s for s in all_signals if s.department == department]
        return dept_signals[:top_n]

    def get_undetected_signals(
        self,
        graph: nx.DiGraph,
        top_n: int = 20
    ) -> List[OffLabelSignal]:
        """
        仅获取非适应症（真正超适应症）信号

        Args:
            graph: NetworkX有向图
            top_n: 返回前N个

        Returns:
            非适应症信号列表
        """
        all_signals = self.detect_off_label_signals(graph, top_n=top_n * 3)
        return [s for s in all_signals if not s.is_indicated][:top_n]

    def generate_report(
        self,
        signals: List[OffLabelSignal],
        include_indicated: bool = False
    ) -> Dict[str, Any]:
        """
        生成信号报告

        Args:
            signals: 信号列表
            include_indicated: 是否包含正式适应症

        Returns:
            报告字典
        """
        filtered = signals if include_indicated else [s for s in signals if not s.is_indicated]

        if not filtered:
            return {
                "total_signals": 0,
                "off_label_signals": 0,
                "high_risk_signals": [],
                "summary": "未发现超适应症信号"
            }

        # 统计
        total_evidence = sum(s.frequency for s in filtered)
        avg_anomaly = sum(s.anomaly_score for s in filtered) / len(filtered)

        # 高风险信号（异常分数 > 均值 + 1标准差）
        import statistics
        scores = [s.anomaly_score for s in filtered]
        threshold = statistics.mean(scores) + statistics.stdev(scores) if len(scores) > 1 else scores[0]
        high_risk = [s for s in filtered if s.anomaly_score >= threshold][:10]

        return {
            "total_signals": len(filtered),
            "total_evidence_count": total_evidence,
            "average_anomaly_score": round(avg_anomaly, 4),
            "high_risk_threshold": round(threshold, 4),
            "high_risk_signals": [s.to_dict() for s in high_risk],
            "all_signals": [s.to_dict() for s in filtered]
        }


def run_detection(
    graph: nx.DiGraph,
    drug_db: DrugDatabase,
    top_n: int = 20,
    department: str = None
) -> Dict[str, Any]:
    """
    便捷函数：运行完整异常检测流程

    Args:
        graph: NetworkX有向图
        drug_db: 药品数据库
        top_n: 返回前N个信号
        department: 科室筛选（可选）

    Returns:
        检测结果报告
    """
    detector = AnomalyDetector(drug_db=drug_db)

    if department:
        signals = detector.get_off_label_by_department(graph, department, top_n=top_n)
    else:
        signals = detector.detect_off_label_signals(graph, top_n=top_n)

    report = detector.generate_report(signals, include_indicated=False)
    report["detector_version"] = "1.0.0"

    return report
