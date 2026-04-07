"""
数据验证工具 - Schema校验
"""
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from pydantic import BaseModel, Field, field_validator


class DrugOrderSchema(BaseModel):
    """药物医嘱Schema"""
    drug_name: str = Field(..., min_length=1, description="药品名称")
    dosage: Optional[str] = Field(None, description="剂量")
    route: Optional[str] = Field(None, description="给药途径")
    frequency: Optional[str] = Field(None, description="给药频率")
    duration: Optional[str] = Field(None, description="疗程")


class MedicalRecordSchema(BaseModel):
    """病历记录Schema"""
    record_id: str = Field(..., min_length=1, description="病历号")
    patient_id: str = Field(..., min_length=1, description="患者ID")
    department: str = Field(..., min_length=1, description="科室名称")
    department_code: str = Field(..., min_length=1, description="科室编码")
    symptoms: List[str] = Field(default_factory=list, description="症状列表")
    drug_orders: List[DrugOrderSchema] = Field(default_factory=list, description="药物医嘱")
    timestamp: str = Field(..., description="时间戳")
    chief_complaint: Optional[str] = Field(None, description="主诉")
    diagnosis: Optional[List[str]] = Field(None, description="诊断")

    @field_validator("timestamp")
    @classmethod
    def validate_timestamp(cls, v: str) -> str:
        """验证时间戳格式"""
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            # 尝试常见格式
            for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S"]:
                try:
                    datetime.strptime(v, fmt)
                    return v
                except ValueError:
                    continue
            raise ValueError(f"时间戳格式无效: {v}")
        return v


class DrugIndicationSchema(BaseModel):
    """药品适应症Schema"""
    symptom: str = Field(..., min_length=1, description="适应症状")
    severity: str = Field("main", description="严重程度: main/secondary")


class DrugSchema(BaseModel):
    """药品Schema"""
    drug_id: str = Field(..., min_length=1, description="药品ID")
    drug_name: str = Field(..., min_length=1, description="药品名称")
    generic_name: Optional[str] = Field(None, description="通用名")
    indications: List[DrugIndicationSchema] = Field(default_factory=list, description="适应症")
    contraindications: List[str] = Field(default_factory=list, description="禁忌症")
    adverse_reactions: List[str] = Field(default_factory=list, description="不良反应")
    dosage: Optional[str] = Field(None, description="剂量")
    route: Optional[str] = Field(None, description="给药途径")
    category: Optional[str] = Field(None, description="药品分类")


class DepartmentMappingSchema(BaseModel):
    """科室映射Schema"""
    department_code: str = Field(..., description="科室编码")
    department_name: str = Field(..., description="科室名称")
    ward_type: Optional[str] = Field(None, description="病区类型")


class DataValidator:
    """数据验证器"""

    @staticmethod
    def validate_medical_record(record: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        验证病历记录
        返回: (是否有效, 错误信息)
        """
        try:
            MedicalRecordSchema(**record)
            return True, None
        except Exception as e:
            return False, str(e)

    @staticmethod
    def validate_drug(drug: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        验证药品数据
        返回: (是否有效, 错误信息)
        """
        try:
            DrugSchema(**drug)
            return True, None
        except Exception as e:
            return False, str(e)

    @staticmethod
    def validate_department_mapping(mapping: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        验证科室映射
        返回: (是否有效, 错误信息)
        """
        try:
            DepartmentMappingSchema(**mapping)
            return True, None
        except Exception as e:
            return False, str(e)

    @staticmethod
    def validate_batch_medical_records(
        records: List[Dict[str, Any]]
    ) -> Tuple[List[Tuple[int, bool, Optional[str]]], int]:
        """
        批量验证病历记录
        返回: (每条记录的结果列表, 有效记录数)
        """
        results = []
        valid_count = 0

        for i, record in enumerate(records):
            is_valid, error = DataValidator.validate_medical_record(record)
            results.append((i, is_valid, error))
            if is_valid:
                valid_count += 1

        return results, valid_count

    @staticmethod
    def validate_batch_drugs(
        drugs: List[Dict[str, Any]]
    ) -> Tuple[List[Tuple[int, bool, Optional[str]]], int]:
        """
        批量验证药品数据
        返回: (每条记录的结果列表, 有效记录数)
        """
        results = []
        valid_count = 0

        for i, drug in enumerate(drugs):
            is_valid, error = DataValidator.validate_drug(drug)
            results.append((i, is_valid, error))
            if is_valid:
                valid_count += 1

        return results, valid_count
