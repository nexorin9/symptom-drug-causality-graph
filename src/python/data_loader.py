"""
病历JSON读取器 - 支持脱敏模拟数据
"""
import json
import os
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime


class MedicalRecord:
    """病历记录数据模型"""

    def __init__(
        self,
        record_id: str,
        patient_id: str,
        department: str,
        department_code: str,
        symptoms: List[str],
        drug_orders: List[Dict[str, Any]],
        timestamp: str,
        chief_complaint: Optional[str] = None,
        diagnosis: Optional[List[str]] = None
    ):
        self.record_id = record_id
        self.patient_id = patient_id
        self.department = department
        self.department_code = department_code
        self.symptoms = symptoms
        self.drug_orders = drug_orders
        self.timestamp = timestamp
        self.chief_complaint = chief_complaint
        self.diagnosis = diagnosis

    def to_dict(self) -> Dict[str, Any]:
        return {
            "record_id": self.record_id,
            "patient_id": self.patient_id,
            "department": self.department,
            "department_code": self.department_code,
            "symptoms": self.symptoms,
            "drug_orders": self.drug_orders,
            "timestamp": self.timestamp,
            "chief_complaint": self.chief_complaint,
            "diagnosis": self.diagnosis
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MedicalRecord":
        return cls(
            record_id=data["record_id"],
            patient_id=data["patient_id"],
            department=data["department"],
            department_code=data["department_code"],
            symptoms=data.get("symptoms", []),
            drug_orders=data.get("drug_orders", []),
            timestamp=data["timestamp"],
            chief_complaint=data.get("chief_complaint"),
            diagnosis=data.get("diagnosis")
        )

    def get_text_content(self) -> str:
        """将病历转换为可处理的文本格式"""
        parts = []
        if self.chief_complaint:
            parts.append(f"主诉: {self.chief_complaint}")
        if self.symptoms:
            parts.append(f"症状: {', '.join(self.symptoms)}")
        if self.diagnosis:
            parts.append(f"诊断: {', '.join(self.diagnosis)}")

        drug_info = []
        for order in self.drug_orders:
            drug_name = order.get("drug_name", "")
            dosage = order.get("dosage", "")
            route = order.get("route", "")
            freq = order.get("frequency", "")
            drug_info.append(f"{drug_name} {dosage} {route} {freq}".strip())
        if drug_info:
            parts.append(f"用药: {', '.join(drug_info)}")

        parts.append(f"科室: {self.department}")
        parts.append(f"时间: {self.timestamp}")

        return "; ".join(filter(None, parts))


class MedicalRecordLoader:
    """病历数据加载器"""

    def __init__(self, data_dir: Optional[str] = None):
        self.data_dir = Path(data_dir) if data_dir else Path(__file__).parent.parent.parent / "data"
        self._records: List[MedicalRecord] = []

    def load_from_json(self, file_path: str) -> List[MedicalRecord]:
        """从JSON文件加载病历数据"""
        full_path = self.data_dir / file_path if not os.path.isabs(file_path) else Path(file_path)

        if not full_path.exists():
            raise FileNotFoundError(f"病历数据文件不存在: {full_path}")

        with open(full_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        records = []
        if isinstance(data, list):
            for item in data:
                records.append(MedicalRecord.from_dict(item))
        elif isinstance(data, dict) and "records" in data:
            for item in data["records"]:
                records.append(MedicalRecord.from_dict(item))

        self._records = records
        return records

    def get_records_by_department(self, department: str) -> List[MedicalRecord]:
        """按科室筛选病历"""
        return [r for r in self._records if r.department == department]

    def get_all_records(self) -> List[MedicalRecord]:
        """获取所有已加载的病历"""
        return self._records

    def get_departments(self) -> List[str]:
        """获取所有科室列表"""
        return list(set(r.department for r in self._records))

    def get_drugs_in_record(self, record: MedicalRecord) -> List[str]:
        """从病历中提取所有药物名称"""
        drugs = []
        for order in record.drug_orders:
            drug_name = order.get("drug_name", "")
            if drug_name:
                drugs.append(drug_name)
        return drugs
