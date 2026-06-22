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
    MultiPolicyFinalReport,
)
from engine import DualPolicySimulator, ReimbursementEngine, MultiPolicySimulator
from analysis import AnalysisAggregator, MultiPolicyAnalysisAggregator
from report import ReportFormatter, money, pct, sign_money, MultiPolicyReportFormatter, _format_fund_breakdown
from sample_data import get_all_sample_data, get_all_sample_data_multi_policy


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
            f"{'旧自付':>10s} {'旧基金':>10s} {'新自付':>10s} {'新基金':>10s} {'基金差':>10s} {'主要因素':<14s} {'计算路径'} "
        )
        lines.append("")
        lines.append(header)
        lines.append("  " + "-" * 150)

        old_p_results = old_results.get(pid, {})
        new_p_results = new_results.get(pid, {})

        for rec in precs:
            old_r = old_p_results.get(rec.record_id)
            new_r = new_p_results.get(rec.record_id)

            prefix = "(退)" if rec.is_refund else "    "
            dname = rec.drug_name
            tags = []
            if rec.is_refund:
                tags.append("退费")
            if new_r and new_r.is_non_insured:
                tags.append("非医保")
            if new_r and new_r.is_separate_pay:
                tags.append("单独")
            if tags:
                dname = dname + "[" + ",".join(tags) + "]"
            if len(dname) > 13:
                dname = dname[:12] + "…"

            old_self_s = money(old_r.self_amount) if old_r else "N/A"
            old_fund_s = money(old_r.fund_amount) if old_r else "N/A"
            new_self_s = money(new_r.self_amount) if new_r else "N/A"
            new_fund_s = money(new_r.fund_amount) if new_r else "N/A"

            fund_diff_s = ""
            primary_factor_s = ""
            if old_r and new_r:
                fund_diff = new_r.fund_amount - old_r.fund_amount
                fund_diff_s = sign_money(fund_diff)
                bd = ReimbursementEngine.calculate_factor_effects(old_r, new_r, rec)
                if abs(bd.total) > 0.01:
                    pf, pa = bd.primary_factor()
                    primary_factor_s = pf
                if new_r.is_non_insured:
                    primary_factor_s = "非医保剔除"
                elif rec.is_refund:
                    primary_factor_s = "退费冲正"

            path = new_r.calculation_path if new_r else ""
            if len(path) > 30:
                path = path[:29] + "…"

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
                f"{fund_diff_s:>10s} "
                f"{primary_factor_s:<14s} "
                f"{path}"
            )
            lines.append(line)

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def dump_multi_policy_calculation_details(
    patients: Dict[str, Patient],
    records: List[PharmacyRecord],
    all_results: Dict[str, Dict[str, Dict[str, SingleCalculationResult]]],
    policy_id_to_name: Dict[str, str],
    output_path: str,
):
    records_by_patient: Dict[str, List[PharmacyRecord]] = {}
    for r in records:
        records_by_patient.setdefault(r.patient_id, []).append(r)

    policy_ids = list(policy_id_to_name.keys())
    baseline_pid = policy_ids[0]

    lines = []
    lines.append("=" * 140)
    lines.append("  多方案对比 - 单笔费用计算明细（逐笔）")
    lines.append("=" * 140)
    lines.append(f"  基线政策: {policy_id_to_name[baseline_pid]}")
    for pid in policy_ids[1:]:
        lines.append(f"  对比方案: {policy_id_to_name[pid]}")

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

        header_parts = [
            f"  {'日期':<12s} {'机构':<6s} {'药品':<16s} {'数量':>4s} {'总额':>10s}"
        ]
        for p_pid in policy_ids:
            pname = policy_id_to_name[p_pid]
            short = pname
            if len(short) > 10:
                short = short[:9] + "…"
            header_parts.append(f"{'自付@' + short:>14s}")
            header_parts.append(f"{'基金@' + short:>14s}")
        header_parts.append(f"{'主要因素':<14s}")
        header_parts.append(f"{'计算路径(基线)'}")
        lines.append("")
        lines.append(" ".join(header_parts))
        lines.append("  " + "-" * 170)

        patient_results_by_policy = {}
        for p_pid in policy_ids:
            patient_results_by_policy[p_pid] = all_results.get(p_pid, {}).get(pid, {})

        for rec in precs:
            prefix = "(退)" if rec.is_refund else "    "
            dname = rec.drug_name
            tags = []
            if rec.is_refund:
                tags.append("退费")
            baseline_r = patient_results_by_policy.get(baseline_pid, {}).get(rec.record_id)
            if baseline_r and baseline_r.is_non_insured:
                tags.append("非医保")
            if baseline_r and baseline_r.is_separate_pay:
                tags.append("单独")
            if tags:
                dname = dname + "[" + ",".join(tags) + "]"
            if len(dname) > 15:
                dname = dname[:14] + "…"

            row_parts = [
                f"  {prefix}{rec.transaction_date.strftime('%Y-%m-%d'):<12s} "
                f"{rec.institution_id:<6s} "
                f"{dname:<16s} "
                f"{rec.quantity:>4d} "
                f"{money(rec.total_amount):>10s}"
            ]

            baseline_r = None
            results_by_policy = {}
            for p_pid in policy_ids:
                r = patient_results_by_policy.get(p_pid, {}).get(rec.record_id)
                results_by_policy[p_pid] = r
                if p_pid == baseline_pid:
                    baseline_r = r
                self_s = money(r.self_amount) if r else "N/A"
                fund_s = money(r.fund_amount) if r else "N/A"
                row_parts.append(f"{self_s:>14s}")
                row_parts.append(f"{fund_s:>14s}")

            primary_factor_s = ""
            if rec.is_refund:
                primary_factor_s = "退费冲正"
            elif baseline_r and baseline_r.is_non_insured:
                primary_factor_s = "非医保剔除"
            else:
                max_diff = 0
                max_factor = ""
                for p_pid in policy_ids[1:]:
                    r = results_by_policy.get(p_pid)
                    if baseline_r and r:
                        bd = ReimbursementEngine.calculate_factor_effects(baseline_r, r, rec)
                        if abs(bd.total) > abs(max_diff):
                            max_diff = bd.total
                            pf, _ = bd.primary_factor()
                            max_factor = pf
                if max_factor:
                    primary_factor_s = max_factor
            row_parts.append(f"{primary_factor_s:<14s}")

            path = baseline_r.calculation_path if baseline_r else ""
            if len(path) > 30:
                path = path[:29] + "…"
            row_parts.append(path)
            lines.append(" ".join(row_parts))

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def run_multi_policy_simulation(output_dir: str = "output"):
    print("  [1/5] 加载多方案样例数据...")
    all_policies, drugs, institutions, patients, records = get_all_sample_data_multi_policy()

    policy_id_to_name = {p.policy_id: p.name for p in all_policies}
    baseline_policy = all_policies[0]
    print(f"        - 基线政策: {baseline_policy.name}")
    for p in all_policies[1:]:
        print(f"        - 对比方案: {p.name}")
    print(f"        - 患者数: {len(patients)}")
    print(f"        - 购药记录: {len(records)} (其中退费: {sum(1 for r in records if r.is_refund)})")
    print(f"        - 药品目录: {len(drugs)} 种")
    print(f"        - 定点机构: {len(institutions)} 家")

    print("  [2/5] 初始化多方案模拟器...")
    simulator = MultiPolicySimulator(all_policies, drugs, institutions)
    simulator.load_data(patients, records)

    print(f"  [3/5] 运行 {len(all_policies)} 套政策口径下的逐笔计算...")
    all_results = simulator.run_simulation()
    total_records_calc = sum(len(v) for v in all_results[baseline_policy.policy_id].values())
    print(f"        - 共计算 {total_records_calc} 笔记录 × {len(all_policies)} 方案 = {total_records_calc * len(all_policies)} 次")

    print("  [4/5] 执行多方案聚合分析与稳定性评分...")
    disease_name_map = {
        code: info["name"] for code, info in baseline_policy.disease_catalog.items()
    }
    aggregator = MultiPolicyAnalysisAggregator(
        patients=patients,
        records=records,
        drugs=drugs,
        institutions=institutions,
        disease_name_map=disease_name_map,
        policy_id_to_name=policy_id_to_name,
        baseline_policy_id=baseline_policy.policy_id,
    )
    report: MultiPolicyFinalReport = aggregator.build_final_report(all_results)

    print("  [5/5] 生成多方案对比输出文件...")
    os.makedirs(output_dir, exist_ok=True)

    report_text = MultiPolicyReportFormatter.format_text_report(report)
    report_path = os.path.join(output_dir, "multi_policy_comparison_report.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_text)
    print(f"        - 多方案对比报告已保存: {report_path}")

    summary_text = MultiPolicyReportFormatter.format_summary(report)
    summary_path = os.path.join(output_dir, "multi_policy_summary.txt")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write(summary_text)
    print(f"        - 多方案摘要已保存: {summary_path}")

    details_path = os.path.join(output_dir, "multi_policy_calculation_details.txt")
    dump_multi_policy_calculation_details(
        patients, records, all_results, policy_id_to_name, details_path
    )
    print(f"        - 多方案逐笔明细已保存: {details_path}")

    return report, report_text, summary_text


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
|    ✓ 多方案政策同时对比       ✓ 旧/新政策双口径对比                             |
|    ✓ 年度累计自动处理         ✓ 跨机构购药汇总                                 |
|    ✓ 退费冲正反向计算         ✓ 病种备案变更追踪                               |
|    ✓ 单独支付/起付线/比例/限额全覆盖                                           |
|    ✓ 患者自付变化矩阵         ✓ 基金新增支出分析                               |
|    ✓ 重点药品波动监测         ✓ 机构分流差异识别                               |
|    ✓ 稳定性综合评分           ✓ 需人工解释人群智能识别                         |
 \______________________________________________________________________________/
"""
    print(banner)


def main():
    print_console_banner()
    print("=" * 80)
    print("  启动医保政策多方案对比模拟计算")
    print("=" * 80)

    output_dir = "output"
    try:
        report, report_text, summary_text = run_multi_policy_simulation(output_dir)
    except Exception as e:
        import traceback
        print(f"\n  [错误] 多方案模拟运行失败: {e}")
        traceback.print_exc()
        sys.exit(1)

    print("\n" + "=" * 80)
    print("  【多方案对比 - 执行摘要】")
    print("=" * 80)
    print(summary_text)
    print()

    print("=" * 80)
    print("  【关键指标一览】")
    print("=" * 80)
    if report.policy_rankings:
        best_pid = report.policy_rankings[0]
        best_pm = report.policy_metrics[best_pid]
        print(f"  ★ 推荐方案（综合最优）: {best_pm.policy_name}")
        print(f"    综合评分: {best_pm.overall_score:.2f}/100  {MultiPolicyReportFormatter._stars(best_pm.overall_score)}")
        print(f"    稳定性评分: {best_pm.stability_score:.0f}/100  基金风控评分: {best_pm.fund_risk_score:.0f}/100")
        print(f"    受益率: {pct(best_pm.beneficiary_rate)}  平均自付降幅: {pct(best_pm.avg_self_reduction)}")
        print(f"    基金新增支出: {sign_money(best_pm.total_fund_vs_baseline)}")

        print("\n  各方案综合排名:")
        for rank, pid in enumerate(report.policy_rankings, 1):
            pm = report.policy_metrics[pid]
            print(f"    {rank}. {pm.policy_name:<24s} 综合 {pm.overall_score:>5.1f} | 稳定 {pm.stability_score:>3.0f} | 风控 {pm.fund_risk_score:>3.0f} | 受益 {pct(pm.beneficiary_rate):>6s} | 基金 {sign_money(pm.total_fund_vs_baseline):>14s}")

    print(f"\n  需人工解释人群: {len(report.patients_needing_explanation)} 人")
    print(f"  高波动重点药品: {len(report.high_volatility_drugs)} 种")
    print(f"  机构分流明显: {len(report.institution_diversion_detail)} 家")

    if report.patients_needing_explanation:
        print("\n  需重点解释的典型人群 (TOP3):")
        for i, p in enumerate(report.patients_needing_explanation[:3], 1):
            print(f"    {i}. {p.patient_name}（{p.insurance_type}）: {p.explanation_reason}")

    if report.high_volatility_drugs:
        print("\n  基金波动最大药品 (TOP3):")
        for i, d in enumerate(report.high_volatility_drugs[:3], 1):
            print(f"    {i}. {d.drug_name:<16s} 波动标准差 {money(d.fund_volatility):>14s}  患者{d.patient_count}人")

    print("\n" + "=" * 80)
    print(f"  详细报告文件:")
    print(f"    1. {os.path.abspath(os.path.join(output_dir, 'multi_policy_comparison_report.txt'))}")
    print(f"    2. {os.path.abspath(os.path.join(output_dir, 'multi_policy_calculation_details.txt'))}")
    print(f"    3. {os.path.abspath(os.path.join(output_dir, 'multi_policy_summary.txt'))}")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    sys.exit(main())
