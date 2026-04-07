"""
药品说明书结构化数据模型
"""
import json
from pathlib import Path
from typing import List, Dict, Any, Optional, Set
from dataclasses import dataclass


@dataclass
class DrugIndication:
    """药品适应症"""
    symptom: str  # 适应症状
    severity: str = "main"  # main: 主要适应症, secondary: 次要适应症


class Drug:
    """药品数据模型"""

    def __init__(
        self,
        drug_id: str,
        drug_name: str,
        generic_name: Optional[str] = None,
        indications: Optional[List[DrugIndication]] = None,
        contraindications: Optional[List[str]] = None,
        adverse_reactions: Optional[List[str]] = None,
        dosage: Optional[str] = None,
        route: Optional[str] = None,
        category: Optional[str] = None
    ):
        self.drug_id = drug_id
        self.drug_name = drug_name
        self.generic_name = generic_name
        self.indications = indications or []
        self.contraindications = contraindications or []
        self.adverse_reactions = adverse_reactions or []
        self.dosage = dosage
        self.route = route
        self.category = category

    def to_dict(self) -> Dict[str, Any]:
        return {
            "drug_id": self.drug_id,
            "drug_name": self.drug_name,
            "generic_name": self.generic_name,
            "indications": [
                {"symptom": ind.symptom, "severity": ind.severity}
                for ind in self.indications
            ],
            "contraindications": self.contraindications,
            "adverse_reactions": self.adverse_reactions,
            "dosage": self.dosage,
            "route": self.route,
            "category": self.category
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Drug":
        indications = []
        for ind in data.get("indications", []):
            if isinstance(ind, str):
                indications.append(DrugIndication(symptom=ind))
            else:
                indications.append(DrugIndication(
                    symptom=ind.get("symptom", ""),
                    severity=ind.get("severity", "main")
                ))

        return cls(
            drug_id=data["drug_id"],
            drug_name=data["drug_name"],
            generic_name=data.get("generic_name"),
            indications=indications,
            contraindications=data.get("contraindications", []),
            adverse_reactions=data.get("adverse_reactions", []),
            dosage=data.get("dosage"),
            route=data.get("route"),
            category=data.get("category")
        )

    def get_indication_symptoms(self) -> Set[str]:
        """获取所有适应症症状列表"""
        return {ind.symptom for ind in self.indications}

    def is_indicated_for(self, symptom: str) -> bool:
        """检查是否适用于给定症状"""
        symptom_lower = symptom.lower()
        for ind in self.indications:
            if symptom_lower in ind.symptom.lower() or ind.symptom.lower() in symptom_lower:
                return True
        return False


class DrugDatabase:
    """药品数据库"""

    def __init__(self):
        self._drugs: Dict[str, Drug] = {}
        self._name_to_id: Dict[str, str] = {}

    def load_from_json(self, file_path: str) -> "DrugDatabase":
        """从JSON文件加载药品数据"""
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"药品数据库文件不存在: {path}")

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)

        drugs_list = data if isinstance(data, list) else data.get("drugs", [])

        for item in drugs_list:
            drug = Drug.from_dict(item)
            self._drugs[drug.drug_id] = drug
            self._name_to_id[drug.drug_name.lower()] = drug.drug_id
            if drug.generic_name:
                self._name_to_id[drug.generic_name.lower()] = drug.drug_id

        return self

    def get_drug(self, drug_id: str) -> Optional[Drug]:
        """根据ID获取药品"""
        return self._drugs.get(drug_id)

    def get_drug_by_name(self, name: str) -> Optional[Drug]:
        """根据名称获取药品"""
        drug_id = self._name_to_id.get(name.lower())
        return self._drugs.get(drug_id) if drug_id else None

    def get_all_drugs(self) -> List[Drug]:
        """获取所有药品"""
        return list(self._drugs.values())

    def get_drugs_by_category(self, category: str) -> List[Drug]:
        """按类别筛选药品"""
        return [
            drug for drug in self._drugs.values()
            if drug.category and category.lower() in drug.category.lower()
        ]

    def check_indication(self, drug_name: str, symptom: str) -> bool:
        """检查药品是否对症状有适应症"""
        drug = self.get_drug_by_name(drug_name)
        if not drug:
            return False
        return drug.is_indicated_for(symptom)
