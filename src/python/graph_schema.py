"""
症状-药物因果图谱数据模型
定义节点、边、图谱的数据结构
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Any
from enum import Enum
import networkx as nx


class NodeType(Enum):
    """节点类型"""
    SYMPTOM = "symptom"
    DRUG = "drug"
    DEPARTMENT = "department"


class EdgeType(Enum):
    """边类型（关系类型）"""
    TREATS = "treats"           # 药物治疗症状（说明书记载的适应症）
    ASSOCIATED = "associated"   # 关联（病历中观察到的）
    OFF_LABEL = "off_label"     # 超适应症（疑似）


@dataclass
class GraphNode:
    """图谱节点"""
    node_id: str
    node_type: NodeType
    name: str
    department: Optional[str] = None
    attributes: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "node_id": self.node_id,
            "node_type": self.node_type.value,
            "name": self.name,
            "department": self.department,
            "attributes": self.attributes
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GraphNode":
        return cls(
            node_id=data["node_id"],
            node_type=NodeType(data["node_type"]),
            name=data["name"],
            department=data.get("department"),
            attributes=data.get("attributes", {})
        )


@dataclass
class GraphEdge:
    """图谱边（关系）"""
    source: str  # 源节点ID
    target: str  # 目标节点ID
    edge_type: EdgeType
    weight: float = 1.0  # 权重（关联频次）
    evidence: List[str] = field(default_factory=list)  # 证据列表（病历ID）
    attributes: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "target": self.target,
            "edge_type": self.edge_type.value,
            "weight": self.weight,
            "evidence": self.evidence,
            "attributes": self.attributes
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GraphEdge":
        return cls(
            source=data["source"],
            target=data["target"],
            edge_type=EdgeType(data["edge_type"]),
            weight=data.get("weight", 1.0),
            evidence=data.get("evidence", []),
            attributes=data.get("attributes", {})
        )


@dataclass
class CausalityGraph:
    """因果图谱容器"""
    graph: nx.DiGraph
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_node(self, node: GraphNode) -> None:
        """添加节点"""
        self.graph.add_node(
            node.node_id,
            **node.to_dict()
        )

    def add_edge(self, edge: GraphEdge) -> None:
        """添加边"""
        self.graph.add_edge(
            edge.source,
            edge.target,
            **edge.to_dict()
        )

    def get_node(self, node_id: str) -> Optional[GraphNode]:
        """获取节点"""
        if node_id not in self.graph:
            return None
        data = self.graph.nodes[node_id]
        return GraphNode.from_dict(data)

    def get_edges_between(self, source: str, target: str) -> List[GraphEdge]:
        """获取两节点之间的所有边"""
        edges = []
        edge_data = self.graph.get_edge_data(source, target, default={})
        if not edge_data:
            return edges

        # 可能有多条边
        if isinstance(edge_data, dict) and 'edge_type' in edge_data:
            edges.append(GraphEdge.from_dict(edge_data))
        else:
            for key, value in edge_data.items():
                if isinstance(value, dict):
                    edges.append(GraphEdge.from_dict(value))
        return edges

    def to_dict(self) -> Dict[str, Any]:
        """导出为字典"""
        # 使用字典格式保存，确保JSON序列化后能正确反序列化
        nodes = []
        for node_id in self.graph.nodes():
            node_data = dict(self.graph.nodes[node_id])
            nodes.append(node_data)

        edges = []
        for source, target in self.graph.edges():
            edge_data = self.graph.get_edge_data(source, target)
            if isinstance(edge_data, dict) and 'edge_type' not in edge_data:
                # 多条边的情况
                for key, value in edge_data.items():
                    if isinstance(value, dict):
                        edges.append(value)
            else:
                edges.append(edge_data if isinstance(edge_data, dict) else {})

        return {
            "metadata": self.metadata,
            "nodes": nodes,
            "edges": edges
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CausalityGraph":
        """从字典构建"""
        g = nx.DiGraph()
        graph_data = data if isinstance(data, dict) else {}

        metadata = graph_data.get("metadata", {})

        # 重建图
        nodes = graph_data.get("nodes", [])
        for node_data in nodes:
            if isinstance(node_data, tuple):
                node_id, attrs = node_data
                g.add_node(node_id, **attrs)
            elif isinstance(node_data, dict):
                g.add_node(node_data["node_id"], **node_data)

        edges = graph_data.get("edges", [])
        for edge_data in edges:
            if isinstance(edge_data, tuple):
                source, target, attrs = edge_data
                g.add_edge(source, target, **attrs)
            elif isinstance(edge_data, dict):
                source = edge_data.get("source")
                target = edge_data.get("target")
                if source and target:
                    g.add_edge(source, target, **edge_data)

        return cls(graph=g, metadata=metadata)


def build_node_id(node_type: NodeType, name: str, department: str = None) -> str:
    """构建节点ID"""
    if department:
        return f"{node_type.value}:{department}:{name}"
    return f"{node_type.value}:{name}"


def parse_node_id(node_id: str) -> tuple:
    """解析节点ID"""
    parts = node_id.split(":", 2)
    if len(parts) == 3:
        return NodeType(parts[0]), parts[1], parts[2]
    elif len(parts) == 2:
        return NodeType(parts[0]), None, parts[1]
    return None, None, node_id
