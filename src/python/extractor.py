"""
症状-药物SVO三元组抽取引擎
支持OpenAI/Anthropic API或Mock模式
"""
import os
import time
from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from data_loader import MedicalRecord, MedicalRecordLoader
from parser import LLMOutputParser, SVOTriplet, parse_llm_output
from postprocessor import PostProcessor
from prompts import build_extraction_prompt, build_structured_prompt


@dataclass
class ExtractionResult:
    """抽取结果容器"""
    record_id: str
    triplets: List[Dict[str, Any]]
    raw_output: str
    success: bool
    error: Optional[str] = None
    processing_time: float = 0.0


class BaseExtractor(ABC):
    """抽取引擎基类"""

    @abstractmethod
    def extract_from_text(self, text: str, department: str, record_id: str = None) -> str:
        """
        从文本中抽取三元组

        Returns:
            原始LLM输出字符串（JSON格式）
        """
        pass

    def extract_from_record(self, record: MedicalRecord) -> ExtractionResult:
        """从病历对象抽取三元组"""
        start_time = time.time()

        try:
            text = record.get_text_content()
            raw_output = self.extract_from_text(text, record.department, record.record_id)

            # 解析
            parser = LLMOutputParser(min_confidence=0.0)
            triplets = parser.parse(raw_output)

            # 后处理
            processor = PostProcessor(min_confidence=0.3)
            processed = processor.process(triplets)

            processing_time = time.time() - start_time

            return ExtractionResult(
                record_id=record.record_id,
                triplets=[t.to_dict() for t in processed],
                raw_output=raw_output,
                success=True,
                processing_time=processing_time
            )

        except Exception as e:
            processing_time = time.time() - start_time
            return ExtractionResult(
                record_id=record.record_id,
                triplets=[],
                raw_output="",
                success=False,
                error=str(e),
                processing_time=processing_time
            )


class OpenAIExtractor(BaseExtractor):
    """OpenAI GPT抽取器"""

    def __init__(self, api_key: str = None, model: str = "gpt-4o-mini", temperature: float = 0.0):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.model = model
        self.temperature = temperature
        self._client = None

    def _get_client(self):
        """懒加载OpenAI客户端"""
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key)
            except ImportError:
                raise ImportError("请安装 openai 包: pip install openai")
        return self._client

    def extract_from_text(self, text: str, department: str, record_id: str = None) -> str:
        """使用OpenAI API抽取三元组"""
        system_prompt, user_prompt = build_extraction_prompt(
            text=text,
            department=department
        )

        client = self._get_client()
        response = client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=self.temperature,
            max_tokens=4096
        )

        return response.choices[0].message.content


class AnthropicExtractor(BaseExtractor):
    """Anthropic Claude抽取器"""

    def __init__(self, api_key: str = None, model: str = "claude-sonnet-4-20250514", temperature: float = 0.0):
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.model = model
        self.temperature = temperature
        self._client = None

    def _get_client(self):
        """懒加载Anthropic客户端"""
        if self._client is None:
            try:
                from anthropic import Anthropic
                self._client = Anthropic(api_key=self.api_key)
            except ImportError:
                raise ImportError("请安装 anthropic 包: pip install anthropic")
        return self._client

    def extract_from_text(self, text: str, department: str, record_id: str = None) -> str:
        """使用Anthropic API抽取三元组"""
        system_prompt, user_prompt = build_extraction_prompt(
            text=text,
            department=department
        )

        client = self._get_client()
        response = client.messages.create(
            model=self.model,
            max_tokens=4096,
            temperature=self.temperature,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_prompt}
            ]
        )

        return response.content[0].text


class MockExtractor(BaseExtractor):
    """Mock抽取器（无API Key时使用）"""

    def __init__(self, model: str = "mock"):
        self.model = model

    def extract_from_text(self, text: str, department: str, record_id: str = None) -> str:
        """使用Mock LLM响应"""
        from mock_llm import MockLLMClient
        client = MockLLMClient(model=self.model)
        return client.extract(text, department)


def create_extractor(provider: str = None, **kwargs) -> BaseExtractor:
    """
    工厂函数：创建抽取器

    Args:
        provider: "openai", "anthropic", "mock" 或 None（自动选择）
        **kwargs: 传递给抽取器的其他参数

    Returns:
        BaseExtractor实例
    """
    if provider == "openai":
        return OpenAIExtractor(**kwargs)
    elif provider == "anthropic":
        return AnthropicExtractor(**kwargs)
    elif provider == "mock":
        return MockExtractor(**kwargs)

    # 自动选择：优先使用有API Key的
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if api_key:
        return OpenAIExtractor(api_key=api_key, **kwargs)

    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if api_key:
        return AnthropicExtractor(api_key=api_key, **kwargs)

    # 默认使用Mock
    return MockExtractor()


class BatchExtractor:
    """批量抽取引擎"""

    def __init__(self, extractor: BaseExtractor):
        self.extractor = extractor

    def extract_from_records(
        self,
        records: List[MedicalRecord],
        delay: float = 0.5,
        verbose: bool = True
    ) -> List[ExtractionResult]:
        """
        批量从病历列表抽取三元组

        Args:
            records: 病历列表
            delay: 请求间隔（秒），防止API限流
            verbose: 是否打印进度

        Returns:
            抽取结果列表
        """
        results = []

        for i, record in enumerate(records):
            if verbose:
                print(f"[{i+1}/{len(records)}] 抽取病历 {record.record_id} ({record.department})...")

            result = self.extractor.extract_from_record(record)
            results.append(result)

            if result.success:
                if verbose:
                    print(f"  -> 成功，抽取 {len(result.triplets)} 个三元组")
            else:
                if verbose:
                    print(f"  -> 失败: {result.error}")

            # 间隔，避免API限流
            if i < len(records) - 1 and delay > 0:
                time.sleep(delay)

        return results

    def extract_from_file(
        self,
        file_path: str,
        department_filter: str = None,
        **kwargs
    ) -> List[ExtractionResult]:
        """
        从文件批量抽取

        Args:
            file_path: 病历JSON文件路径
            department_filter: 可选，按科室筛选
            **kwargs: 传递给extract_from_records的参数

        Returns:
            抽取结果列表
        """
        loader = MedicalRecordLoader()
        records = loader.load_from_json(file_path)

        if department_filter:
            records = [r for r in records if r.department == department_filter]

        return self.extract_from_records(records, **kwargs)
