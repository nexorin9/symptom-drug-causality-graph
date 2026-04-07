"""
SVO三元组抽取Prompt模板
用于从脱敏病历文本中抽取 症状-药物 关系
"""

# 系统提示词
SYSTEM_PROMPT = """你是一个医学知识抽取专家，专门从临床病历中识别症状-药物关系。

任务：从给定的脱敏病历文本中，抽取出所有 症状-药物 SVO三元组。

输出要求：
- 只输出JSON格式，不要包含任何解释性文字
- 严格遵循指定的JSON Schema
- 如果病历中没有明确的症状-药物关系，返回空数组
- 关系类型只允许：treats（治疗）、alleviates（缓解）、causes（引起）、associated（关联）
- 置信度范围：0.0-1.0，基于证据强度打分
"""

# 用户提示词模板
EXTRACTION_PROMPT_TEMPLATE = """## 待分析病历

科室：{department}
时间：{timestamp}

病历文本：
{text}

## 抽取要求

请从上述病历中抽取所有 症状-药物 SVO三元组。

### 三元组定义
- **subject（症状）**：患者表现出的症状或体征（如：胸痛、咳嗽、发热）
- **object（药物）**：病历中提到的药物名称
- **relation（关系类型）**：
  - `treats`：药物用于治疗该症状（主要适应症）
  - `alleviates`：药物用于缓解该症状（辅助作用）
  - `causes`：药物可能引起该症状（不良反应）
  - `associated`：药物与症状同时出现但关系不明确

### 输出格式（严格JSON）

```json
{{
  "extractions": [
    {{
      "symptom": "症状名称",
      "drug": "药物名称",
      "relation_type": "treats|alleviates|causes|associated",
      "department": "科室名称",
      "confidence": 0.0-1.0之间的分数,
      "evidence": "从病历中提取的原始证据语句"
    }}
  ]
}}
```

### 置信度打分标准
- 0.9-1.0：药物说明书明确记载治疗该症状，且病历中有明确对应
- 0.7-0.9：药物常用于该症状，病历中有明确用药记录
- 0.5-0.7：药物与症状同时出现，可能存在关联
- 0.3-0.5：弱关联，仅文本共现，无明确因果
- 0.0-0.3：几乎无关联或矛盾（如禁忌）

## 注意事项
1. 只抽取病历文本中明确提到的症状和药物
2. 不要推测或假设未在病历中出现的症状
3. 一条医嘱对应多个症状时，每个都要单独抽取
4. 同时出现在病历中的药物和症状（即使不是医嘱关系）也可以标记为associated
5. 输出必须是可以被JSON.parse()解析的纯JSON，不要加```json等标记
"""

# 结构化输出提示词（用于更严格的JSON输出）
STRUCTURED_PROMPT_TEMPLATE = """## 角色
你是一个严格遵循输出格式的医学信息抽取系统。

## 任务
分析以下病历，输出指定格式的JSON。

## 病历
{text}

科室：{department}

## 输出格式要求
必须输出且仅输出以下JSON结构，不要输出任何其他内容：

{{
  "extractions": [
    {{
      "symptom": "症状名",
      "drug": "药物名",
      "relation_type": "treats|alleviates|causes|associated",
      "department": "{department}",
      "confidence": 0.0到1.0的数字,
      "evidence": "病历原文"
    }}
  ]
}}

如果没有找到任何症状-药物关系：
{{"extractions": []}}
"""


def build_extraction_prompt(text: str, department: str, timestamp: str = None) -> tuple:
    """
    构建用于LLM抽取的完整prompt

    Returns:
        (system_prompt, user_prompt)
    """
    system_prompt = SYSTEM_PROMPT

    time_info = f"时间：{timestamp}" if timestamp else "时间：未知"

    user_prompt = EXTRACTION_PROMPT_TEMPLATE.format(
        department=department,
        timestamp=time_info,
        text=text
    )

    return system_prompt, user_prompt


def build_structured_prompt(text: str, department: str) -> tuple:
    """
    构建结构化（更严格）的抽取prompt

    Returns:
        (system_prompt, user_prompt)
    """
    system_prompt = "你是一个严格输出JSON的医学信息抽取系统。"

    user_prompt = STRUCTURED_PROMPT_TEMPLATE.format(
        text=text,
        department=department
    )

    return system_prompt, user_prompt
