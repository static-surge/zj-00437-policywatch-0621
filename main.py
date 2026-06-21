#!/usr/bin/env python3
import json
import os
import sys
from typing import Dict, List

from models import (
    Policy,
    Patient,
    PharmacyRecord,
    DrugInfo,
    Institution,
    SingleCalculationResult,
    FinalReport,
)
from engine import DualPolicySimulator, ReimbursementEngine
from analysis import AnalysisAggregator
from report import ReportFormatter, money, pct, sign_money
from sample_data import get_all_sample_data


def dump_calculation_details(
    patients: Dict[str, Patient],
    records: List[PharmacyRecord],
    old_results: Dict[str, Dict[str, SingleCalculationResult]],
    new_results: Dict[str, Dict[str, SingleCalculationResult]],
    output_path: str,
):
    records_by_patient: Dict[str, List[PharmacyRecord]] = {}
    for r in records:
        records_by_patient.setdefault(r.patient_id, []).append(r)

    lines = []
    lines.append("=" * 120)
    lines.append("  单笔费用计算明细（逐笔对比）")
    lines.append("=" * 120)

    for pid in sorted(patients.keys()):
        patient = patients[pid]
        precs = sorted(
            records_by_patient.get(pid, []),
            key=lambda r: r.transaction_date,
        )
        if not precs:
            continue

        lines.append(f"\n--- 患者: {patient.name} ({pid}) · {patient.insurance_type.value} · {patient.insurance_tier} ---")
        active_diseases = patient.get_active_diseases(precs[-1].transaction_date)
        if active_diseases:
            dlist = ", ".join(
                f"{d.disease_name}(特病:{d.special_outpatient})" for d in active_diseases
            )
            lines.append(f"  备案病种: {dlist}")
        else:
            lines.append("  备案病种: 无")

        header = (
            f"  {'日期':<12s} {'机构':<6s} {'药品':<14s} {'数量':>4s} {'总额':>10s} "
            f"{'旧自付':>10s} {'旧基金':>10s} {'新自付':>10s} {'新基金':>10s} {'计算路径'} "
        )
        lines.append("")
        lines.append(header)
        lines.append("  " + "-" * 120)

        old_p_results = old_results.get(pid, {})
        new_p_results = new_results.get(pid, {})

        for rec in precs:
            old_r = old_p_results.get(rec.record_id)
            new_r = new_p_results.get(rec.record_id)

            prefix = "(退)" if rec.is_refund else "    "
            dname = rec.drug_name
            if len(dname) > 13:
                dname = dname[:12] + "…"

            old_self_s = money(old_r.self_amount) if old_r else "N/A"
            old_fund_s = money(old_r.fund_amount) if old_r else "N/A"
            new_self_s = money(new_r.self_amount) if new_r else "N/A"
            new_fund_s = money(new_r.fund_amount) if new_r else "N/A"

            path = new_r.calculation_path if new_r else ""
            if len(path) > 38:
                path = path[:37] + "…"

            line = (
                f"  {prefix}{rec.transaction_date.strftime('%Y-%m-%d'):<12s} "
                f"{rec.institution_id:<6s} "
                f"{dname:<14s} "
                f"{rec.quantity:>4d} "
                f"{money(rec.total_amount):>10s} "
                f"{old_self_s:>10s} "
                f"{old_fund_s:>10s} "
                f"{new_self_s:>10s} "
                f"{new_fund_s:>10s} "
                f"{path}"
            )
            lines.append(line)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def run_simulation_with_sample_data(output_dir: str = "output"):
    print("  [1/5] 加载样例数据...")
    old_policy, new_policy, drugs, institutions, patients, records = get_all_sample_data()

    print(f"        - 政策版本: {old_policy.name} → {new_policy.name}")
    print(f"        - 患者数: {len(patients)}")
    print(f"        - 购药记录: {len(records)} (其中退费: {sum(1 for r in records if r.is_refund)})")
    print(f"        - 药品目录: {len(drugs)} 种")
    print(f"        - 定点机构: {len(institutions)} 家")

    print("  [2/5] 初始化双政策模拟器...")
    simulator = DualPolicySimulator(old_policy, new_policy, drugs, institutions)
    simulator.load_data(patients, records)

    print("  [3/5] 运行两套政策口径下的逐笔计算（含年度累计、跨机构、退费冲正、病种变更）...")
    old_results, new_results = simulator.run_simulation()

    total_records_calc = sum(len(v) for v in old_results.values())
    print(f"        - 共计算 {total_records_calc} 笔记录")

    print("  [4/5] 执行聚合分析（按患者/药品/病种/机构/参保类型）...")
    disease_name_map = {
        code: info["name"] for code, info in old_policy.disease_catalog.items()
    }
    aggregator = AnalysisAggregator(
        patients=patients,
        records=records,
        drugs=drugs,
        institutions=institutions,
        disease_name_map=disease_name_map,
    )
    report = aggregator.build_final_report(old_results, new_results)

    print("  [5/5] 生成输出文件...")
    os.makedirs(output_dir, exist_ok=True)

    report_text = ReportFormatter.format_text_report(
        report, old_policy.name, new_policy.name
    )
    report_path = os.path.join(output_dir, "policy_simulation_report.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_text)
    print(f"        - 主报告已保存: {report_path}")

    summary_text = ReportFormatter.format_summary(report)
    summary_path = os.path.join(output_dir, "summary.txt")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write(summary_text)
    print(f"        - 摘要已保存: {summary_path}")

    details_path = os.path.join(output_dir, "calculation_details.txt")
    dump_calculation_details(
        patients, records, old_results, new_results, details_path
    )
    print(f"        - 逐笔明细已保存: {details_path}")

    return report, report_text, summary_text


def print_console_banner():
    banner = r"""
  ______________________________________________________________________________
 /                                                                              \
|    医保政策调整模拟计算工具                                                    |
|    Medical Insurance Policy Simulation Engine                                  |
|                                                                                |
|    功能特性：                                                                   |
|    ✓ 旧/新政策双口径对比     ✓ 年度累计自动处理                                 |
|    ✓ 跨机构购药汇总         ✓ 退费冲正反向计算                                 |
|    ✓ 病种备案变更追踪       ✓ 单独支付范围/起付线/比例/限额全覆盖              |
|    ✓ 多维度聚合分析         ✓ 异常波动/重点人群智能识别                         |
 \______________________________________________________________________________/
"""
    print(banner)


def main():
    print_console_banner()
    print("=" * 80)
    print("  启动医保政策模拟计算")
    print("=" * 80)

    output_dir = "output"
    try:
        report, report_text, summary_text = run_simulation_with_sample_data(output_dir)
    except Exception as e:
        import traceback
        print(f"\n  [错误] 模拟运行失败: {e}")
        traceback.print_exc()
        sys.exit(1)

    print("\n" + "=" * 80)
    print("  【执行摘要 - 控制台版】")
    print("=" * 80)
    print(summary_text)
    print()

    print("=" * 80)
    print("  【关键指标一览】")
    print("=" * 80)
    print(f"  受益患者数           : {report.beneficiary_count} / {report.total_patients} 人  ({pct(report.beneficiary_rate)})")
    print(f"  可能增加的基金支出   : {sign_money(report.total_fund_increase)}")
    print(f"  个人自付下降幅度     : 平均 {pct(report.avg_self_reduction)}")
    print(f"  异常波动案例数       : {len(report.abnormal_cases)} 例")
    print(f"  需重点解释人群       : {len(report.key_population)} 人")

    if report.top_fund_increase_drugs:
        print("\n  TOP3 基金增量药品:")
        for i, d in enumerate(report.top_fund_increase_drugs[:3], 1):
            print(f"    {i}. {d.drug_name:<16s}  {sign_money(d.fund_diff):>14s}  患者{d.patient_count}人")

    if report.key_population:
        print("\n  需重点解释的典型人群:")
        for i, p in enumerate(report.key_population[:3], 1):
            print(f"    {i}. {p.patient_name}（{p.insurance_type}）: {p.explanation_reason}")

    if report.abnormal_cases:
        print("\n  异常波动典型案例:")
        for i, p in enumerate(report.abnormal_cases[:3], 1):
            print(f"    {i}. {p.patient_name}: {p.fluctuation_reason}")

    print("\n" + "=" * 80)
    print(f"  详细报告文件:")
    print(f"    1. {os.path.abspath(os.path.join(output_dir, 'policy_simulation_report.txt'))}")
    print(f"    2. {os.path.abspath(os.path.join(output_dir, 'calculation_details.txt'))}")
    print(f"    3. {os.path.abspath(os.path.join(output_dir, 'summary.txt'))}")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    sys.exit(main())
