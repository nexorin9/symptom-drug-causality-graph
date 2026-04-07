"""
LLM输出的JSON解析器
将LLM返回的文本解析为结构化的抽取结果
"""
import json
import re
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, asdict


@dataclass
class SVOTriplet:
    """症状-药物-关系三元组"""
    symptom: str
    drug: str
    relation_type: str
    department: str
    confidence: float
    evidence: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SVOTriplet":
        return cls(
            symptom=str(data.get("symptom", "")),
            drug=str(data.get("drug", "")),
            relation_type=str(data.get("relation_type", "associated")),
            department=str(data.get("department", "")),
            confidence=float(data.get("confidence", 0.5)),
            evidence=str(data.get("evidence", ""))
        )


class ExtractionParseError(Exception):
    """解析错误异常"""
    pass


class LLMOutputParser:
    """LLM输出JSON解析器"""

    VALID_RELATION_TYPES = {"treats", "alleviates", "causes", "associated"}

    def __init__(self, min_confidence: float = 0.0):
        self.min_confidence = min_confidence

    def parse(self, raw_output: str) -> List[SVOTriplet]:
        """
        解析LLM原始输出，返回SVOTriplet列表

        Args:
            raw_output: LLM返回的原始文本

        Returns:
            解析后的三元组列表

        Raises:
            ExtractionParseError: 解析失败时抛出
        """
        if not raw_output or not raw_output.strip():
            raise ExtractionParseError("LLM输出为空")

        # 尝试提取JSON
        triplets = self._extract_json(raw_output)

        # 验证和过滤
        valid_triplets = []
        for t in triplets:
            # 过滤低置信度
            if t.confidence < self.min_confidence:
                continue
            # 验证关系类型
            if t.relation_type not in self.VALID_RELATION_TYPES:
                t.relation_type = "associated"
            valid_triplets.append(t)

        return valid_triplets

    def _extract_json(self, raw_output: str) -> List[SVOTriplet]:
        """
        从LLM输出中提取JSON内容

        尝试多种策略：
        1. 直接解析整个字符串为JSON
        2. 提取 ```json ... ``` 块
        3. 提取 { ... } JSON对象
        4. 提取 [ ... ] JSON数组
        """
        text = raw_output.strip()

        # 策略1：直接解析
        try:
            data = json.loads(text)
            return self._parse_json_data(data)
        except json.JSONDecodeError:
            pass

        # 策略2：提取json代码块
        json_block_pattern = r'```(?:json)?\s*([\s\S]*?)```'
        matches = re.findall(json_block_pattern, text)
        for match in matches:
            try:
                data = json.loads(match.strip())
                return self._parse_json_data(data)
            except json.JSONDecodeError:
                continue

        # 策略3：提取JSON对象 { ... }
        obj_pattern = r'\{[\s\S]*\}'
        obj_matches = re.findall(obj_pattern, text)
        for match in obj_matches:
            try:
                data = json.loads(match)
                return self._parse_json_data(data)
            except json.JSONDecodeError:
                continue

        # 策略4：提取JSON数组 [ ... ]
        arr_pattern = r'\[[\s\S]*\]'
        arr_matches = re.findall(arr_pattern, text)
        for match in arr_matches:
            try:
                data = json.loads(match)
                if isinstance(data, list):
                    return self._parse_json_data(data)
            except json.JSONDecodeError:
                continue

        raise ExtractionParseError(f"无法从LLM输出中解析出有效JSON: {text[:200]}")

    def _parse_json_data(self, data: Any) -> List[SVOTriplet]:
        """解析JSON数据为SVOTriplet列表"""
        triplets = []

        # 处理多种可能的JSON结构
        if isinstance(data, dict):
            if "extractions" in data:
                items = data["extractions"]
            elif "triplets" in data:
                items = data["triplets"]
            elif "results" in data:
                items = data["results"]
            else:
                # 单个抽取结果
                items = [data]
        elif isinstance(data, list):
            items = data
        else:
            raise ExtractionParseError(f"JSON数据结构不支持: {type(data)}")

        for item in items:
            if not isinstance(item, dict):
                continue
            try:
                triplet = SVOTriplet.from_dict(item)
                triplets.append(triplet)
            except Exception:
                continue

        return triplets


def parse_llm_output(raw_output: str, min_confidence: float = 0.0) -> List[Dict[str, Any]]:
    """
    便捷函数：解析LLM输出为字典列表

    Args:
        raw_output: LLM原始输出
        min_confidence: 最低置信度阈值

    Returns:
        字典列表，每个字典代表一个三元组
    """
    parser = LLMOutputParser(min_confidence=min_confidence)
    try:
        triplets = parser.parse(raw_output)
        return [t.to_dict() for t in triplets]
    except ExtractionParseError as e:
        print(f"解析警告: {e}")
        return []
