#!/usr/bin/env python3
"""
生成演示用模拟病历数据
生成50条病历，包含明显超适应症用药信号
"""

import json
import random
from datetime import datetime, timedelta

# 科室配置
DEPARTMENTS = [
    {"name": "心血管内科", "code": "CV01"},
    {"name": "呼吸内科", "code": "RESP01"},
    {"name": "神经内科", "code": "NEURO01"},
    {"name": "消化内科", "code": "GI01"},
    {"name": "内分泌科", "code": "ENDO01"},
]

# 症状库
SYMPTOMS_BY_DEPT = {
    "心血管内科": ["胸闷", "胸痛", "气短", "心悸", "头晕", "乏力", "水肿", "血压升高", "意识丧失"],
    "呼吸内科": ["咳嗽", "咳痰", "发热", "喘息", "气促", "咽痛", "咽干", "胸痛", "呼吸困难"],
    "神经内科": ["头痛", "头晕", "肢体麻木", "肢体无力", "言语不清", "面肌抽搐", "记忆力下降", "失眠", "抽搐", "意识障碍"],
    "消化内科": ["腹痛", "腹胀", "恶心", "呕吐", "腹泻", "便秘", "消化不良", "食欲下降", "呕血", "黑便"],
    "内分泌科": ["多饮", "多尿", "多食", "体重下降", "口干", "乏力", "视力模糊", "四肢麻木", "水肿"],
}

# 诊断库
DIAGNOSIS_BY_DEPT = {
    "心血管内科": ["冠心病", "心绞痛", "心肌梗死", "心律失常", "房性早搏", "室性早搏", "心房颤动", "心力衰竭", "心功能II级", "高血压病2级", "高脂血症"],
    "呼吸内科": ["社区获得性肺炎", "支气管肺炎", "支气管哮喘", "急性发作", "COPD", "稳定期", "急性咽炎", "扁桃体炎", "支气管炎", "胸腔积液"],
    "神经内科": ["脑梗死", "急性期", "面肌痉挛", "面神经炎后遗症", "认知障碍", "阿尔茨海默病", "糖尿病周围神经病变", "紧张性头痛", "睡眠障碍", "焦虑状态", "抑郁症"],
    "消化内科": ["急性胃炎", "慢性胃炎", "消化性溃疡", "胃食管反流病", "急性肠炎", "功能性消化不良", "肠易激综合征", "胆囊炎", "肝炎", "肝硬化"],
    "内分泌科": ["2型糖尿病", "糖尿病周围神经病变", "甲状腺功能亢进", "甲状腺功能减退", "高脂血症", "骨质疏松", "痛风", "肥胖症"],
}

# 药物库（药品名称，剂量，单位，科室关联，适应症列表）
# 适应症列表用于判断是否超适应症
DRUGS = [
    # 心血管科常用药
    {"name": "阿司匹林", "dosage": "100mg", "indications": ["冠心病", "心绞痛", "心肌梗死", "脑梗死", "心房颤动"], "dept": "心血管内科"},
    {"name": "琥珀酸美托洛尔", "dosage": "47.5mg", "indications": ["冠心病", "心绞痛", "心律失常", "心力衰竭", "高血压病"], "dept": "心血管内科"},
    {"name": "苯磺酸氨氯地平", "dosage": "5mg", "indications": ["高血压病", "心绞痛"], "dept": "心血管内科"},
    {"name": "单硝酸异山梨酯", "dosage": "20mg", "indications": ["冠心病", "心绞痛"], "dept": "心血管内科"},
    {"name": "氯吡格雷", "dosage": "75mg", "indications": ["冠心病", "心绞痛", "心肌梗死", "脑梗死"], "dept": "心血管内科"},
    {"name": "阿托伐他汀钙", "dosage": "20mg", "indications": ["高脂血症", "冠心病", "脑梗死"], "dept": "心血管内科"},
    {"name": "呋塞米", "dosage": "20mg", "indications": ["心力衰竭", "水肿", "高血压病"], "dept": "心血管内科"},
    {"name": "螺内酯", "dosage": "20mg", "indications": ["心力衰竭", "水肿"], "dept": "心血管内科"},
    {"name": "地高辛", "dosage": "0.125mg", "indications": ["心力衰竭", "心房颤动"], "dept": "心血管内科"},

    # 呼吸科常用药
    {"name": "莫西沙星", "dosage": "400mg", "indications": ["社区获得性肺炎", "支气管肺炎", "支气管炎"], "dept": "呼吸内科"},
    {"name": "左氧氟沙星", "dosage": "500mg", "indications": ["社区获得性肺炎", "支气管肺炎", "支气管炎", "尿路感染"], "dept": "呼吸内科"},
    {"name": "头孢呋辛", "dosage": "750mg", "indications": ["社区获得性肺炎", "支气管肺炎", "支气管炎", "扁桃体炎"], "dept": "呼吸内科"},
    {"name": "氨溴索", "dosage": "30mg", "indications": ["支气管炎", "肺炎", "COPD", "咳嗽"], "dept": "呼吸内科"},
    {"name": "沙美特罗替卡松粉吸入剂", "dosage": "50/250μg", "indications": ["支气管哮喘", "COPD"], "dept": "呼吸内科"},
    {"name": "噻托溴铵粉吸入剂", "dosage": "18μg", "indications": ["COPD", "支气管哮喘"], "dept": "呼吸内科"},
    {"name": "对乙酰氨基酚", "dosage": "500mg", "indications": ["发热", "头痛", "疼痛"], "dept": "呼吸内科"},

    # 神经科常用药
    {"name": "硫酸氢氯吡格雷", "dosage": "75mg", "indications": ["脑梗死", "冠心病", "心绞痛"], "dept": "神经内科"},
    {"name": "盐酸多奈哌齐", "dosage": "5mg", "indications": ["阿尔茨海默病", "认知障碍"], "dept": "神经内科"},
    {"name": "盐酸氟桂利嗪", "dosage": "5mg", "indications": ["偏头痛", "紧张性头痛", "头晕"], "dept": "神经内科"},
    {"name": "卡马西平", "dosage": "100mg", "indications": ["癫痫", "面肌痉挛", "三叉神经痛"], "dept": "神经内科"},
    {"name": "甲钴胺", "dosage": "0.5mg", "indications": ["周围神经病变", "糖尿病神经病变", "面神经炎"], "dept": "神经内科"},
    {"name": "维生素B1", "dosage": "10mg", "indications": ["维生素B1缺乏", "周围神经炎"], "dept": "神经内科"},
    {"name": "硫辛酸", "dosage": "300mg", "indications": ["糖尿病周围神经病变", "抗氧化"], "dept": "神经内科"},

    # 精神科常用药（用于超适应症演示）
    {"name": "劳拉西泮", "dosage": "0.5mg", "indications": ["焦虑症", "失眠", "惊厥"], "dept": "神经内科"},
    {"name": "喹硫平", "dosage": "25mg", "indications": ["精神分裂症", "双相情感障碍", "抑郁症"], "dept": "神经内科"},
    {"name": "奥氮平", "dosage": "5mg", "indications": ["精神分裂症", "双相情感障碍"], "dept": "神经内科"},
    {"name": "舍曲林", "dosage": "50mg", "indications": ["抑郁症", "焦虑症", "强迫症"], "dept": "神经内科"},

    # 消化科常用药
    {"name": "奥美拉唑", "dosage": "20mg", "indications": ["胃食管反流病", "消化性溃疡", "胃炎"], "dept": "消化内科"},
    {"name": "兰索拉唑", "dosage": "30mg", "indications": ["胃食管反流病", "消化性溃疡", "幽门螺杆菌感染"], "dept": "消化内科"},
    {"name": "铝碳酸镁", "dosage": "1g", "indications": ["胃食管反流病", "胃炎", "消化不良"], "dept": "消化内科"},
    {"name": "多潘立酮", "dosage": "10mg", "indications": ["消化不良", "胃轻瘫", "恶心", "呕吐"], "dept": "消化内科"},
    {"name": "蒙脱石散", "dosage": "3g", "indications": ["腹泻", "急性肠炎"], "dept": "消化内科"},
    {"name": "聚乙二醇4000散", "dosage": "10g", "indications": ["便秘", "功能性消化不良"], "dept": "消化内科"},

    # 内分泌科常用药
    {"name": "二甲双胍", "dosage": "500mg", "indications": ["2型糖尿病", "肥胖"], "dept": "内分泌科"},
    {"name": "格列齐特", "dosage": "80mg", "indications": ["2型糖尿病"], "dept": "内分泌科"},
    {"name": "西格列汀", "dosage": "100mg", "indications": ["2型糖尿病"], "dept": "内分泌科"},
    {"name": "吡格列酮", "dosage": "15mg", "indications": ["2型糖尿病", "胰岛素抵抗"], "dept": "内分泌科"},
    {"name": "阿卡波糖", "dosage": "50mg", "indications": ["2型糖尿病"], "dept": "内分泌科"},
    {"name": "达格列净", "dosage": "10mg", "indications": ["2型糖尿病", "心力衰竭"], "dept": "内分泌科"},
    {"name": "左甲状腺素钠", "dosage": "50μg", "indications": ["甲状腺功能减退"], "dept": "内分泌科"},
    {"name": "甲巯咪唑", "dosage": "5mg", "indications": ["甲状腺功能亢进"], "dept": "内分泌科"},

    # 跨科常用药（容易超适应症使用）
    {"name": "甲钴胺", "dosage": "0.5mg", "indications": ["周围神经病变", "糖尿病神经病变"], "dept": None},  # 全科
    {"name": "银杏叶片", "dosage": "40mg", "indications": ["脑血管疾病", "记忆力下降"], "dept": None},  # 全科
    {"name": "血塞通", "dosage": "50mg", "indications": ["心脑血管疾病", "瘀血"], "dept": None},  # 全科
    {"name": "氨氯地平", "dosage": "5mg", "indications": ["高血压病", "心绞痛"], "dept": None},  # 全科
]

# 跨科室超适应症药物组合（用于生成明显的超适应症信号）
OFF_LABEL_COMBOS = [
    # 心血管药物用于精神科
    {"drug": "美托洛尔", "off_label_for": "焦虑症", "dept": "神经内科", "symptoms": ["心悸", "胸闷", "失眠", "焦虑"]},
    {"drug": "比索洛尔", "off_label_for": "焦虑症", "dept": "神经内科", "symptoms": ["心悸", "胸闷", "出汗", "焦虑"]},
    {"drug": "坎地沙坦", "off_label_for": "糖尿病肾病", "dept": "内分泌科", "symptoms": ["水肿", "泡沫尿", "血压升高"]},
    {"drug": "奥美拉唑", "off_label_for": "预防阿司匹林胃肠道出血", "dept": "心血管内科", "symptoms": ["胃部不适"]},
    {"drug": "左氧氟沙星", "off_label_for": "根除幽门螺杆菌", "dept": "消化内科", "symptoms": ["胃痛", "腹胀", "幽门螺杆菌阳性"]},
    {"drug": "喹硫平", "off_label_for": "失眠", "dept": "心血管内科", "symptoms": ["失眠", "睡眠障碍"]},
    {"drug": "喹硫平", "off_label_for": "焦虑症", "dept": "呼吸内科", "symptoms": ["焦虑", "失眠", "咳嗽"]},
    {"drug": "舍曲林", "off_label_for": "肠易激综合征", "dept": "消化内科", "symptoms": ["腹痛", "腹泻", "腹胀"]},
    {"drug": "度洛西汀", "off_label_for": "糖尿病神经痛", "dept": "内分泌科", "symptoms": ["四肢麻木", "四肢疼痛", "糖尿病"]},
    {"drug": "加巴喷丁", "off_label_for": "偏头痛预防", "dept": "神经内科", "symptoms": ["头痛", "头晕", "睡眠障碍"]},
    {"drug": "普瑞巴林", "off_label_for": "焦虑症", "dept": "神经内科", "symptoms": ["焦虑", "失眠", "心悸"]},
    {"drug": "二甲双胍", "off_label_for": "多囊卵巢综合征", "dept": "内分泌科", "symptoms": ["月经不调", "肥胖", "多毛"]},
    {"drug": "西地那非", "off_label_for": "肺动脉高压", "dept": "呼吸内科", "symptoms": ["气促", "胸闷", "肺动脉高压"]},
    {"drug": "阿立哌唑", "off_label_for": "抑郁症辅助", "dept": "神经内科", "symptoms": ["情绪低落", "失眠", "兴趣减退"]},
    {"drug": "氨磺必利", "off_label_for": "功能性消化不良", "dept": "消化内科", "symptoms": ["腹胀", "早饱", "消化不良"]},
]

def generate_record_id(dept_code: str, index: int) -> str:
    return f"MR-{dept_code}-{index:03d}"

def generate_patient_id(index: int) -> str:
    return f"P{index:03d}"

def random_timestamp(base_date: datetime, days_range: int = 30) -> str:
    delta = timedelta(days=random.randint(0, days_range), hours=random.randint(0, 23), minutes=random.randint(0, 59))
    return (base_date + delta).strftime("%Y-%m-%dT%H:%M:%S")

def get_drugs_for_dept(dept_name: str) -> list:
    """获取某科室常用的药物"""
    return [d for d in DRUGS if d["dept"] == dept_name or d["dept"] is None]

def generate_normal_record(dept: dict, record_index: int, base_date: datetime) -> dict:
    """生成正常适应症用药的病历"""
    symptoms = random.sample(SYMPTOMS_BY_DEPT[dept["name"]], min(random.randint(2, 4), len(SYMPTOMS_BY_DEPT[dept["name"]])))
    diagnoses = random.sample(DIAGNOSIS_BY_DEPT[dept["name"]], min(random.randint(1, 2), len(DIAGNOSIS_BY_DEPT[dept["name"]])))

    # 选择符合适应症的药物
    available_drugs = get_drugs_for_dept(dept["name"])
    # 筛选出适应症匹配的药物
    matched_drugs = []
    for drug in available_drugs:
        for diag in diagnoses:
            if any(ind in diag for ind in drug["indications"]) or any(ind in drug["indications"] for ind in diag.split()):
                matched_drugs.append(drug)
                break

    if len(matched_drugs) < 2:
        matched_drugs = available_drugs[:random.randint(2, 4)]

    selected_drugs = random.sample(matched_drugs, min(random.randint(2, 4), len(matched_drugs)))

    drug_orders = []
    for drug in selected_drugs:
        route = random.choice(["口服", "静脉", "吸入"])
        freq = random.choice(["每日一次", "每日两次", "每日三次", "睡前一次"])
        drug_orders.append({
            "drug_name": drug["name"],
            "dosage": drug["dosage"],
            "route": route,
            "frequency": freq
        })

    chief_complaint = symptoms[0] + random.choice(["持续", "反复"]) + str(random.randint(1, 7)) + random.choice(["天", "周"])

    return {
        "record_id": generate_record_id(dept["code"], record_index),
        "patient_id": generate_patient_id(record_index),
        "department": dept["name"],
        "department_code": dept["code"],
        "chief_complaint": chief_complaint,
        "symptoms": symptoms,
        "diagnosis": diagnoses,
        "drug_orders": drug_orders,
        "timestamp": random_timestamp(base_date)
    }

def generate_off_label_record(dept: dict, record_index: int, base_date: datetime) -> dict:
    """生成包含超适应症用药的病历"""
    combo = random.choice(OFF_LABEL_COMBOS)

    # 选择对应科室的症状
    symptoms = random.sample(SYMPTOMS_BY_DEPT[dept["name"]], min(random.randint(2, 3), len(SYMPTOMS_BY_DEPT[dept["name"]])))
    # 加入超适应症的症状
    if random.random() > 0.5:
        symptoms.append(random.choice(combo["symptoms"]))

    diagnoses = random.sample(DIAGNOSIS_BY_DEPT[dept["name"]], 1)

    # 添加超适应症药物
    off_label_drug = next((d for d in DRUGS if d["name"] == combo["drug"]), None)
    if off_label_drug:
        drug_orders = [{
            "drug_name": off_label_drug["name"],
            "dosage": off_label_drug["dosage"],
            "route": "口服",
            "frequency": random.choice(["每日一次", "每日两次", "睡前一次"])
        }]

        # 再添加一个该科室的正常药物
        normal_drugs = [d for d in get_drugs_for_dept(dept["name"]) if d["name"] != off_label_drug["name"]]
        if normal_drugs:
            normal_drug = random.choice(normal_drugs)
            drug_orders.append({
                "drug_name": normal_drug["name"],
                "dosage": normal_drug["dosage"],
                "route": random.choice(["口服", "静脉"]),
                "frequency": random.choice(["每日一次", "每日两次", "每日三次"])
            })
    else:
        drug_orders = []

    chief_complaint = symptoms[0] + random.choice(["持续", "反复", "加重"]) + str(random.randint(1, 7)) + random.choice(["天", "周"])

    return {
        "record_id": generate_record_id(dept["code"], record_index),
        "patient_id": generate_patient_id(record_index),
        "department": dept["name"],
        "department_code": dept["code"],
        "chief_complaint": chief_complaint,
        "symptoms": symptoms,
        "diagnosis": diagnoses,
        "drug_orders": drug_orders,
        "timestamp": random_timestamp(base_date),
        "note": f"疑似超适应症：{combo['drug']} 用于 {combo['off_label_for']}"
    }

def generate_demo_data(num_records: int = 50, off_label_ratio: float = 0.4, output_path: str = None):
    """
    生成演示数据

    Args:
        num_records: 生成病历数量
        off_label_ratio: 超适应症用药病历比例
        output_path: 输出文件路径
    """
    base_date = datetime(2024, 3, 15)

    records = []
    off_label_count = int(num_records * off_label_ratio)
    normal_count = num_records - off_label_count

    # 生成正常病历
    record_index = 1
    for _ in range(normal_count):
        dept = random.choice(DEPARTMENTS)
        record = generate_normal_record(dept, record_index, base_date)
        records.append(record)
        record_index += 1

    # 生成超适应症病历
    for _ in range(off_label_count):
        dept = random.choice(DEPARTMENTS)
        record = generate_off_label_record(dept, record_index, base_date)
        records.append(record)
        record_index += 1

    # 打乱顺序
    random.shuffle(records)

    # 重新编号
    for i, record in enumerate(records, 1):
        record["record_id"] = f"MR-{record['department_code']}-{i:03d}"
        record["patient_id"] = f"P{i:03d}"

    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        print(f"已生成 {len(records)} 条病历数据到: {output_path}")
        print(f"  - 正常病历: {normal_count} 条")
        print(f"  - 超适应症病历: {off_label_count} 条")
    else:
        return records

if __name__ == "__main__":
    import sys
    import os

    # 默认输出到 data/demo_medical_records.json
    script_dir = os.path.dirname(os.path.abspath(__file__))
    project_dir = os.path.dirname(script_dir)
    output_path = os.path.join(project_dir, "data", "demo_medical_records.json")

    # 确保data目录存在
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # 生成50条演示数据，40%超适应症比例
    generate_demo_data(num_records=50, off_label_ratio=0.4, output_path=output_path)