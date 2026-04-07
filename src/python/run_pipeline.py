#!/usr/bin/env python3
"""
症状-药物因果图谱全流程分析脚本

将数据加载→抽取→后处理→图谱构建→异常检测→报告输出
打包为单脚本，支持命令行直接运行（无需API）

用法:
    python run_pipeline.py --input ../data/medical_records.json \\
                           --drug-db ../data/drug_manual.json \\
                           --output ../data/output \\
                           --mock

参数:
    --input       病历JSON文件路径
    --drug-db     药品说明书数据库JSON路径
    --output      输出目录路径（默认 ./output）
    --mock        使用Mock LLM（无需API Key）
    --top-n       返回的Top N信号数量（默认20）
    --verbose     输出详细日志
    --help        显示帮助信息
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

# 添加当前目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_loader import MedicalRecordLoader
from drug_db import DrugDatabase
from extractor import create_extractor, BatchExtractor
from graph_builder import GraphBuilder
from anomaly_detector import AnomalyDetector


def parse_args() -> argparse.Namespace:
    """解析命令行参数"""
    parser = argparse.ArgumentParser(
        description="症状-药物因果图谱全流程分析脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 使用Mock LLM运行（无需API Key）
  python run_pipeline.py --input ../data/medical_records.json \\
                         --drug-db ../data/drug_manual.json \\
                         --output ../data/output \\
                         --mock

  # 使用真实API运行
  python run_pipeline.py --input ../data/medical_records.json \\
                         --drug-db ../data/drug_manual.json \\
                         --output ../data/output

  # 指定Top N信号数量
  python run_pipeline.py --input ../data/medical_records.json \\
                         --drug-db ../data/drug_manual.json \\
                         --top-n 30
        """
    )

    parser.add_argument(
        "--input", "-i",
        required=True,
        help="病历JSON文件路径"
    )
    parser.add_argument(
        "--drug-db", "-d",
        required=True,
        help="药品说明书数据库JSON路径"
    )
    parser.add_argument(
        "--output", "-o",
        default="./output",
        help="输出目录路径（默认: ./output）"
    )
    parser.add_argument(
        "--mock", "-m",
        action="store_true",
        help="使用Mock LLM（无需API Key）"
    )
    parser.add_argument(
        "--top-n", "-n",
        type=int,
        default=20,
        help="返回的Top N信号数量（默认: 20）"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="输出详细日志"
    )
    parser.add_argument(
        "--version", "-V",
        action="version",
        version="%(prog)s 1.0.0"
    )

    return parser.parse_args()


def print_step(step: str, message: str, verbose: bool = False) -> None:
    """打印步骤信息"""
    if verbose:
        print(f"[{step}] {message}")
    else:
        print(f"  {step}: {message}")


def ensure_output_dir(output_dir: str) -> Path:
    """确保输出目录存在"""
    path = Path(output_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_medical_records(input_path: str, verbose: bool = False) -> List:
    """加载病历数据"""
    print_step("加载病历", f"读取文件: {input_path}", verbose)

    loader = MedicalRecordLoader()
    records = loader.load_from_json(input_path)

    print_step("加载病历", f"成功加载 {len(records)} 条病历", verbose)
    return records


def load_drug_database(drug_db_path: str, verbose: bool = False) -> DrugDatabase:
    """加载药品数据库"""
    print_step("加载药品库", f"读取文件: {drug_db_path}", verbose)

    drug_db = DrugDatabase()
    drug_db.load_from_json(drug_db_path)

    print_step("加载药品库", f"成功加载 {len(drug_db.get_all_drugs())} 种药品", verbose)
    return drug_db


def extract_triplets(
    records: List,
    use_mock: bool = False,
    verbose: bool = False
) -> tuple:
    """抽取三元组"""
    provider = "mock" if use_mock else None
    extractor = create_extractor(provider=provider)

    if verbose:
        extractor_name = "Mock" if use_mock else "Auto-detected (real)"
        print_step("创建抽取器", f"类型: {extractor_name}")

    batch_extractor = BatchExtractor(extractor)
    results = batch_extractor.extract_from_records(
        records,
        delay=0.3,
        verbose=verbose
    )

    # 统计
    success_count = sum(1 for r in results if r.success)
    total_triplets = sum(len(r.triplets) for r in results)

    print_step("三元组抽取", f"成功 {success_count}/{len(records)} 条，抽取 {total_triplets} 个三元组", verbose)

    return results, total_triplets


def build_graph(
    records: List,
    extraction_results: list,
    verbose: bool = False
) -> GraphBuilder:
    """构建因果图谱"""
    print_step("构建图谱", "初始化图谱构建器", verbose)

    graph_builder = GraphBuilder()

    # 将抽取结果添加到图谱
    for record, result in zip(records, extraction_results):
        if result.success and result.triplets:
            graph_builder.add_extraction_result_to_graph(
                result.triplets,
                record_id=record.record_id
            )

    # 输出图谱统计
    stats = graph_builder.graph_statistics()
    print_step(
        "构建图谱",
        f"节点: {stats['total_nodes']}, 边: {stats['total_edges']}, "
        f"科室: {len(stats['departments'])}",
        verbose
    )

    return graph_builder


def detect_anomalies(
    graph_builder: GraphBuilder,
    drug_db: DrugDatabase,
    top_n: int = 20,
    verbose: bool = False
) -> Dict[str, Any]:
    """异常检测"""
    print_step("异常检测", "计算PageRank并检测超适应症信号", verbose)

    detector = AnomalyDetector(drug_db=drug_db)
    graph = graph_builder.get_graph()

    # 检测超适应症信号
    signals = detector.detect_off_label_signals(
        graph,
        top_n=top_n,
        min_frequency=1
    )

    # 生成报告
    report = detector.generate_report(signals, include_indicated=False)
    report["detector_version"] = "1.0.0"
    report["pipeline_version"] = "1.0.0"
    report["generated_at"] = datetime.now().isoformat()

    # 统计信息
    off_label_count = len([s for s in signals if not s.is_indicated])
    indicated_count = len(signals) - off_label_count

    print_step(
        "异常检测",
        f"发现 {len(signals)} 个信号（超适应症: {off_label_count}, 适应症内: {indicated_count}）",
        verbose
    )

    return report


def save_outputs(
    output_dir: Path,
    graph_builder: GraphBuilder,
    detection_report: Dict[str, Any],
    extraction_results: list,
    verbose: bool = False
) -> None:
    """保存输出文件"""
    print_step("保存输出", f"输出目录: {output_dir}", verbose)

    # 1. 保存图谱
    graph_path = output_dir / "causality_graph.json"
    graph_builder.save_to_file(str(graph_path))
    print_step("保存输出", f"  图谱: {graph_path}", verbose)

    # 2. 保存检测报告
    report_path = output_dir / "off_label_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(detection_report, f, ensure_ascii=False, indent=2)
    print_step("保存输出", f"  报告: {report_path}", verbose)

    # 3. 保存抽取结果详情
    extractions = []
    for result in extraction_results:
        extractions.append({
            "record_id": result.record_id,
            "success": result.success,
            "error": result.error,
            "triplets": result.triplets,
            "processing_time": round(result.processing_time, 3)
        })

    extractions_path = output_dir / "extractions.json"
    with open(extractions_path, "w", encoding="utf-8") as f:
        json.dump(extractions, f, ensure_ascii=False, indent=2)
    print_step("保存输出", f"  抽取详情: {extractions_path}", verbose)

    # 4. 保存摘要
    summary = {
        "pipeline_version": "1.0.0",
        "generated_at": datetime.now().isoformat(),
        "graph_file": str(graph_path),
        "report_file": str(report_path),
        "extractions_file": str(extractions_path),
        "total_signals": detection_report.get("total_signals", 0),
        "total_evidence_count": detection_report.get("total_evidence_count", 0),
        "high_risk_signals_count": len(detection_report.get("high_risk_signals", []))
    }

    summary_path = output_dir / "summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print_step("保存输出", f"  摘要: {summary_path}", verbose)


def print_banner() -> None:
    """打印Banner"""
    banner = """
╔══════════════════════════════════════════════════════════════╗
║     症状-药物因果图谱超适应症预警系统 - 全流程分析          ║
║     Symptom-Drug Causality Graph Off-Label Detection         ║
╚══════════════════════════════════════════════════════════════╝
    """
    print(banner)


def print_summary(
    records_count: int,
    drugs_count: int,
    triplets_count: int,
    graph_stats: Dict[str, Any],
    report: Dict[str, Any],
    elapsed_time: float
) -> None:
    """打印执行摘要"""
    print("\n" + "=" * 60)
    print("执行摘要")
    print("=" * 60)
    print(f"  病历数量:        {records_count}")
    print(f"  药品数量:        {drugs_count}")
    print(f"  抽取三元组:      {triplets_count}")
    print(f"  图谱节点:        {graph_stats['total_nodes']}")
    print(f"  图谱边:          {graph_stats['total_edges']}")
    print(f"  覆盖科室:        {', '.join(graph_stats.get('departments', []))}")
    print(f"  超适应症信号:    {report.get('total_signals', 0)}")
    print(f"  高风险信号:      {len(report.get('high_risk_signals', []))}")
    print(f"  执行时间:        {elapsed_time:.2f} 秒")
    print("=" * 60)

    # 显示Top 5超适应症信号
    signals = report.get("all_signals", [])
    if signals:
        print("\nTop 5 超适应症信号:")
        print("-" * 60)
        for i, signal in enumerate(signals[:5], 1):
            indicator = "[超适应]" if not signal.get("is_indicated") else "[适应症内]"
            print(f"  {i}. {indicator} {signal['drug_name']} → {signal['symptom']}")
            print(f"     科室: {signal['department']} | 频次: {signal['frequency']} | "
                  f"异常分数: {signal['anomaly_score']:.4f}")


def main() -> int:
    """主函数"""
    args = parse_args()

    print_banner()
    print(f"开始分析... (时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')})\n")

    start_time = time.time()

    try:
        # 步骤1: 加载数据
        records = load_medical_records(args.input, args.verbose)
        drug_db = load_drug_database(args.drug_db, args.verbose)

        # 步骤2: 抽取三元组
        extraction_results, triplets_count = extract_triplets(
            records,
            use_mock=args.mock,
            verbose=args.verbose
        )

        # 步骤3: 构建图谱
        graph_builder = build_graph(records, extraction_results, args.verbose)
        graph_stats = graph_builder.graph_statistics()

        # 步骤4: 异常检测
        report = detect_anomalies(
            graph_builder,
            drug_db,
            top_n=args.top_n,
            verbose=args.verbose
        )

        # 步骤5: 保存输出
        output_dir = ensure_output_dir(args.output)
        save_outputs(output_dir, graph_builder, report, extraction_results, args.verbose)

        # 计算总耗时
        elapsed_time = time.time() - start_time

        # 打印摘要
        print_summary(
            records_count=len(records),
            drugs_count=len(drug_db.get_all_drugs()),
            triplets_count=triplets_count,
            graph_stats=graph_stats,
            report=report,
            elapsed_time=elapsed_time
        )

        print(f"\n✓ 分析完成！结果已保存至: {output_dir}")
        return 0

    except FileNotFoundError as e:
        print(f"\n✗ 文件未找到: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"\n✗ 执行出错: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())