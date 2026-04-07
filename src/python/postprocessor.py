"""
后处理规则层
对抽取后的三元组进行过滤、去重、标准化等处理
"""
import re
from typing import List, Dict, Any, Set, Tuple
from collections import defaultdict
from dataclasses import dataclass

from parser import SVOTriplet


# 药物名称标准化映射
DRUG_NAME_NORMALIZATION = {
    "阿司匹林": "阿司匹林",
    "乙酰水杨酸": "阿司匹林",
    "ASA": "阿司匹林",
    "美托洛尔": "美托洛尔",
    "倍他乐克": "美托洛尔",
    "琥珀酸美托洛尔": "琥珀酸美托洛尔",
    "酒石酸美托洛尔": "酒石酸美托洛尔",
    "左氧氟": "左氧氟沙星",
    "左氧氟沙星": "左氧氟沙星",
    "可乐必妥": "左氧氟沙星",
    "莫西沙星": "莫西沙星",
    "拜复乐": "莫西沙星",
    "头孢呋辛": "头孢呋辛",
    "头孢呋辛酯": "头孢呋辛",
    "奥美": "奥美拉唑",
    "奥美拉唑": "奥美拉唑",
    "洛赛克": "奥美拉唑",
    "二甲双胍": "二甲双胍",
    "格华止": "二甲双胍",
    "甲钴胺": "甲钴胺",
    "弥可保": "甲钴胺",
    "劳拉西泮": "劳拉西泮",
    "安定": "地西泮",
    "喹硫平": "喹硫平",
    "思瑞康": "喹硫平",
    "单硝酸异山梨酯": "单硝酸异山梨酯",
    "欣康": "单硝酸异山梨酯",
    "沙美特罗替卡松": "沙美特罗替卡松粉吸入剂",
    "沙美特罗替卡松粉吸入剂": "沙美特罗替卡松粉吸入剂",
    "信必可": "沙美特罗替卡松粉吸入剂",
    "噻托溴铵": "噻托溴铵粉吸入剂",
    "思力华": "噻托溴铵粉吸入剂",
    "阿托伐他汀": "阿托伐他汀钙",
    "立普妥": "阿托伐他汀钙",
}


# 症状名称标准化映射
SYMPTOM_NORMALIZATION = {
    "胸闷": "胸闷",
    "胸痛": "胸痛",
    "心绞痛": "心绞痛",
    "心悸": "心悸",
    "气短": "气短",
    "气促": "气促",
    "呼吸困难": "呼吸困难",
    "咳嗽": "咳嗽",
    "咳痰": "咳痰",
    "发热": "发热",
    "咽痛": "咽痛",
    "咽干": "咽干",
    "头痛": "头痛",
    "头晕": "头晕",
    "乏力": "乏力",
    "失眠": "失眠",
    "多梦": "多梦",
    "焦虑": "焦虑",
    "水肿": "水肿",
    "腹胀": "腹胀",
    "四肢麻木": "四肢麻木",
    "四肢疼痛": "四肢疼痛",
    "肢体麻木": "肢体麻木",
    "肢体无力": "肢体无力",
    "面肌抽搐": "面肌抽搐",
    "面部麻木": "面部麻木",
    "记忆力下降": "记忆力下降",
    "言语不清": "言语不清",
    "行走不稳": "行走不稳",
    "喘息": "喘息",
    "胃溃疡": "胃溃疡",
    "烧心": "烧心",
    "腹痛": "腹痛",
    "血糖升高": "血糖升高",
    "血脂异常": "血脂异常",
}


@dataclass
class ProcessingStats:
    """处理统计信息"""
    total_input: int = 0
    low_confidence_filtered: int = 0
    duplicate_merged: int = 0
    normalized: int = 0


class PostProcessor:
    """后处理器：对抽取结果进行处理"""

    def __init__(
        self,
        min_confidence: float = 0.3,
        enable_normalization: bool = True,
        enable_deduplication: bool = True
    ):
        self.min_confidence = min_confidence
        self.enable_normalization = enable_normalization
        self.enable_deduplication = enable_deduplication
        self.stats = ProcessingStats()

    def process(self, triplets: List[SVOTriplet]) -> List[SVOTriplet]:
        """
        处理三元组列表

        处理流程：
        1. 过滤低置信度
        2. 标准化药物名和症状名
        3. 去重合并
        4. 过滤无效记录
        """
        self.stats = ProcessingStats()
        self.stats.total_input = len(triplets)

        # 步骤1：过滤低置信度
        filtered = [t for t in triplets if t.confidence >= self.min_confidence]
        self.stats.low_confidence_filtered = len(triplets) - len(filtered)

        # 步骤2：标准化
        if self.enable_normalization:
            for t in filtered:
                t.drug = self._normalize_drug_name(t.drug)
                t.symptom = self._normalize_symptom_name(t.symptom)
            self.stats.normalized = len(filtered)

        # 步骤3：去重合并
        if self.enable_deduplication:
            filtered = self._merge_duplicates(filtered)
            self.stats.duplicate_merged = self.stats.total_input - self.stats.low_confidence_filtered - len(filtered)

        # 步骤4：过滤无效记录
        result = [t for t in filtered if self._is_valid(t)]

        return result

    def _normalize_drug_name(self, name: str) -> str:
        """标准化药物名称"""
        name = name.strip()
        # 先精确匹配
        if name in DRUG_NAME_NORMALIZATION:
            return DRUG_NAME_NORMALIZATION[name]
        # 模糊匹配
        for alias, standard in DRUG_NAME_NORMALIZATION.items():
            if alias in name or name in alias:
                return standard
        return name

    def _normalize_symptom_name(self, name: str) -> str:
        """标准化症状名称"""
        name = name.strip()
        if name in SYMPTOM_NORMALIZATION:
            return SYMPTOM_NORMALIZATION[name]
        return name

    def _merge_duplicates(self, triplets: List[SVOTriplet]) -> List[SVOTriplet]:
        """
        合并重复的三元组

        对于相同的 (symptom, drug, department) 组合：
        - 保留置信度最高的
        - 合并证据列表
        """
        # 按 (symptom, drug, department) 分组
        groups: Dict[Tuple[str, str, str], List[SVOTriplet]] = defaultdict(list)
        for t in triplets:
            key = (t.symptom, t.drug, t.department)
            groups[key].append(t)

        result = []
        for key, items in groups.items():
            # 找置信度最高的作为主体
            best = max(items, key=lambda x: x.confidence)
            # 合并所有证据
            evidences = list(set([t.evidence for t in items if t.evidence]))
            best.evidence = " | ".join(evidences) if evidences else best.evidence
            result.append(best)

        return result

    def _is_valid(self, triplet: SVOTriplet) -> bool:
        """判断三元组是否有效"""
        # 必须有症状名
        if not triplet.symptom or len(triplet.symptom.strip()) < 2:
            return False
        # 必须有药物名
        if not triplet.drug or len(triplet.drug.strip()) < 2:
            return False
        # 置信度必须在有效范围
        if triplet.confidence < 0 or triplet.confidence > 1:
            return False
        return True

    def get_stats(self) -> Dict[str, int]:
        """获取处理统计"""
        return {
            "total_input": self.stats.total_input,
            "low_confidence_filtered": self.stats.low_confidence_filtered,
            "duplicate_merged": self.stats.duplicate_merged,
            "normalized": self.stats.normalized,
            "final_output": self.stats.total_input
                - self.stats.low_confidence_filtered
                - self.stats.duplicate_merged
        }


def process_extractions(
    triplets: List[Dict[str, Any]],
    min_confidence: float = 0.3
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    便捷函数：对抽取结果进行后处理

    Args:
        triplets: 原始抽取结果列表
        min_confidence: 最低置信度

    Returns:
        (处理后的结果, 统计信息)
    """
    # 转换为SVOTriplet
    svo_triplets = [SVOTriplet.from_dict(t) for t in triplets]

    # 处理
    processor = PostProcessor(min_confidence=min_confidence)
    processed = processor.process(svo_triplets)

    # 转换回字典
    result = [t.to_dict() for t in processed]

    return result, processor.get_stats()
