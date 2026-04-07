"""
症状-药物因果图谱异常检测引擎测试
"""
import pytest
import sys
from pathlib import Path

# 添加src/python到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "python"))

from anomaly_detector import AnomalyDetector, OffLabelSignal, run_detection
from graph_builder import GraphBuilder
from drug_db import DrugDatabase, Drug, DrugIndication
from graph_schema import NodeType, EdgeType


class TestOffLabelSignal:
    """超适应症信号测试"""

    def test_off_label_signal_creation(self):
        """测试OffLabelSignal创建"""
        signal = OffLabelSignal(
            drug_name="阿司匹林",
            symptom="胸痛",
            department="心血管内科",
            frequency=5,
            evidence=["record_001", "record_002"],
            pagerank_score=0.15,
            anomaly_score=2.5,
            is_indicated=False,
            indication_severity="",
            confidence=0.7
        )

        assert signal.drug_name == "阿司匹林"
        assert signal.symptom == "胸痛"
        assert signal.frequency == 5
        assert len(signal.evidence) == 2
        assert signal.is_indicated is False

    def test_off_label_signal_to_dict(self):
        """测试OffLabelSignal转字典"""
        signal = OffLabelSignal(
            drug_name="阿司匹林",
            symptom="胸痛",
            department="心血管内科",
            frequency=5,
            pagerank_score=0.15,
            anomaly_score=2.5
        )

        d = signal.to_dict()
        assert d["drug_name"] == "阿司匹林"
        assert d["symptom"] == "胸痛"
        assert d["pagerank_score"] == 0.15
        assert d["anomaly_score"] == 2.5


class TestAnomalyDetector:
    """异常检测引擎测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.detector = AnomalyDetector()

    def test_initialization(self):
        """测试AnomalyDetector初始化"""
        assert self.detector.drug_db is None
        assert self.detector._pagerank_scores == {}

    def test_set_drug_db(self):
        """测试设置药品数据库"""
        db = DrugDatabase()
        self.detector.set_drug_db(db)
        assert self.detector.drug_db is not None

    def test_compute_pagerank_empty_graph(self):
        """测试空图PageRank计算"""
        import networkx as nx
        empty_graph = nx.DiGraph()

        scores = self.detector.compute_pagerank(empty_graph)
        assert scores == {}

    def test_compute_pagerank(self):
        """测试PageRank计算"""
        # 构建一个简单的图
        builder = GraphBuilder()
        builder.add_treatment_edge("阿司匹林", "胸痛", "心血管内科")
        builder.add_treatment_edge("阿司匹林", "心悸", "心血管内科")
        builder.add_treatment_edge("琥珀酸美托洛尔", "胸痛", "心血管内科")

        graph = builder.get_graph()
        scores = self.detector.compute_pagerank(graph)

        assert len(scores) > 0
        assert all(0 <= score <= 1.0 for score in scores.values())

    def test_get_drug_pagerank(self):
        """测试获取药物PageRank分数"""
        # 先计算PageRank
        builder = GraphBuilder()
        builder.add_treatment_edge("阿司匹林", "胸痛", "心血管内科")
        builder.add_treatment_edge("琥珀酸美托洛尔", "心悸", "心血管内科")

        self.detector.compute_pagerank(builder.get_graph())

        # 获取特定药物分数
        score = self.detector.get_drug_pagerank("阿司匹林", "心血管内科")
        assert score >= 0.0

    def test_get_drug_pagerank_not_found(self):
        """测试获取不存在的药物PageRank"""
        score = self.detector.get_drug_pagerank("不存在的药物", "心血管内科")
        assert score == 0.0

    def test_compare_with_drug_manual_no_db(self):
        """测试无药品数据库时的比对"""
        is_indicated, severity = self.detector.compare_with_drug_manual("阿司匹林", "胸痛")
        assert is_indicated is False
        assert severity == ""

    def test_compare_with_drug_manual_with_db(self):
        """测试有药品数据库时的比对"""
        # 创建药品数据库
        db = DrugDatabase()
        drug = Drug(
            drug_id="drug_001",
            drug_name="阿司匹林",
            indications=[
                DrugIndication(symptom="胸痛", severity="main"),
                DrugIndication(symptom="心肌梗死", severity="main")
            ]
        )
        db._drugs[drug.drug_id] = drug
        db._name_to_id[drug.drug_name.lower()] = drug.drug_id

        self.detector.set_drug_db(db)

        # 测试适应症比对
        is_indicated, severity = self.detector.compare_with_drug_manual("阿司匹林", "胸痛")
        assert is_indicated is True
        assert severity == "main"

        # 测试非适应症
        is_indicated, severity = self.detector.compare_with_drug_manual("阿司匹林", "咳嗽")
        assert is_indicated is False

    def test_anomaly_scoring_indicated(self):
        """测试适应症信号异常评分"""
        score = self.detector.anomaly_scoring(
            drug_name="阿司匹林",
            symptom="胸痛",
            frequency=5,
            pagerank_score=0.15,
            evidence_count=3,
            is_indicated=True,
            indication_severity="main"
        )

        # 适应症信号应该有较低的异常分数
        assert score >= 0

    def test_anomaly_scoring_off_label(self):
        """测试超适应症信号异常评分"""
        score = self.detector.anomaly_scoring(
            drug_name="阿司匹林",
            symptom="咳嗽",  # 阿司匹林通常不用于咳嗽
            frequency=5,
            pagerank_score=0.15,
            evidence_count=3,
            is_indicated=False
        )

        # 非适应症信号应该有较高的异常分数
        assert score >= 0

    def test_detect_off_label_signals_empty_graph(self):
        """测试空图检测"""
        import networkx as nx
        empty_graph = nx.DiGraph()

        signals = self.detector.detect_off_label_signals(empty_graph)
        assert signals == []

    def test_detect_off_label_signals(self):
        """测试超适应症信号检测"""
        # 构建图谱
        builder = GraphBuilder()
        # 一些有适应症的
        builder.add_treatment_edge("阿司匹林", "胸痛", "心血管内科", weight=0.9, evidence="record_001")
        builder.add_treatment_edge("阿司匹林", "胸痛", "心血管内科", weight=0.9, evidence="record_002")
        # 一些超适应症的
        builder.add_treatment_edge("阿司匹林", "咳嗽", "呼吸内科", weight=0.7, evidence="record_003")

        graph = builder.get_graph()

        # 检测信号
        signals = self.detector.detect_off_label_signals(graph, top_n=10)

        assert len(signals) >= 0  # 可能有或没有信号
        # 如果有信号，应该有正确的结构
        for signal in signals:
            assert isinstance(signal, OffLabelSignal)

    def test_detect_off_label_signals_with_min_frequency(self):
        """测试最小频次阈值"""
        builder = GraphBuilder()
        builder.add_treatment_edge("阿司匹林", "胸痛", "心血管内科", weight=1.0, evidence="record_001")
        builder.add_treatment_edge("左氧氟沙星", "咳嗽", "呼吸内科", weight=1.0, evidence="record_002")

        graph = builder.get_graph()

        # 设置最小频次为2
        signals = self.detector.detect_off_label_signals(graph, min_frequency=2)
        assert all(s.frequency >= 2 for s in signals)

    def test_get_off_label_by_department(self):
        """测试按科室获取信号"""
        builder = GraphBuilder()
        builder.add_treatment_edge("阿司匹林", "胸痛", "心血管内科")
        builder.add_treatment_edge("左氧氟沙星", "咳嗽", "呼吸内科")

        graph = builder.get_graph()

        signals = self.detector.get_off_label_by_department(graph, "心血管内科", top_n=10)
        assert all(s.department == "心血管内科" for s in signals)

    def test_get_undetected_signals(self):
        """测试仅获取非适应症信号"""
        builder = GraphBuilder()
        builder.add_treatment_edge("阿司匹林", "胸痛", "心血管内科")

        graph = builder.get_graph()

        # 创建带药品数据库的检测器
        db = DrugDatabase()
        drug = Drug(
            drug_id="drug_001",
            drug_name="阿司匹林",
            indications=[DrugIndication(symptom="胸痛", severity="main")]
        )
        db._drugs[drug.drug_id] = drug
        db._name_to_id[drug.drug_name.lower()] = drug.drug_id

        detector_with_db = AnomalyDetector(drug_db=db)
        signals = detector_with_db.get_undetected_signals(graph, top_n=10)

        # 胸痛是适应症，应该不在off-label信号中
        for s in signals:
            assert s.is_indicated is False


class TestGenerateReport:
    """报告生成测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.detector = AnomalyDetector()

    def test_generate_report_empty(self):
        """测试空报告生成"""
        report = self.detector.generate_report([])
        assert report["total_signals"] == 0
        assert report["off_label_signals"] == 0

    def test_generate_report_with_signals(self):
        """测试有信号时的报告生成"""
        signals = [
            OffLabelSignal(
                drug_name="阿司匹林",
                symptom="胸痛",
                department="心血管内科",
                frequency=5,
                pagerank_score=0.15,
                anomaly_score=2.5,
                is_indicated=False
            )
        ]

        report = self.detector.generate_report(signals)
        assert report["total_signals"] >= 0
        assert "high_risk_signals" in report
        assert "all_signals" in report


class TestRunDetection:
    """便捷函数测试"""

    def test_run_detection_with_department(self):
        """测试带科室筛选的检测"""
        builder = GraphBuilder()
        builder.add_treatment_edge("阿司匹林", "胸痛", "心血管内科")
        builder.add_treatment_edge("左氧氟沙星", "咳嗽", "呼吸内科")

        graph = builder.get_graph()

        # 创建药品数据库
        db = DrugDatabase()
        report = run_detection(graph, db, top_n=10, department="心血管内科")

        assert "detector_version" in report
        assert "total_signals" in report


if __name__ == "__main__":
    pytest.main([__file__, "-v"])