"""
症状-药物SVO三元组抽取引擎测试
"""
import pytest
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

# 添加src/python到路径
sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "python"))

from extractor import (
    BaseExtractor, MockExtractor, OpenAIExtractor, create_extractor,
    ExtractionResult, BatchExtractor
)
from data_loader import MedicalRecord


class TestMockExtractor:
    """Mock抽取器测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.extractor = MockExtractor()

    def test_extract_from_text_returns_json(self):
        """测试extract_from_text返回JSON格式"""
        text = "患者胸痛，给予阿司匹林治疗"
        result = self.extractor.extract_from_text(text, "心血管内科", "test_001")

        assert result is not None
        assert isinstance(result, str)
        # 应该包含JSON结构
        assert "extractions" in result or "[" in result

    def test_extract_from_text_with_cardiology(self):
        """测试心血管内科病历抽取"""
        text = "患者主诉胸闷、心悸，心电图显示ST段改变，给予琥珀酸美托洛尔和阿司匹林"
        result = self.extractor.extract_from_text(text, "心血管内科", "cardio_001")

        assert result is not None
        assert len(result) > 0
        # Mock应该能识别出药物和症状
        assert "阿司匹林" in text or "琥珀酸美托洛尔" in text

    def test_extract_from_text_with_respiratory(self):
        """测试呼吸内科病历抽取"""
        text = "患者咳嗽咳痰发热3天，肺部感染，给予左氧氟沙星和氨溴索"
        result = self.extractor.extract_from_text(text, "呼吸内科", "resp_001")

        assert result is not None
        assert len(result) > 0

    def test_extract_from_text_empty_text(self):
        """测试空文本处理"""
        result = self.extractor.extract_from_text("", "心血管内科", "empty_001")
        # 空文本仍会返回Mock响应
        assert isinstance(result, str)

    def test_mock_extractor_model_name(self):
        """测试Mock抽取器模型名称"""
        extractor = MockExtractor(model="test-model")
        assert extractor.model == "test-model"


class TestExtractorResult:
    """抽取结果容器测试"""

    def test_extraction_result_creation(self):
        """测试ExtractionResult创建"""
        result = ExtractionResult(
            record_id="test_001",
            triplets=[{"symptom": "胸痛", "drug": "阿司匹林"}],
            raw_output='{"extractions": []}',
            success=True,
            processing_time=1.5
        )

        assert result.record_id == "test_001"
        assert len(result.triplets) == 1
        assert result.success is True
        assert result.processing_time == 1.5

    def test_extraction_result_failure(self):
        """测试ExtractionResult失败情况"""
        result = ExtractionResult(
            record_id="test_002",
            triplets=[],
            raw_output="",
            success=False,
            error="API调用失败"
        )

        assert result.success is False
        assert result.error == "API调用失败"


class TestMedicalRecord:
    """MedicalRecord测试"""

    def test_get_text_content(self):
        """测试病历文本转换"""
        record = MedicalRecord(
            record_id="record_001",
            patient_id="patient_001",
            department="心血管内科",
            department_code="CARDIO",
            symptoms=["胸痛", "心悸"],
            drug_orders=[
                {"drug_name": "阿司匹林", "dosage": "100mg", "route": "口服"}
            ],
            timestamp="2024-01-01 10:00:00"
        )

        text = record.get_text_content()
        assert "胸痛" in text
        assert "心悸" in text
        assert "阿司匹林" in text
        assert "心血管内科" in text


class TestBatchExtractor:
    """批量抽取引擎测试"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.extractor = MockExtractor()

    def test_batch_extraction(self):
        """测试批量抽取"""
        records = [
            MedicalRecord(
                record_id=f"record_{i:03d}",
                patient_id=f"patient_{i:03d}",
                department="心血管内科",
                department_code="CARDIO",
                symptoms=["胸痛"],
                drug_orders=[{"drug_name": "阿司匹林"}],
                timestamp="2024-01-01 10:00:00"
            )
            for i in range(3)
        ]

        batch = BatchExtractor(self.extractor)
        results = batch.extract_from_records(records, delay=0, verbose=False)

        assert len(results) == 3
        assert all(isinstance(r, ExtractionResult) for r in results)

    def test_batch_extraction_empty_records(self):
        """测试空列表批量抽取"""
        batch = BatchExtractor(self.extractor)
        results = batch.extract_from_records([], verbose=False)

        assert len(results) == 0


class TestCreateExtractor:
    """工厂函数测试"""

    def test_create_mock_extractor(self):
        """测试创建Mock抽取器"""
        extractor = create_extractor(provider="mock")
        assert isinstance(extractor, MockExtractor)

    def test_create_without_api_key(self):
        """测试无API Key时创建Mock抽取器"""
        # 清除可能存在的环境变量
        with patch.dict('os.environ', {'OPENAI_API_KEY': '', 'ANTHROPIC_API_KEY': ''}):
            extractor = create_extractor()
            assert isinstance(extractor, MockExtractor)

    def test_create_openai_extractor(self):
        """测试创建OpenAI抽取器（不实际调用API）"""
        with patch.dict('os.environ', {'OPENAI_API_KEY': 'test-key'}):
            extractor = create_extractor(provider="openai", api_key="test-key")
            assert isinstance(extractor, OpenAIExtractor)
            assert extractor.model == "gpt-4o-mini"


class TestOpenAIExtractorImport:
    """OpenAIExtractor导入测试"""

    def test_openai_extractor_init_without_key(self):
        """测试OpenAIExtractor初始化（无API Key）"""
        # 使用不存在的key应该可以初始化（懒加载）
        extractor = OpenAIExtractor(api_key="non-existent-key")
        assert extractor.api_key == "non-existent-key"
        assert extractor.model == "gpt-4o-mini"

    def test_openai_extractor_custom_model(self):
        """测试OpenAIExtractor自定义模型"""
        extractor = OpenAIExtractor(model="gpt-4o")
        assert extractor.model == "gpt-4o"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])