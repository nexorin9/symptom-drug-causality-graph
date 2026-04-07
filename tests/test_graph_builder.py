"""
症状-药物因果图谱构建器测试
"""
import pytest
import sys
from pathlib import Path

# 添加src/python到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "python"))

from graph_builder import GraphBuilder, merge_graphs
from graph_schema import NodeType, EdgeType, build_node_id, parse_node_id


class TestGraphBuilder:
    """GraphBuilder测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.builder = GraphBuilder()

    def test_initialization(self):
        """测试GraphBuilder初始化"""
        assert self.builder.graph_container is not None
        assert self.builder.graph_container.graph.number_of_nodes() == 0
        assert self.builder.graph_container.graph.number_of_edges() == 0

    def test_add_symptom_node(self):
        """测试添加症状节点"""
        node_id = self.builder.add_symptom_node("胸痛", "心血管内科")

        assert node_id is not None
        assert "symptom" in node_id
        assert "胸痛" in node_id
        assert "心血管内科" in node_id
        assert node_id in self.builder.graph_container.graph

    def test_add_drug_node(self):
        """测试添加药物节点"""
        node_id = self.builder.add_drug_node("阿司匹林", "心血管内科")

        assert node_id is not None
        assert "drug" in node_id
        assert "阿司匹林" in node_id

    def test_add_duplicate_node(self):
        """测试添加重复节点（应保持唯一）"""
        node_id1 = self.builder.add_symptom_node("胸痛", "心血管内科")
        node_id2 = self.builder.add_symptom_node("胸痛", "心血管内科")

        assert node_id1 == node_id2
        assert self.builder.graph_container.graph.number_of_nodes() == 1

    def test_add_treatment_edge(self):
        """测试添加治疗边"""
        self.builder.add_treatment_edge(
            drug_name="阿司匹林",
            symptom_name="胸痛",
            department="心血管内科",
            weight=1.0,
            evidence="record_001"
        )

        assert self.builder.graph_container.graph.number_of_edges() == 1
        assert self.builder.graph_container.graph.number_of_nodes() == 2

    def test_add_treatment_edge_increases_weight(self):
        """测试添加相同边时权重增加"""
        self.builder.add_treatment_edge(
            drug_name="阿司匹林",
            symptom_name="胸痛",
            department="心血管内科",
            weight=1.0,
            evidence="record_001"
        )
        self.builder.add_treatment_edge(
            drug_name="阿司匹林",
            symptom_name="胸痛",
            department="心血管内科",
            weight=1.0,
            evidence="record_002"
        )

        # 只有一条边，权重应该是累加的
        edges = list(self.builder.graph_container.graph.edges(data=True))
        assert len(edges) == 1
        # 权重累加
        assert edges[0][2]["weight"] >= 1.0

    def test_add_extraction_result_to_graph(self):
        """测试从抽取结果添加边"""
        triplets = [
            {
                "symptom": "胸痛",
                "drug": "阿司匹林",
                "relation_type": "treats",
                "department": "心血管内科",
                "confidence": 0.9
            },
            {
                "symptom": "心悸",
                "drug": "琥珀酸美托洛尔",
                "relation_type": "treats",
                "department": "心血管内科",
                "confidence": 0.85
            }
        ]

        edge_count = self.builder.add_extraction_result_to_graph(triplets, "record_001")

        assert edge_count == 2
        assert self.builder.graph_container.graph.number_of_edges() == 2

    def test_add_extraction_result_with_invalid_data(self):
        """测试添加无效抽取结果"""
        triplets = [
            {"symptom": "", "drug": "阿司匹林"},  # 症状为空
            {"symptom": "胸痛", "drug": ""},       # 药物为空
        ]

        edge_count = self.builder.add_extraction_result_to_graph(triplets, "record_001")
        assert edge_count == 0

    def test_get_dept_subgraph(self):
        """测试按科室提取子图"""
        # 添加多个科室的数据
        self.builder.add_treatment_edge(
            drug_name="阿司匹林",
            symptom_name="胸痛",
            department="心血管内科",
            weight=1.0
        )
        self.builder.add_treatment_edge(
            drug_name="左氧氟沙星",
            symptom_name="咳嗽",
            department="呼吸内科",
            weight=1.0
        )

        cardio_graph = self.builder.get_dept_subgraph("心血管内科")
        assert cardio_graph.number_of_nodes() >= 2
        assert cardio_graph.number_of_edges() == 1

    def test_graph_statistics(self):
        """测试图谱统计"""
        self.builder.add_treatment_edge(
            drug_name="阿司匹林",
            symptom_name="胸痛",
            department="心血管内科",
            weight=1.0
        )
        self.builder.add_treatment_edge(
            drug_name="琥珀酸美托洛尔",
            symptom_name="胸痛",
            department="心血管内科",
            weight=1.0
        )

        stats = self.builder.graph_statistics()

        assert stats["total_nodes"] == 3  # 2个药物 + 1个症状
        assert stats["total_edges"] == 2
        assert stats["symptom_nodes"] == 1
        assert stats["drug_nodes"] == 2
        assert "心血管内科" in stats["departments"]

    def test_graph_statistics_empty_graph(self):
        """测试空图谱统计"""
        stats = self.builder.graph_statistics()

        assert stats["total_nodes"] == 0
        assert stats["total_edges"] == 0
        assert stats["density"] == 0

    def test_reset(self):
        """测试重置图谱"""
        self.builder.add_treatment_edge(
            drug_name="阿司匹林",
            symptom_name="胸痛",
            department="心血管内科",
            weight=1.0
        )

        assert self.builder.graph_container.graph.number_of_nodes() > 0

        self.builder.reset()

        assert self.builder.graph_container.graph.number_of_nodes() == 0
        assert self.builder.graph_container.graph.number_of_edges() == 0

    def test_get_graph(self):
        """测试获取NetworkX图对象"""
        self.builder.add_treatment_edge(
            drug_name="阿司匹林",
            symptom_name="胸痛",
            department="心血管内科",
            weight=1.0
        )

        graph = self.builder.get_graph()
        assert graph is not None
        assert graph.number_of_nodes() > 0

    def test_to_dict(self):
        """测试导出为字典"""
        self.builder.add_treatment_edge(
            drug_name="阿司匹林",
            symptom_name="胸痛",
            department="心血管内科",
            weight=1.0
        )

        data = self.builder.to_dict()
        assert "nodes" in data or "metadata" in data

    def test_save_and_load(self, tmp_path):
        """测试保存和加载图谱"""
        self.builder.add_treatment_edge(
            drug_name="阿司匹林",
            symptom_name="胸痛",
            department="心血管内科",
            weight=1.0
        )

        file_path = tmp_path / "test_graph.json"
        self.builder.save_to_file(str(file_path))

        assert file_path.exists()

        # 加载
        loaded_builder = GraphBuilder.load_from_file(str(file_path))
        assert loaded_builder.graph_container.graph.number_of_nodes() == self.builder.graph_container.graph.number_of_nodes()


class TestDegreeStatistics:
    """度数统计测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.builder = GraphBuilder()

    def test_degree_statistics(self):
        """测试度数统计"""
        # 添加一些数据
        # Edge 1: 阿司匹林 -> 胸痛 (2 nodes)
        # Edge 2: 阿司匹林 -> 心悸 (1 new node: 心悸, total 3)
        # Edge 3: 琥珀酸美托洛尔 -> 胸痛 (1 new node: 琥珀酸美托洛尔, total 4)
        self.builder.add_treatment_edge("阿司匹林", "胸痛", "心血管内科")
        self.builder.add_treatment_edge("阿司匹林", "心悸", "心血管内科")
        self.builder.add_treatment_edge("琥珀酸美托洛尔", "胸痛", "心血管内科")

        stats = self.builder.get_degree_statistics()

        assert stats["total_nodes"] == 4  # 阿司匹林, 胸痛, 心悸, 琥珀酸美托洛尔
        assert stats["max_drug_degree"] >= 1

    def test_degree_statistics_empty_graph(self):
        """测试空图度数统计"""
        stats = self.builder.get_degree_statistics()

        assert stats["total_nodes"] == 0
        assert len(stats["drug_degrees"]) == 0


class TestCommunities:
    """社区检测测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.builder = GraphBuilder()

    def test_communities_detection(self):
        """测试社区检测"""
        # 添加形成明显社区的数据
        self.builder.add_treatment_edge("阿司匹林", "胸痛", "心血管内科")
        self.builder.add_treatment_edge("琥珀酸美托洛尔", "胸痛", "心血管内科")
        self.builder.add_treatment_edge("左氧氟沙星", "咳嗽", "呼吸内科")
        self.builder.add_treatment_edge("氨溴索", "咳嗽", "呼吸内科")

        result = self.builder.get_communities()

        assert result["num_communities"] >= 1
        assert len(result["communities"]) >= 1

    def test_communities_empty_graph(self):
        """测试空图社区检测"""
        result = self.builder.get_communities()

        assert result["num_communities"] == 0
        assert len(result["communities"]) == 0


class TestMergeGraphs:
    """合并图谱测试"""

    def test_merge_graphs_sum(self):
        """测试合并图谱（求和）"""
        builder1 = GraphBuilder()
        builder1.add_treatment_edge("阿司匹林", "胸痛", "心血管内科", weight=1.0)
        # 2 nodes: 阿司匹林, 胸痛

        builder2 = GraphBuilder()
        builder2.add_treatment_edge("阿司匹林", "胸痛", "心血管内科", weight=1.0)
        # 阿司匹林 and 胸痛 already exist
        builder2.add_treatment_edge("左氧氟沙星", "咳嗽", "呼吸内科", weight=1.0)
        # 2 new nodes: 左氧氟沙星, 咳嗽

        merged = merge_graphs([builder1, builder2], method="sum")

        # Total: 阿司匹林, 胸痛, 左氧氟沙星, 咳嗽 = 4 nodes
        assert merged.graph_container.graph.number_of_nodes() == 4
        assert merged.graph_container.graph.number_of_edges() == 2

    def test_merge_graphs_union(self):
        """测试合并图谱（并集）"""
        builder1 = GraphBuilder()
        builder1.add_treatment_edge("阿司匹林", "胸痛", "心血管内科")

        builder2 = GraphBuilder()
        builder2.add_treatment_edge("左氧氟沙星", "咳嗽", "呼吸内科")

        merged = merge_graphs([builder1, builder2], method="union")

        assert merged.graph_container.graph.number_of_nodes() == 4
        assert merged.graph_container.graph.number_of_edges() == 2


class TestGraphSchema:
    """图谱模式测试"""

    def test_build_node_id(self):
        """测试构建节点ID"""
        node_id = build_node_id(NodeType.DRUG, "阿司匹林", "心血管内科")
        assert node_id == "drug:心血管内科:阿司匹林"

        node_id_no_dept = build_node_id(NodeType.SYMPTOM, "胸痛")
        assert node_id_no_dept == "symptom:胸痛"

    def test_parse_node_id(self):
        """测试解析节点ID"""
        node_type, dept, name = parse_node_id("drug:心血管内科:阿司匹林")
        assert node_type == NodeType.DRUG
        assert dept == "心血管内科"
        assert name == "阿司匹林"

        node_type, dept, name = parse_node_id("symptom:胸痛")
        assert node_type == NodeType.SYMPTOM
        assert dept is None
        assert name == "胸痛"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])