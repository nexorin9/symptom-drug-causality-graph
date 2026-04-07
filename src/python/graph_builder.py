"""
症状-药物因果图谱构建器
使用NetworkX构建科室级有向加权图
"""
import networkx as nx
from typing import Dict, List, Optional, Any, Tuple
from collections import defaultdict

from graph_schema import (
    CausalityGraph, GraphNode, GraphEdge,
    NodeType, EdgeType, build_node_id, parse_node_id
)


class GraphBuilder:
    """图谱构建器"""

    def __init__(self):
        self.graph_container = CausalityGraph(graph=nx.DiGraph())
        self._edge_weights: Dict[Tuple[str, str], float] = defaultdict(float)
        self._edge_evidence: Dict[Tuple[str, str], List[str]] = defaultdict(list)

    def reset(self):
        """重置图谱"""
        self.graph_container = CausalityGraph(graph=nx.DiGraph())
        self._edge_weights.clear()
        self._edge_evidence.clear()

    def add_symptom_node(
        self,
        symptom_name: str,
        department: str,
        attributes: Dict[str, Any] = None
    ) -> str:
        """
        添加症状节点

        Returns:
            节点ID
        """
        node_id = build_node_id(NodeType.SYMPTOM, symptom_name, department)
        if node_id in self.graph_container.graph:
            return node_id

        node = GraphNode(
            node_id=node_id,
            node_type=NodeType.SYMPTOM,
            name=symptom_name,
            department=department,
            attributes=attributes or {}
        )
        self.graph_container.add_node(node)
        return node_id

    def add_drug_node(
        self,
        drug_name: str,
        department: str = None,
        attributes: Dict[str, Any] = None
    ) -> str:
        """
        添加药物节点

        Returns:
            节点ID
        """
        node_id = build_node_id(NodeType.DRUG, drug_name, department)
        if node_id in self.graph_container.graph:
            return node_id

        node = GraphNode(
            node_id=node_id,
            node_type=NodeType.DRUG,
            name=drug_name,
            department=department,
            attributes=attributes or {}
        )
        self.graph_container.add_node(node)
        return node_id

    def add_treatment_edge(
        self,
        drug_name: str,
        symptom_name: str,
        department: str,
        weight: float = 1.0,
        evidence: str = None,
        edge_type: EdgeType = EdgeType.ASSOCIATED,
        drug_attributes: Dict[str, Any] = None,
        symptom_attributes: Dict[str, Any] = None
    ) -> None:
        """
        添加治疗边（药物 -> 症状，表示药物治疗症状）

        Args:
            drug_name: 药物名称
            symptom_name: 症状名称
            department: 科室
            weight: 权重
            evidence: 证据（如病历ID）
            edge_type: 边类型
        """
        # 添加节点（如果不存在）
        drug_id = self.add_drug_node(drug_name, department, drug_attributes)
        symptom_id = self.add_symptom_node(symptom_name, department, symptom_attributes)

        edge_key = (drug_id, symptom_id)
        self._edge_weights[edge_key] += weight
        if evidence:
            self._edge_evidence[edge_key].append(evidence)

        # 构建边属性
        edge_attrs = {
            "edge_type": edge_type.value,
            "weight": self._edge_weights[edge_key],
            "evidence": self._edge_evidence[edge_key],
            "department": department
        }

        self.graph_container.graph.add_edge(drug_id, symptom_id, **edge_attrs)

    def add_extraction_result_to_graph(
        self,
        triplets: List[Dict[str, Any]],
        record_id: str = None
    ) -> int:
        """
        将SVO三元组抽取结果添加到图谱

        Args:
            triplets: 三元组列表，每项包含 symptom, drug, relation_type, department, confidence
            record_id: 病历ID（作为证据）

        Returns:
            添加的边数
        """
        edge_count = 0

        for triplet in triplets:
            symptom = triplet.get("symptom", "")
            drug = triplet.get("drug", "")
            relation_type = triplet.get("relation_type", "associated")
            department = triplet.get("department", "unknown")
            confidence = triplet.get("confidence", 0.5)

            if not symptom or not drug:
                continue

            # 映射关系类型到EdgeType
            edge_type = EdgeType.ASSOCIATED
            if "treats" in relation_type.lower() or "适应" in relation_type:
                edge_type = EdgeType.TREATS
            elif "off" in relation_type.lower() or "超适应" in relation_type:
                edge_type = EdgeType.OFF_LABEL

            # 权重使用置信度
            self.add_treatment_edge(
                drug_name=drug,
                symptom_name=symptom,
                department=department,
                weight=confidence,
                evidence=record_id,
                edge_type=edge_type,
                drug_attributes={"confidence": confidence},
                symptom_attributes={"confidence": confidence}
            )
            edge_count += 1

        return edge_count

    def get_dept_subgraph(self, department: str) -> nx.DiGraph:
        """
        按科室提取子图

        Args:
            department: 科室名称

        Returns:
            科室子图
        """
        subgraph = nx.DiGraph()

        # 筛选科室相关节点
        for node_id in self.graph_container.graph.nodes():
            node_data = self.graph_container.graph.nodes[node_id]
            node_dept = node_data.get("department")
            if node_dept == department or node_dept is None:
                subgraph.add_node(node_id, **node_data)

        # 筛选科室相关边
        for source, target, edge_data in self.graph_container.graph.edges(data=True):
            if source in subgraph and target in subgraph:
                subgraph.add_edge(source, target, **edge_data)

        return subgraph

    def graph_statistics(self) -> Dict[str, Any]:
        """
        输出图谱基本统计

        Returns:
            统计信息字典
        """
        G = self.graph_container.graph

        stats = {
            "total_nodes": G.number_of_nodes(),
            "total_edges": G.number_of_edges(),
            "symptom_nodes": 0,
            "drug_nodes": 0,
            "departments": set(),
            "density": nx.density(G) if G.number_of_nodes() > 0 else 0,
            "avg_degree": 0,
            "max_degree": 0,
            "most_connected_drugs": [],
            "most_connected_symptoms": []
        }

        # 统计各类节点
        for node_id in G.nodes():
            node_data = G.nodes[node_id]
            node_type = node_data.get("node_type")
            if node_type == NodeType.SYMPTOM.value:
                stats["symptom_nodes"] += 1
            elif node_type == NodeType.DRUG.value:
                stats["drug_nodes"] += 1

            dept = node_data.get("department")
            if dept:
                stats["departments"].add(dept)

        # 计算度数
        if G.number_of_nodes() > 0:
            degrees = dict(G.degree())
            stats["avg_degree"] = sum(degrees.values()) / len(degrees)
            stats["max_degree"] = max(degrees.values()) if degrees else 0

            # 找出连接最多的药物和症状
            drug_degrees = [(n, d) for n, d in degrees.items()
                          if G.nodes[n].get("node_type") == NodeType.DRUG.value]
            symptom_degrees = [(n, d) for n, d in degrees.items()
                             if G.nodes[n].get("node_type") == NodeType.SYMPTOM.value]

            drug_degrees.sort(key=lambda x: x[1], reverse=True)
            symptom_degrees.sort(key=lambda x: x[1], reverse=True)

            stats["most_connected_drugs"] = [
                {"node_id": n, "degree": d, "name": G.nodes[n].get("name", n)}
                for n, d in drug_degrees[:5]
            ]
            stats["most_connected_symptoms"] = [
                {"node_id": n, "degree": d, "name": G.nodes[n].get("name", n)}
                for n, d in symptom_degrees[:5]
            ]

        stats["departments"] = list(stats["departments"])
        return stats

    def get_graph(self) -> nx.DiGraph:
        """获取NetworkX图对象"""
        return self.graph_container.graph

    def get_graph_container(self) -> CausalityGraph:
        """获取图谱容器"""
        return self.graph_container

    def to_dict(self) -> Dict[str, Any]:
        """导出为字典"""
        return self.graph_container.to_dict()

    def save_to_file(self, file_path: str) -> None:
        """保存图谱到文件"""
        import json
        data = self.to_dict()
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    @classmethod
    def load_from_file(cls, file_path: str) -> "GraphBuilder":
        """从文件加载图谱"""
        import json
        builder = cls()
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        builder.graph_container = CausalityGraph.from_dict(data)

        # 重建边权重和证据索引
        for source, target, edge_data in builder.graph_container.graph.edges(data=True):
            edge_key = (source, target)
            builder._edge_weights[edge_key] = edge_data.get("weight", 1.0)
            builder._edge_evidence[edge_key] = edge_data.get("evidence", [])

        return builder

    def get_degree_statistics(self) -> Dict[str, Any]:
        """
        获取节点度数统计

        Returns:
            度数统计信息（哪些药物连接最多症状等）
        """
        G = self.graph_container.graph

        if G.number_of_nodes() == 0:
            return {
                "total_nodes": 0,
                "drug_degrees": [],
                "symptom_degrees": [],
                "avg_drug_degree": 0.0,
                "avg_symptom_degree": 0.0,
                "max_drug_degree": 0,
                "max_symptom_degree": 0
            }

        # 计算所有节点的度（入度+出度）
        all_degrees = dict(G.degree())
        in_degrees = dict(G.in_degree())
        out_degrees = dict(G.out_degree())

        drug_degrees = []
        symptom_degrees = []

        for node_id in G.nodes():
            node_data = G.nodes[node_id]
            node_type = node_data.get("node_type")
            degree = all_degrees.get(node_id, 0)
            in_d = in_degrees.get(node_id, 0)
            out_d = out_degrees.get(node_id, 0)

            node_info = {
                "node_id": node_id,
                "name": node_data.get("name", node_id),
                "department": node_data.get("department"),
                "degree": degree,
                "in_degree": in_d,
                "out_degree": out_d
            }

            if node_type == NodeType.DRUG.value:
                drug_degrees.append(node_info)
            elif node_type == NodeType.SYMPTOM.value:
                symptom_degrees.append(node_info)

        # 按度数降序排序
        drug_degrees.sort(key=lambda x: x["degree"], reverse=True)
        symptom_degrees.sort(key=lambda x: x["degree"], reverse=True)

        return {
            "total_nodes": G.number_of_nodes(),
            "drug_degrees": drug_degrees,
            "symptom_degrees": symptom_degrees,
            "avg_drug_degree": sum(d["degree"] for d in drug_degrees) / len(drug_degrees) if drug_degrees else 0.0,
            "avg_symptom_degree": sum(s["degree"] for s in symptom_degrees) / len(symptom_degrees) if symptom_degrees else 0.0,
            "max_drug_degree": drug_degrees[0]["degree"] if drug_degrees else 0,
            "max_symptom_degree": symptom_degrees[0]["degree"] if symptom_degrees else 0
        }

    def get_communities(self, resolution: float = 1.0) -> Dict[str, Any]:
        """
        使用Louvain算法检测社区（用药集群）

        Args:
            resolution: Louvain算法分辨率参数（越大社区越小越多）

        Returns:
            社区检测结果
        """
        G = self.graph_container.graph

        if G.number_of_nodes() == 0:
            return {
                "num_communities": 0,
                "communities": [],
                "node_to_community": {}
            }

        # Louvain需要无向图，转换为无向图
        undirected = G.to_undirected()

        # 使用NetworkX的Louvain社区检测
        try:
            from networkx.algorithms.community import louvain_communities
            communities = louvain_communities(undirected, resolution=resolution, seed=42)
            communities = list(communities)
        except Exception:
            # Fallback: 使用贪婪模块化算法
            from networkx.algorithms.community import greedy_modularity_communities
            communities = list(greedy_modularity_communities(undirected))

        # 构建节点到社区的映射
        node_to_community = {}
        community_list = []
        for idx, community in enumerate(communities):
            community_nodes = []
            for node_id in community:
                node_to_community[node_id] = idx
                node_data = undirected.nodes[node_id]
                community_nodes.append({
                    "node_id": node_id,
                    "name": node_data.get("name", node_id),
                    "node_type": node_data.get("node_type"),
                    "department": node_data.get("department")
                })
            community_list.append({
                "community_id": idx,
                "size": len(community),
                "nodes": community_nodes
            })

        # 按社区大小降序排序
        community_list.sort(key=lambda x: x["size"], reverse=True)

        return {
            "num_communities": len(communities),
            "communities": community_list,
            "node_to_community": node_to_community
        }


def merge_graphs(graphs: List[GraphBuilder], method: str = "sum") -> GraphBuilder:
    """
    合并多个图谱

    Args:
        graphs: 图谱构建器列表
        method: 合并方法，"sum"（权重求和）或 "union"（保留所有节点边）

    Returns:
        合并后的图谱构建器
    """
    merged = GraphBuilder()

    for g in graphs:
        # 复制节点
        for node_id in g.graph_container.graph.nodes():
            node_data = g.graph_container.graph.nodes[node_id]
            if node_id not in merged.graph_container.graph:
                merged.graph_container.graph.add_node(node_id, **node_data)

        # 复制边
        for source, target, edge_data in g.graph_container.graph.edges(data=True):
            edge_key = (source, target)
            if method == "sum" and edge_key in merged._edge_weights:
                merged._edge_weights[edge_key] += edge_data.get("weight", 1.0)
                merged._edge_evidence[edge_key].extend(edge_data.get("evidence", []))
                new_weight = merged._edge_weights[edge_key]
                new_evidence = merged._edge_evidence[edge_key]
                merged.graph_container.graph.add_edge(
                    source, target,
                    **{**edge_data, "weight": new_weight, "evidence": new_evidence}
                )
            else:
                merged._edge_weights[edge_key] = edge_data.get("weight", 1.0)
                merged._edge_evidence[edge_key] = edge_data.get("evidence", [])
                merged.graph_container.graph.add_edge(source, target, **edge_data)

    return merged
