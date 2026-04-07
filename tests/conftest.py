"""
pytest配置文件
"""
import sys
import os
from pathlib import Path

# 确保src/python目录在Python路径中
src_python = Path(__file__).parent.parent / "src" / "python"
sys.path.insert(0, str(src_python))

# 设置测试数据目录
TEST_DATA_DIR = Path(__file__).parent / "test_data"
TEST_DATA_DIR.mkdir(exist_ok=True)