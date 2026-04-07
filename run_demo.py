#!/usr/bin/env python3
"""
演示入口脚本
一键运行完整演示流程：生成数据 -> 抽取 -> 图谱 -> 检测 -> 报告
"""

import os
import sys
import json
import argparse
from datetime import datetime

# 添加 src/python 到路径
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_PYTHON_DIR = os.path.join(SCRIPT_DIR, "src", "python")
sys.path.insert(0, SRC_PYTHON_DIR)

# 导入核心模块
from data_loader import MedicalRecordLoader
from drug_db import DrugDatabase
from extractor import SVOTripleExtractor
from graph_builder import CausalityGraphBuilder
from anomaly_detector import OffLabelDetector
from postprocessor import ResultPostProcessor


def run_demo(
    data_path: str = None,
    drug_db_path: str = None,
    output_dir: str = None,
    use_mock: bool = True,
    num_records: int = 50
):
    """
    运行完整演示流程

    Args:
        data_path: 病历数据路径
        drug_db_path: 药品数据库路径
        output_dir: 输出目录
        use_mock: 是否使用 Mock LLM
        num_records: 生成演示数据条数
    """
    print("=" * 60)
    print("  症状-药物因果图谱超适应症预警系统 - 演示模式")
    print("=" * 60)

    # 设置路径
    if data_path is None:
        data_path = os.path.join(SCRIPT_DIR, "data", "demo_medical_records.json")
    if drug_db_path is None:
        drug_db_path = os.path.join(SCRIPT_DIR, "data", "drug_manual.json")
    if output_dir is None:
        output_dir = os.path.join(SCRIPT_DIR, "data", "output")

    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)

    # 第一步：生成演示数据（如果不存在）
    if not os.path.exists(data_path):
        print("\n[步骤 0] 生成演示数据...")
        sys.path.insert(0, os.path.join(SCRIPT_DIR, "scripts"))
        try:
            from generate_demo_data import generate_demo_data
            generate_demo_data(num_records=num_records, output_path=data_path)
        except Exception as e:
            print(f"生成演示数据失败: {e}")
            print("将尝试使用现有数据...")
    else:
        print(f"\n[步骤 0] 使用现有数据: {data_path}")

    # 第二步：加载数据
    print("\n[步骤 1] 加载病历数据...")
    try:
        loader = MedicalRecordLoader(data_path)
        records = loader.load_all()
        print(f"  加载了 {len(records)} 条病历")
    except Exception as e:
        print(f"加载病历失败: {e}")
        return

    # 第三步：加载药品数据库
    print("\n[步骤 2] 加载药品数据库...")
    try:
        drug_db = DrugDatabase(drug_db_path)
        print(f"  加载了 {len(drug_db.get_all_drugs())} 种药物")
    except Exception as e:
        print(f"加载药品数据库失败: {e}")
        return

    # 第四步：抽取 SVO 三元组
    print("\n[步骤 3] 抽取 SVO 三元组...")
    extractor = SVOTripleExtractor(use_mock=use_mock)
    all_triplets = []

    for i, record in enumerate(records):
        try:
            triplets = extractor.extract_from_record(record)
            all_triplets.extend(triplets)
            if (i + 1) % 10 == 0:
                print(f"  已处理 {i + 1}/{len(records)} 条病历...")
        except Exception as e:
            print(f"  处理病历 {record.get('record_id', 'unknown')} 时出错: {e}")

    print(f"  共抽取 {len(all_triplets)} 个三元组")

    # 第五步：后处理
    print("\n[步骤 4] 后处理...")
    postprocessor = ResultPostProcessor()
    processed_triplets = postprocessor.process(all_triplets)
    print(f"  去重后剩余 {len(processed_triplets)} 个三元组")

    # 第六步：构建图谱
    print("\n[步骤 5] 构建因果图谱...")
    graph_builder = CausalityGraphBuilder()

    for triplet in processed_triplets:
        graph_builder.add_extraction_result(
            symptom=triplet.get("symptom"),
            drug=triplet.get("drug"),
            department=triplet.get("department"),
            confidence=triplet.get("confidence", 1.0)
        )

    stats = graph_builder.get_statistics()
    print(f"  图谱统计:")
    print(f"    - 节点数: {stats['total_nodes']}")
    print(f"    - 边数: {stats['total_edges']}")
    print(f"    - 症状节点: {stats['symptom_nodes']}")
    print(f"    - 药物节点: {stats['drug_nodes']}")

    # 第七步：异常检测
    print("\n[步骤 6] 异常检测（超适应症用药）...")
    detector = OffLabelDetector(graph_builder.graph, drug_db)

    signals = detector.detect_off_label_signals(
        min_frequency=1,
        min_anomaly_score=0
    )

    print(f"  发现 {len(signals)} 个信号")

    off_label_signals = [s for s in signals if not s.get("is_indicated", True)]
    print(f"  其中超适应症信号: {len(off_label_signals)} 个")

    # 显示高风险信号
    high_risk = [s for s in signals if s.get("anomaly_score", 0) >= 3.0]
    if high_risk:
        print(f"\n  高风险信号 (评分 >= 3.0): {len(high_risk)} 个")
        for signal in high_risk[:5]:
            print(f"    - {signal['drug_name']} -> {signal['symptom']}")
            print(f"      科室: {signal['department']}, 频次: {signal['frequency']}, 评分: {signal['anomaly_score']:.2f}")

    # 第八步：生成报告
    print("\n[步骤 7] 生成报告...")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    # JSON 报告
    json_report_path = os.path.join(output_dir, f"off_label_report_{timestamp}.json")
    report_data = {
        "generated_at": datetime.now().isoformat(),
        "total_records": len(records),
        "total_triplets": len(processed_triplets),
        "graph_stats": stats,
        "total_signals": len(signals),
        "off_label_signals_count": len(off_label_signals),
        "signals": signals
    }

    with open(json_report_path, "w", encoding="utf-8") as f:
        json.dump(report_data, f, ensure_ascii=False, indent=2)
    print(f"  JSON 报告: {json_report_path}")

    # 文本摘要报告
    txt_report_path = os.path.join(output_dir, f"off_label_summary_{timestamp}.txt")
    with open(txt_report_path, "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("  症状-药物因果图谱超适应症预警报告\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"病历数量: {len(records)}\n")
        f.write(f"抽取三元组: {len(processed_triplets)}\n\n")

        f.write("图谱统计:\n")
        f.write(f"  - 总节点数: {stats['total_nodes']}\n")
        f.write(f"  - 总边数: {stats['total_edges']}\n")
        f.write(f"  - 药物节点: {stats['drug_nodes']}\n")
        f.write(f"  - 症状节点: {stats['symptom_nodes']}\n\n")

        f.write(f"检测结果:\n")
        f.write(f"  - 总信号数: {len(signals)}\n")
        f.write(f"  - 超适应症信号: {len(off_label_signals)}\n")
        f.write(f"  - 高风险信号: {len(high_risk)}\n\n")

        if off_label_signals:
            f.write("超适应症信号详情:\n")
            for i, signal in enumerate(off_label_signals[:20], 1):
                f.write(f"\n{i}. {signal['drug_name']} -> {signal['symptom']}\n")
                f.write(f"   科室: {signal['department']}\n")
                f.write(f"   频次: {signal['frequency']}\n")
                f.write(f"   异常评分: {signal.get('anomaly_score', 0):.2f}\n")
                f.write(f"   说明书状态: {'适应症内' if signal.get('is_indicated') else '超适应症'}\n")

    print(f"  文本报告: {txt_report_path}")

    print("\n" + "=" * 60)
    print("  演示完成！")
    print("=" * 60)
    print(f"\n查看详细报告:")
    print(f"  JSON: {json_report_path}")
    print(f"  文本: {txt_report_path}")

    return report_data


def main():
    parser = argparse.ArgumentParser(
        description="症状-药物因果图谱演示脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python run_demo.py                          # 使用默认数据运行
  python run_demo.py --num-records 100        # 生成100条演示数据
  python run_demo.py --no-mock               # 使用真实 LLM（需要 API Key）
  python run_demo.py --data custom.json       # 使用自定义病历数据
        """
    )

    parser.add_argument(
        "--data",
        type=str,
        default=None,
        help="病历数据文件路径"
    )
    parser.add_argument(
        "--drug-db",
        type=str,
        default=None,
        help="药品数据库文件路径"
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="输出目录"
    )
    parser.add_argument(
        "--num-records",
        type=int,
        default=50,
        help="生成的演示数据条数 (默认: 50)"
    )
    parser.add_argument(
        "--no-mock",
        action="store_true",
        help="使用真实 LLM（需要设置 OPENAI_API_KEY 或 ANTHROPIC_API_KEY）"
    )

    args = parser.parse_args()

    try:
        run_demo(
            data_path=args.data,
            drug_db_path=args.drug_db,
            output_dir=args.output,
            use_mock=not args.no_mock,
            num_records=args.num_records
        )
    except KeyboardInterrupt:
        print("\n\n演示已取消")
        sys.exit(0)
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()