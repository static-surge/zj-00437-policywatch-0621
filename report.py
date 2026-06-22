from models import (
    FinalReport,
    PatientSummary,
    DrugSummary,
    DiseaseSummary,
    InstitutionSummary,
    InsuranceSummary,
    MultiPolicyFinalReport,
    PolicyVersionMetrics,
    MultiPolicyPatientSummary,
    MultiPolicyDrugSummary,
    MultiPolicyInstitutionSummary,
    FundChangeBreakdown,
)


def money(n: float) -> str:
    return f"¥{n:,.2f}"


def pct(n: float) -> str:
    return f"{n * 100:.1f}%"


def sign_money(n: float) -> str:
    sign = "+" if n >= 0 else ""
    return f"{sign}¥{n:,.2f}"


def _format_fund_breakdown(bd: FundChangeBreakdown, indent: str = "    ") -> str:
    lines = []
    if abs(bd.rate_change_effect) > 0.01:
        lines.append(f"{indent}· 政策比例调整：{sign_money(bd.rate_change_effect)}")
    if abs(bd.deductible_change_effect) > 0.01:
        lines.append(f"{indent}· 起付线调整：{sign_money(bd.deductible_change_effect)}")
    if abs(bd.limit_change_effect) > 0.01:
        lines.append(f"{indent}· 年度限额调整：{sign_money(bd.limit_change_effect)}")
    if abs(bd.separate_pay_change_effect) > 0.01:
        lines.append(f"{indent}· 单独支付政策：{sign_money(bd.separate_pay_change_effect)}")
    if abs(bd.refund_effect) > 0.01:
        lines.append(f"{indent}· 退费冲正：{sign_money(bd.refund_effect)}")
    if abs(bd.non_insured_effect) > 0.01:
        lines.append(f"{indent}· 非医保药品剔除：{sign_money(bd.non_insured_effect)}")
    if abs(bd.other_effect) > 0.01:
        lines.append(f"{indent}· 其他因素：{sign_money(bd.other_effect)}")
    if not lines:
        lines.append(f"{indent}· 无显著因素变化")
    return "\n".join(lines)


def _section_header(title: str) -> str:
    line = "=" * 80
    return f"\n{line}\n  {title}\n{line}"


def _subsection_header(title: str) -> str:
    line = "-" * 80
    return f"\n{line}\n  {title}\n{line}"


class ReportFormatter:
    @staticmethod
    def format_text_report(report: FinalReport, old_policy_name: str, new_policy_name: str) -> str:
        sections = []

        sections.append(_section_header("医保政策调整模拟分析报告"))
        sections.append(f"\n  计算时间：{report.calculation_timestamp}")
        sections.append(f"  对比口径：【{old_policy_name}】 → 【{new_policy_name}】")

        sections.append(_section_header("一、总体指标概览"))
        rows = [
            ("纳入分析患者总数", f"{report.total_patients} 人"),
            ("政策受益患者数", f"{report.beneficiary_count} 人"),
            ("政策受益率", pct(report.beneficiary_rate)),
            ("基金预计新增支出", sign_money(report.total_fund_increase)),
            ("患者平均自付下降幅度", pct(report.avg_self_reduction)),
        ]
        sections.append("")
        for label, val in rows:
            sections.append(f"  {label:<20s}：{val}")

        sections.append(_section_header("二、基金变化因素分解"))
        if report.total_fund_breakdown:
            bd = report.total_fund_breakdown
            primary_factor, primary_amount = bd.primary_factor()
            sections.append(f"\n  总体基金变化：{sign_money(bd.total)}")
            sections.append(f"  主要驱动因素：{primary_factor}（{sign_money(primary_amount)}）")
            sections.append("")
            sections.append("  各因素明细：")
            sections.append(_format_fund_breakdown(bd, "    "))
            sections.append("")
            sections.append(f"  退费冲正合计：{sign_money(bd.refund_effect)}")
            sections.append(f"  非医保药品剔除合计：{sign_money(bd.non_insured_effect)}")
        else:
            sections.append("\n  无因素分解数据。")

        sections.append(_section_header("三、按参保类型汇总"))
        header = f"  {'参保类型':<10s} {'患者数':>6s} {'旧基金':>14s} {'新基金':>14s} {'基金变化':>14s} {'旧自付比':>10s} {'新自付比':>10s}"
        sections.append(header)
        sections.append("  " + "-" * 82)
        for ins in report.insurance_breakdown:
            line = (
                f"  {ins.insurance_type:<10s} "
                f"{ins.patient_count:>5d}人 "
                f"{money(ins.old_total_fund):>14s} "
                f"{money(ins.new_total_fund):>14s} "
                f"{sign_money(ins.fund_diff):>14s} "
                f"{pct(ins.old_avg_self_pct):>10s} "
                f"{pct(ins.new_avg_self_pct):>10s}"
            )
            sections.append(line)

        sections.append(_section_header("四、按病种汇总"))
        header = f"  {'病种名称':<18s} {'患者数':>6s} {'旧基金':>14s} {'新基金':>14s} {'基金变化':>14s}"
        sections.append(header)
        sections.append("  " + "-" * 72)
        for dis in report.disease_breakdown:
            line = (
                f"  {dis.disease_name:<18s} "
                f"{dis.patient_count:>5d}人 "
                f"{money(dis.old_total_fund):>14s} "
                f"{money(dis.new_total_fund):>14s} "
                f"{sign_money(dis.fund_diff):>14s}"
            )
            sections.append(line)

        sections.append(_section_header("五、按机构汇总"))
        header = f"  {'机构名称':<22s} {'等级':<4s} {'患者数':>6s} {'记录数':>6s} {'旧基金':>12s} {'新基金':>12s} {'基金变化':>14s}"
        sections.append(header)
        sections.append("  " + "-" * 82)
        for inst in report.institution_breakdown:
            line = (
                f"  {inst.institution_name:<22s} "
                f"{inst.level:<4s} "
                f"{inst.patient_count:>5d}人 "
                f"{inst.record_count:>5d}笔 "
                f"{money(inst.old_total_fund):>12s} "
                f"{money(inst.new_total_fund):>12s} "
                f"{sign_money(inst.fund_diff):>14s}"
            )
            sections.append(line)

        sections.append(_section_header("六、按药品汇总（按基金支出增加额排序）"))
        header = f"  {'药品名称':<20s} {'患者数':>6s} {'总量':>6s} {'旧基金':>14s} {'新基金':>14s} {'基金变化':>14s} {'主要驱动':<14s}"
        sections.append(header)
        sections.append("  " + "-" * 94)
        for drug in report.drug_breakdown:
            primary_name = ""
            if drug.fund_breakdown:
                pf, _ = drug.fund_breakdown.primary_factor()
                primary_name = pf
            tags = []
            if drug.is_separate_pay:
                tags.append("单独")
            if drug.is_non_insured:
                tags.append("非医保")
            tag_str = "[" + ",".join(tags) + "]" if tags else ""
            line = (
                f"  {drug.drug_name + tag_str:<20s} "
                f"{drug.patient_count:>5d}人 "
                f"{drug.total_quantity:>5d} "
                f"{money(drug.old_total_fund):>14s} "
                f"{money(drug.new_total_fund):>14s} "
                f"{sign_money(drug.fund_diff):>14s} "
                f"{primary_name:<14s}"
            )
            sections.append(line)

        sections.append(_section_header("七、TOP5 基金支出增加最多药品"))
        for i, drug in enumerate(report.top_fund_increase_drugs, 1):
            sections.append(f"\n  第{i}位：{drug.drug_name}（{drug.drug_code}）")
            tags = []
            if drug.is_separate_pay:
                tags.append("单独支付")
            if drug.is_non_insured:
                tags.append("非医保")
            if tags:
                sections.append(f"    药品属性：{'、'.join(tags)}")
            sections.append(f"    涉及患者：{drug.patient_count} 人    总数量：{drug.total_quantity}")
            sections.append(f"    旧政策基金：{money(drug.old_total_fund)}    新政策基金：{money(drug.new_total_fund)}")
            sections.append(f"    基金变化：{sign_money(drug.fund_diff)}")
            if drug.fund_breakdown:
                pf, pa = drug.fund_breakdown.primary_factor()
                sections.append(f"    主要驱动：{pf}（{sign_money(pa)}）")
                sections.append(_format_fund_breakdown(drug.fund_breakdown, "    "))

        sections.append(_section_header("八、TOP10 自付下降幅度最大的受益患者"))
        for i, p in enumerate(report.top_beneficiaries, 1):
            sections.append(f"\n  第{i}位：{p.patient_name}（{p.patient_id}）· {p.insurance_type}")
            sections.append(f"    旧自付：{money(p.old_total_self)} → 新自付：{money(p.new_total_self)}    自付减少：{sign_money(p.self_diff)}")
            sections.append(f"    旧基金：{money(p.old_total_fund)} → 新基金：{money(p.new_total_fund)}    基金增加：{sign_money(p.fund_diff)}")
            sections.append(f"    自付下降幅度：{pct(p.self_reduction_rate)}    购药记录：{p.record_count} 笔")
            if p.fund_breakdown and abs(p.fund_breakdown.total) > 100:
                pf, pa = p.fund_breakdown.primary_factor()
                sections.append(f"    基金变化主因：{pf}（{sign_money(pa)}）")
            if p.refund_amount and abs(p.refund_amount) > 0.01:
                sections.append(f"    退费冲正：{sign_money(p.refund_amount)}")
            if p.non_insured_amount and abs(p.non_insured_amount) > 0.01:
                sections.append(f"    非医保剔除：{sign_money(p.non_insured_amount)}")

        sections.append(_section_header("九、异常波动案例"))
        if report.abnormal_cases:
            for p in report.abnormal_cases:
                sections.append(f"\n  患者：{p.patient_name}（{p.patient_id}）· {p.insurance_type}")
                sections.append(f"    波动原因：{p.fluctuation_reason}")
                sections.append(f"    旧自付：{money(p.old_total_self)} → 新自付：{money(p.new_total_self)}")
                sections.append(f"    旧基金：{money(p.old_total_fund)} → 新基金：{money(p.new_total_fund)}")
                sections.append(f"    基金变化：{sign_money(p.fund_diff)}    自付降幅：{pct(p.self_reduction_rate)}")
                if p.fund_breakdown:
                    sections.append(f"    因素分解：")
                    sections.append(_format_fund_breakdown(p.fund_breakdown, "      "))
                if p.refund_amount and abs(p.refund_amount) > 0.01:
                    sections.append(f"    退费冲正：{sign_money(p.refund_amount)}")
                if p.non_insured_amount and abs(p.non_insured_amount) > 0.01:
                    sections.append(f"    非医保剔除：{sign_money(p.non_insured_amount)}")
        else:
            sections.append("\n  未检测到异常波动案例。")

        sections.append(_section_header("十、政策落地后需重点解释的人群"))
        if report.key_population:
            for i, p in enumerate(report.key_population, 1):
                sections.append(f"\n  第{i}类：{p.patient_name}（{p.patient_id}）· {p.insurance_type}")
                sections.append(f"    解释原因：{p.explanation_reason}")
                sections.append(f"    旧自付：{money(p.old_total_self)} → 新自付：{money(p.new_total_self)}")
                sections.append(f"    旧基金：{money(p.old_total_fund)} → 新基金：{money(p.new_total_fund)}")
                sections.append(f"    是否受益：{'是' if p.is_beneficiary else '否'}    自付降幅：{pct(p.self_reduction_rate)}")
                if p.fund_breakdown:
                    sections.append(f"    基金变化分解：")
                    sections.append(_format_fund_breakdown(p.fund_breakdown, "      "))
                if p.refund_amount and abs(p.refund_amount) > 0.01:
                    sections.append(f"    退费冲正：{sign_money(p.refund_amount)}")
                if p.non_insured_amount and abs(p.non_insured_amount) > 0.01:
                    sections.append(f"    非医保剔除：{sign_money(p.non_insured_amount)}")
                if p.separate_pay_amount and abs(p.separate_pay_amount) > 0.01:
                    sections.append(f"    单独支付：{sign_money(p.separate_pay_amount)}")
                if p.limit_hit_count and p.limit_hit_count > 0:
                    sections.append(f"    年度限额触及：{p.limit_hit_count} 次")
        else:
            sections.append("\n  未识别到需要重点解释的人群。")

        sections.append(_section_header("十一、每位患者明细"))
        header = (
            f"  {'ID':<6s} {'姓名':<8s} {'参保':<6s} {'笔数':>4s} "
            f"{'旧自付':>12s} {'新自付':>12s} {'自付差':>12s} "
            f"{'旧基金':>12s} {'新基金':>12s} {'基金差':>12s} {'降幅':>8s} {'受益':>4s}"
        )
        sections.append(header)
        sections.append("  " + "-" * 118)

        all_patients = report.patient_breakdown if report.patient_breakdown else []
        if not all_patients:
            all_patients_map = {}
            for p in report.top_beneficiaries:
                all_patients_map[p.patient_id] = p
            for p in report.abnormal_cases:
                all_patients_map[p.patient_id] = p
            for p in report.key_population:
                all_patients_map[p.patient_id] = p
            all_patients = sorted(all_patients_map.values(), key=lambda x: x.patient_id)

        for p in all_patients:
            line = (
                f"  {p.patient_id:<6s} "
                f"{p.patient_name:<8s} "
                f"{p.insurance_type:<6s} "
                f"{p.record_count:>4d} "
                f"{money(p.old_total_self):>12s} "
                f"{money(p.new_total_self):>12s} "
                f"{sign_money(p.self_diff):>12s} "
                f"{money(p.old_total_fund):>12s} "
                f"{money(p.new_total_fund):>12s} "
                f"{sign_money(p.fund_diff):>12s} "
                f"{pct(p.self_reduction_rate):>8s} "
                f"{'是' if p.is_beneficiary else '否':>4s}"
            )
            sections.append(line)

        sections.append("\n" + "=" * 80)
        sections.append("  报告结束")
        sections.append("=" * 80 + "\n")

        return "\n".join(sections)

    @staticmethod
    def format_summary(report: FinalReport) -> str:
        lines = []
        lines.append("【医保政策模拟 - 执行摘要】")
        lines.append(f"  患者总数: {report.total_patients} | 受益: {report.beneficiary_count} ({pct(report.beneficiary_rate)})")
        lines.append(f"  基金新增支出: {sign_money(report.total_fund_increase)} | 平均自付降幅: {pct(report.avg_self_reduction)}")
        if report.total_fund_breakdown:
            pf, pa = report.total_fund_breakdown.primary_factor()
            lines.append(f"  基金变化主因: {pf} ({sign_money(pa)})")
            if abs(report.total_fund_breakdown.refund_effect) > 100:
                lines.append(f"  退费冲正影响: {sign_money(report.total_fund_breakdown.refund_effect)}")
            if abs(report.total_fund_breakdown.non_insured_effect) > 100:
                lines.append(f"  非医保剔除影响: {sign_money(report.total_fund_breakdown.non_insured_effect)}")
        if report.top_fund_increase_drugs:
            top = report.top_fund_increase_drugs[0]
            lines.append(f"  基金增量最大药品: {top.drug_name} ({sign_money(top.fund_diff)})")
        if report.key_population:
            lines.append(f"  需重点解释人群: {len(report.key_population)} 人")
        if report.abnormal_cases:
            lines.append(f"  异常波动案例: {len(report.abnormal_cases)} 例")
        return "\n".join(lines)


class MultiPolicyReportFormatter:
    @staticmethod
    def _stars(score: float) -> str:
        if score >= 85:
            return "★★★★★"
        elif score >= 70:
            return "★★★★☆"
        elif score >= 55:
            return "★★★☆☆"
        elif score >= 40:
            return "★★☆☆☆"
        else:
            return "★☆☆☆☆"

    @staticmethod
    def format_text_report(report: MultiPolicyFinalReport) -> str:
        sections = []
        sections.append(_section_header("医保政策多方案对比分析报告"))
        sections.append(f"\n  计算时间：{report.calculation_timestamp}")
        sections.append(f"  基线政策：【{report.baseline_policy_name}】")
        sections.append(f"  对比方案：{' / '.join(report.comparison_policy_names)}")

        sections.append(_section_header("一、政策方案综合评分与排名"))
        rank_header = (
            f"  {'排名':>4s} {'政策方案':<24s} {'综合评分':>10s} {'评级':<8s} "
            f"{'稳定分':>8s} {'基金风控分':>10s} {'受益率':>8s} {'基金新增':>14s} {'平均自付降幅':>12s}"
        )
        sections.append(rank_header)
        sections.append("  " + "-" * 120)
        for rank, pid in enumerate(report.policy_rankings, 1):
            pm: PolicyVersionMetrics = report.policy_metrics[pid]
            line = (
                f"  {rank:>3d}. "
                f"{pm.policy_name:<24s} "
                f"{pm.overall_score:>8.2f}  "
                f"{MultiPolicyReportFormatter._stars(pm.overall_score):<8s} "
                f"{pm.stability_score:>6.0f}   "
                f"{pm.fund_risk_score:>8.0f}     "
                f"{pct(pm.beneficiary_rate):>8s} "
                f"{sign_money(pm.total_fund_vs_baseline):>14s} "
                f"{pct(pm.avg_self_reduction):>12s}"
            )
            sections.append(line)

        sections.append(_section_header("二、各方案详细指标对比"))
        sections.append("")
        for pid in report.policy_rankings:
            pm: PolicyVersionMetrics = report.policy_metrics[pid]
            sections.append(f"  ▌ {pm.policy_name}")
            sections.append(f"    · 综合评分：{pm.overall_score:.2f} / 100  {MultiPolicyReportFormatter._stars(pm.overall_score)}")
            sections.append(f"    · 稳定性评分：{pm.stability_score:.0f} / 100")
            sections.append(f"      - 患者自付降幅标准差：{pm.self_reduction_std:.4f}（越小越稳）")
            sections.append(f"      - 高值药品基金波动系数：{pm.high_cost_drug_volatility:.4f}（越小越稳）")
            sections.append(f"      - 机构分流指数：{pm.institution_diversion_index:.4f}（越小越稳）")
            sections.append(f"      - 异常波动案例数：{pm.abnormal_case_count} 例")
            sections.append(f"    · 基金风控评分：{pm.fund_risk_score:.0f} / 100")
            sections.append(f"      - 基金较基线新增：{sign_money(pm.total_fund_vs_baseline)}")
            sections.append(f"      - 患者基金增加额标准差：{money(pm.fund_increase_std)}（离散度）")
            sections.append(f"      - 需重点解释人群：{pm.key_population_count} 人")
            sections.append(f"    · 受益情况：")
            sections.append(f"      - 受益患者：{pm.beneficiary_count} / {pm.total_patients} 人（{pct(pm.beneficiary_rate)}）")
            sections.append(f"      - 平均自付降幅：{pct(pm.avg_self_reduction)}")
            sections.append("")

        sections.append(_section_header("三、各方案基金变化因素分解"))
        if report.policy_fund_breakdown:
            for pid in report.policy_rankings:
                pname = report.policy_metrics[pid].policy_name
                bd = report.policy_fund_breakdown.get(pid)
                if bd:
                    pf, pa = bd.primary_factor()
                    sections.append(f"\n  ▌ {pname}")
                    sections.append(f"    基金较基线变化：{sign_money(bd.total)}")
                    sections.append(f"    主要驱动因素：{pf}（{sign_money(pa)}）")
                    sections.append(f"    各因素明细：")
                    sections.append(_format_fund_breakdown(bd, "      "))
                    if abs(bd.refund_effect) > 0.01:
                        sections.append(f"    退费冲正合计：{sign_money(bd.refund_effect)}")
                    if abs(bd.non_insured_effect) > 0.01:
                        sections.append(f"    非医保药品剔除合计：{sign_money(bd.non_insured_effect)}")
        else:
            sections.append("\n  无基金变化因素分解数据。")

        sections.append(_section_header("四、每位患者在各方案下的自付变化"))
        policy_display_names = [report.baseline_policy_name] + [
            report.policy_metrics[pid].policy_name for pid in report.policy_rankings
        ]
        policy_ids_ordered = [list(report.policy_metrics.keys())[0]] + report.policy_rankings
        baseline_pid = policy_ids_ordered[0]

        col_w = 14
        header_parts = [f"{'患者':<10s} {'参保':<6s}"]
        for pname in policy_display_names:
            short = pname
            if len(short) > 12:
                short = short[:11] + "…"
            header_parts.append(f"{short:>{col_w}s}")
        header_parts.append(f"{'最优方案':<18s}")
        header_parts.append(f"{'自付跨度':>{col_w}s}")
        sections.append("  " + " ".join(header_parts))
        sections.append("  " + "-" * (10 + 6 + (col_w + 1) * len(policy_display_names) + 18 + col_w))

        for ps in report.patient_breakdown:
            row_parts = [f"{ps.patient_name:<10s} {ps.insurance_type:<6s}"]
            for pid in policy_ids_ordered:
                pm = ps.policy_metrics.get(pid)
                if pm:
                    if pid == baseline_pid:
                        row_parts.append(f"{money(pm.total_self):>{col_w}s}")
                    else:
                        row_parts.append(f"{sign_money(pm.self_vs_baseline_diff):>{col_w}s}")
                else:
                    row_parts.append(f"{'N/A':>{col_w}s}")
            best_short = ps.best_policy
            if len(best_short) > 16:
                best_short = best_short[:15] + "…"
            row_parts.append(f"{best_short:<18s}")
            row_parts.append(f"{money(ps.self_diff_range):>{col_w}s}")
            sections.append("  " + " ".join(row_parts))

        sections.append(_section_header("五、重点药品基金支出波动分析"))
        if report.high_volatility_drugs:
            drug_header = (
                f"  {'药品名称':<18s} {'患者数':>6s} {'基线基金':>14s} "
                f"{'最大增额':>14s} {'最小增额':>14s} {'波动标准差':>14s}"
            )
            sections.append(drug_header)
            sections.append("  " + "-" * 90)
            for drug in report.high_volatility_drugs:
                tags = []
                if drug.is_separate_pay:
                    tags.append("单独")
                if drug.is_non_insured:
                    tags.append("非医保")
                tag_str = "[" + ",".join(tags) + "]" if tags else ""
                line = (
                    f"  {drug.drug_name + tag_str:<18s} "
                    f"{drug.patient_count:>5d}人 "
                    f"{money(drug.baseline_fund):>14s} "
                    f"{sign_money(drug.max_fund_diff):>14s} "
                    f"{sign_money(drug.min_fund_diff):>14s} "
                    f"{money(drug.fund_volatility):>14s}"
                )
                sections.append(line)

            sections.append("")
            sections.append("  各药品在不同方案下的基金支出变化明细：")
            sections.append("")
            for drug in report.high_volatility_drugs:
                tags = []
                if drug.is_separate_pay:
                    tags.append("单独支付")
                if drug.is_non_insured:
                    tags.append("非医保")
                tag_str = " · " + "、".join(tags) if tags else ""
                sections.append(f"  ▌ {drug.drug_name}（{drug.drug_code}）{tag_str} · 患者{drug.patient_count}人 · 总量{drug.total_quantity}")
                for pid in report.policy_rankings:
                    pname = report.policy_metrics[pid].policy_name
                    diff = drug.policy_fund_diff.get(pid, 0.0)
                    bd = drug.policy_fund_breakdown.get(pid)
                    bd_str = ""
                    if bd:
                        pf, pa = bd.primary_factor()
                        if abs(pa) > 10:
                            bd_str = f"（{pf} {sign_money(pa)}）"
                    sections.append(f"    - {pname}: {sign_money(diff)} {bd_str}")
                sections.append("")
        else:
            sections.append("\n  未检测到基金波动较大的重点药品。")

        sections.append(_section_header("六、机构基金分流差异"))
        if report.institution_diversion_detail:
            inst_header = (
                f"  {'机构名称':<22s} {'等级':<6s} {'基线基金':>14s} "
                f"{'最大份额变动':>14s}"
            )
            sections.append(inst_header)
            sections.append("  " + "-" * 62)
            for inst in report.institution_diversion_detail:
                line = (
                    f"  {inst.institution_name:<22s} "
                    f"{inst.level:<6s} "
                    f"{money(inst.baseline_fund):>14s} "
                    f"{pct(inst.share_change_max):>14s}"
                )
                sections.append(line)

            sections.append("")
            sections.append("  各机构在不同方案下的基金份额变化：")
            sections.append("")
            for inst in report.institution_diversion_detail:
                sections.append(f"  ▌ {inst.institution_name}（{inst.level}）")
                base_share = inst.fund_share_baseline.get(baseline_pid, 0.0)
                sections.append(f"    - 基线份额：{pct(base_share)}")
                for pid in report.policy_rankings:
                    pname = report.policy_metrics[pid].policy_name
                    share_map = inst.policy_fund_share.get(pid, {})
                    share = share_map.get(inst.institution_id, 0.0)
                    diff = share - base_share
                    sign = "+" if diff >= 0 else ""
                    sections.append(f"    - {pname}: {pct(share)}（{sign}{pct(diff)}）")
                sections.append("")
        else:
            sections.append("\n  各方案下机构基金份额变化较小，未出现明显分流。")

        sections.append(_section_header("七、需要人工解释的重点人群"))
        if report.patients_needing_explanation:
            for i, ps in enumerate(report.patients_needing_explanation, 1):
                sections.append(f"\n  第{i}位：{ps.patient_name}（{ps.patient_id}）· {ps.insurance_type}")
                sections.append(f"    购药记录：{ps.record_count} 笔    基线自付：{money(ps.baseline_total_self)}    基线基金：{money(ps.baseline_total_fund)}")
                sections.append(f"    最优方案：{ps.best_policy}    最差方案：{ps.worst_policy}")
                sections.append(f"    各方案自付跨度：{money(ps.self_diff_range)}    各方案基金跨度：{money(ps.fund_diff_range)}")
                sections.append(f"    解释原因：{ps.explanation_reason}")
                if ps.refund_amount and abs(ps.refund_amount) > 0.01:
                    sections.append(f"    退费冲正：{sign_money(ps.refund_amount)}")
                if ps.non_insured_amount and abs(ps.non_insured_amount) > 0.01:
                    sections.append(f"    非医保剔除：{sign_money(ps.non_insured_amount)}")
                sections.append("    各方案明细与因素分解：")
                for pid in policy_ids_ordered:
                    pm = ps.policy_metrics.get(pid)
                    if pm:
                        if pid == baseline_pid:
                            sections.append(f"      - {pm.policy_name}: 自付 {money(pm.total_self)} / 基金 {money(pm.total_fund)}")
                        else:
                            bd = ps.policy_fund_breakdown.get(pid)
                            bd_str = ""
                            if bd and abs(bd.total) > 10:
                                pf, pa = bd.primary_factor()
                                bd_str = f"【{pf} {sign_money(pa)}】"
                            sections.append(
                                f"      - {pm.policy_name}: 自付变化 {sign_money(pm.self_vs_baseline_diff)}（降幅{pct(pm.self_reduction_rate)}）"
                                f" / 基金变化 {sign_money(pm.fund_vs_baseline_diff)} {bd_str}"
                            )
                            if bd and abs(bd.total) > 100:
                                sections.append(_format_fund_breakdown(bd, "        "))
                if ps.abnormal_fluctuation:
                    sections.append(f"    ⚠ 异常波动：{ps.fluctuation_reason}")
        else:
            sections.append("\n  未识别到需要重点解释的人群。")

        sections.append(_section_header("八、结论：哪版政策更稳？"))
        if report.policy_rankings:
            best_pid = report.policy_rankings[0]
            best_pm = report.policy_metrics[best_pid]
            sections.append(f"\n  【推荐方案】{best_pm.policy_name}")
            sections.append(f"    综合评分：{best_pm.overall_score:.2f} / 100  {MultiPolicyReportFormatter._stars(best_pm.overall_score)}")
            sections.append(f"    稳定性评分：{best_pm.stability_score:.0f} / 100（患者自付波动小、药品基金稳、机构分流弱）")
            sections.append(f"    基金风控评分：{best_pm.fund_risk_score:.0f} / 100（基金新增可控、离散度低、需解释人群少）")
            sections.append(f"    患者受益率：{pct(best_pm.beneficiary_rate)}，平均自付降幅：{pct(best_pm.avg_self_reduction)}")
            sections.append(f"    基金较基线新增：{sign_money(best_pm.total_fund_vs_baseline)}")

            if len(report.policy_rankings) >= 2:
                second_pid = report.policy_rankings[1]
                second_pm = report.policy_metrics[second_pid]
                gap = best_pm.overall_score - second_pm.overall_score
                sections.append(f"\n  与第二名【{second_pm.policy_name}】的差距：{gap:.2f} 分")

            sections.append("\n  各方案稳定性排序（从稳到不稳）：")
            stable_sorted = sorted(
                report.policy_rankings,
                key=lambda pid: report.policy_metrics[pid].stability_score,
                reverse=True,
            )
            for idx, pid in enumerate(stable_sorted, 1):
                pm = report.policy_metrics[pid]
                sections.append(f"    {idx}. {pm.policy_name}（稳定分 {pm.stability_score:.0f}）")

            sections.append("\n  各方案基金风险排序（风险从低到高）：")
            risk_sorted = sorted(
                report.policy_rankings,
                key=lambda pid: report.policy_metrics[pid].fund_risk_score,
                reverse=True,
            )
            for idx, pid in enumerate(risk_sorted, 1):
                pm = report.policy_metrics[pid]
                sections.append(f"    {idx}. {pm.policy_name}（风控分 {pm.fund_risk_score:.0f}，基金新增 {sign_money(pm.total_fund_vs_baseline)}）")
        else:
            sections.append("\n  无可对比方案。")

        sections.append("\n" + "=" * 80)
        sections.append("  报告结束")
        sections.append("=" * 80 + "\n")

        return "\n".join(sections)

    @staticmethod
    def format_summary(report: MultiPolicyFinalReport) -> str:
        lines = []
        lines.append("【医保政策多方案对比 - 执行摘要】")
        lines.append(f"  基线政策: {report.baseline_policy_name}")
        lines.append(f"  对比方案: {', '.join(report.comparison_policy_names)}")
        lines.append(f"  患者总数: {len(report.patient_breakdown)}")
        if report.policy_rankings:
            best_pid = report.policy_rankings[0]
            best_pm = report.policy_metrics[best_pid]
            lines.append(f"  ★ 推荐方案: {best_pm.policy_name}（综合 {best_pm.overall_score:.1f}，稳定 {best_pm.stability_score:.0f}，风控 {best_pm.fund_risk_score:.0f}）")
            lines.append(f"    - 受益率 {pct(best_pm.beneficiary_rate)} | 基金新增 {sign_money(best_pm.total_fund_vs_baseline)} | 平均自付降幅 {pct(best_pm.avg_self_reduction)}")
            if report.policy_fund_breakdown and best_pid in report.policy_fund_breakdown:
                bd = report.policy_fund_breakdown[best_pid]
                pf, pa = bd.primary_factor()
                lines.append(f"    - 基金变化主因: {pf} ({sign_money(pa)})")
                if abs(bd.refund_effect) > 100:
                    lines.append(f"    - 退费冲正影响: {sign_money(bd.refund_effect)}")
                if abs(bd.non_insured_effect) > 100:
                    lines.append(f"    - 非医保剔除影响: {sign_money(bd.non_insured_effect)}")
        lines.append(f"  需解释人群: {len(report.patients_needing_explanation)} 人")
        lines.append(f"  高波动药品: {len(report.high_volatility_drugs)} 种")
        lines.append(f"  机构分流明显: {len(report.institution_diversion_detail)} 家")
        return "\n".join(lines)
