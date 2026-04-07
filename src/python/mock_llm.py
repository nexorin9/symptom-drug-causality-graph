"""
Mock LLM响应模块 - 用于无API Key时本地验证
"""
import json
import re
from typing import Dict, Any, List, Optional


class MockLLMResponse:
    """模拟LLM响应生成器"""

    def __init__(self):
        # 药物-症状映射（从已知数据中归纳，用于生成合理的模拟响应）
        self.drug_symptom_pairs = {
            "阿司匹林": ["胸痛", "心绞痛", "心肌梗死", "脑卒中", "肢体麻木", "肢体无力"],
            "琥珀酸美托洛尔": ["胸痛", "心绞痛", "心悸", "心肌梗死", "血压升高", "心律失常"],
            "酒石酸美托洛尔": ["胸痛", "心绞痛", "心悸", "心肌梗死", "心律失常", "血压升高"],
            "左氧氟沙星": ["咳嗽", "咳痰", "发热", "咽痛", "呼吸困难", "肺部感染"],
            "莫西沙星": ["咳嗽", "咳痰", "发热", "咽痛", "社区获得性肺炎", "呼吸困难"],
            "头孢呋辛": ["咽痛", "咽干", "咳嗽", "上呼吸道感染", "发热", "咳痰"],
            "奥美拉唑": ["胸痛", "胃溃疡", "胃食管反流", "腹痛", "烧心"],
            "二甲双胍": ["血糖升高", "多饮", "多尿", "多食", "体重下降", "糖尿病"],
            "甲钴胺": ["四肢麻木", "四肢疼痛", "面肌抽搐", "面部麻木", "周围神经病变", "记忆力下降"],
            "劳拉西泮": ["失眠", "焦虑", "多梦", "惊恐发作", "癫痫发作", "焦虑引起的呼吸困难"],
            "喹硫平": ["失眠", "精神分裂症", "双相障碍", "妄想", "幻觉"],
            "单硝酸异山梨酯": ["胸闷", "胸痛", "心绞痛", "气短"],
            "沙美特罗替卡松粉吸入剂": ["喘息", "气促", "咳嗽", "呼吸困难", "支气管哮喘", "COPD"],
            "噻托溴铵粉吸入剂": ["喘息", "气促", "呼吸困难", "COPD", "咳嗽"],
            "阿托伐他汀钙": ["血脂异常", "冠心病", "脑卒中", "肢体麻木", "胸痛"],
            "稳心颗粒": ["心悸", "胸闷", "心律失常"],
            "苯磺酸氨氯地平": ["血压升高", "头晕", "头痛", "胸痛"],
            "呋塞米": ["水肿", "气短", "腹胀", "尿少"],
            "螺内酯": ["水肿", "腹胀", "心律失常"],
            "地高辛": ["心悸", "气短", "心律失常", "恶心"],
            "氨溴索": ["咳嗽", "咳痰"],
            "对乙酰氨基酚": ["发热", "头痛", "咽痛"],
            "硫酸氢氯吡格雷": ["胸痛", "心绞痛", "脑卒中", "肢体无力"],
            "盐酸多奈哌齐": ["记忆力下降", "认知障碍", "头晕"],
            "银杏叶片": ["记忆力下降", "头晕", "肢体麻木"],
            "卡马西平": ["面肌抽搐", "肢体抽搐", "癫痫发作"],
            "维生素B1": ["四肢麻木", "肢体无力", "感觉异常"],
            "硫辛酸": ["四肢麻木", "四肢疼痛", "感觉异常"],
            "盐酸氟桂利嗪": ["头痛", "头晕", "失眠"],
            "蓝芩口服液": ["咽痛", "咽干", "咳嗽"],
            "羧甲司坦": ["咳嗽", "咳痰"],
        }

        # 科室-症状映射
        self.dept_symptoms = {
            "心血管内科": ["胸闷", "胸痛", "气短", "心悸", "头晕", "乏力", "水肿", "腹胀", "焦虑", "失眠", "多梦", "血压升高", "头痛", "肢体麻木"],
            "呼吸内科": ["咳嗽", "咳痰", "发热", "咽痛", "喘息", "气促", "呼吸困难", "胸痛", "乏力"],
            "神经内科": ["肢体麻木", "肢体无力", "言语不清", "记忆力下降", "头晕", "失眠", "面肌抽搐", "面部麻木", "四肢疼痛", "行走不稳", "头痛", "焦虑"],
        }

    def extract_symptom_drug_relations(self, text: str, department: str = None) -> str:
        """
        模拟从病历文本中抽取症状-药物SVO三元组
        返回JSON格式的字符串
        """
        records = []

        # 从文本中识别药物
        drug_names = []
        for drug in self.drug_symptom_pairs.keys():
            if drug in text:
                drug_names.append(drug)

        # 从文本中识别症状
        symptoms = []
        if department and department in self.dept_symptoms:
            dept_symptom_list = self.dept_symptoms[department]
        else:
            all_symptoms = set()
            for s_list in self.dept_symptoms.values():
                all_symptoms.update(s_list)
            dept_symptom_list = list(all_symptoms)

        for symptom in dept_symptom_list:
            if symptom in text:
                symptoms.append(symptom)

        # 生成三元组
        triplets = []
        for drug in drug_names:
            for symptom in symptoms:
                # 计算一个模拟的置信度
                base_prob = 0.7
                if symptom in self.drug_symptom_pairs.get(drug, []):
                    confidence = base_prob + 0.2
                    relation_type = "treats"
                else:
                    # 随机分配一个关系类型
                    confidence = base_prob - 0.1
                    relation_type = "associated"

                triplet = {
                    "symptom": symptom,
                    "drug": drug,
                    "relation_type": relation_type,
                    "department": department or "未知科室",
                    "confidence": round(confidence, 2),
                    "evidence": f"病历文本中同时出现\"{symptom}\"和\"{drug}\""
                }
                triplets.append(triplet)

        # 去重：如果同一症状-药物对出现多次，只保留置信度最高的
        seen = {}
        for t in triplets:
            key = (t["symptom"], t["drug"])
            if key not in seen or t["confidence"] > seen[key]["confidence"]:
                seen[key] = t

        result = {"extractions": list(seen.values())}
        return json.dumps(result, ensure_ascii=False, indent=2)


class MockLLMClient:
    """Mock LLM客户端，用于无API Key时本地验证"""

    def __init__(self, model: str = "mock"):
        self.model = model
        self.response_generator = MockLLMResponse()

    def extract(self, text: str, department: str = None) -> str:
        """执行抽取并返回JSON字符串"""
        return self.response_generator.extract_symptom_drug_relations(text, department)

    def chat(self, messages: List[Dict[str, str]], temperature: float = 0.0) -> str:
        """
        模拟chat接口
        messages: [{"role": "user", "content": "..."}]
        """
        if not messages:
            return '{"error": "No messages provided"}'

        last_message = messages[-1]["content"]
        # 提取科室信息（如果有）
        department = None
        if "心血管内科" in last_message:
            department = "心血管内科"
        elif "呼吸内科" in last_message:
            department = "呼吸内科"
        elif "神经内科" in last_message:
            department = "神经内科"

        return self.extract(last_message, department)
