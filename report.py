from models import FinalReport, PatientSummary, DrugSummary, DiseaseSummary, InstitutionSummary, InsuranceSummary


def money(n: float) -> str:
    return f"¥{n:,.2f}"


def pct(n: float) -> str:
    return f"{n * 100:.1f}%"


def sign_money(n: float) -> str:
    sign = "+" if n >= 0 else ""
    return f"{sign}¥{n:,.2f}"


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

        sections.append(_section_header("二、按参保类型汇总"))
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

        sections.append(_section_header("三、按病种汇总"))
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

        sections.append(_section_header("四、按机构汇总"))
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

        sections.append(_section_header("五、按药品汇总（按基金支出增加额排序）"))
        header = f"  {'药品名称':<20s} {'患者数':>6s} {'总量':>6s} {'旧基金':>14s} {'新基金':>14s} {'基金变化':>14s}"
        sections.append(header)
        sections.append("  " + "-" * 80)
        for drug in report.drug_breakdown:
            line = (
                f"  {drug.drug_name:<20s} "
                f"{drug.patient_count:>5d}人 "
                f"{drug.total_quantity:>5d} "
                f"{money(drug.old_total_fund):>14s} "
                f"{money(drug.new_total_fund):>14s} "
                f"{sign_money(drug.fund_diff):>14s}"
            )
            sections.append(line)

        sections.append(_section_header("六、TOP5 基金支出增加最多药品"))
        for i, drug in enumerate(report.top_fund_increase_drugs, 1):
            sections.append(f"\n  第{i}位：{drug.drug_name}（{drug.drug_code}）")
            sections.append(f"    涉及患者：{drug.patient_count} 人    总数量：{drug.total_quantity}")
            sections.append(f"    旧政策基金：{money(drug.old_total_fund)}    新政策基金：{money(drug.new_total_fund)}")
            sections.append(f"    基金变化：{sign_money(drug.fund_diff)}")

        sections.append(_section_header("七、TOP10 自付下降幅度最大的受益患者"))
        for i, p in enumerate(report.top_beneficiaries, 1):
            sections.append(f"\n  第{i}位：{p.patient_name}（{p.patient_id}）· {p.insurance_type}")
            sections.append(f"    旧自付：{money(p.old_total_self)} → 新自付：{money(p.new_total_self)}    自付减少：{sign_money(p.self_diff)}")
            sections.append(f"    旧基金：{money(p.old_total_fund)} → 新基金：{money(p.new_total_fund)}    基金增加：{sign_money(p.fund_diff)}")
            sections.append(f"    自付下降幅度：{pct(p.self_reduction_rate)}    购药记录：{p.record_count} 笔")

        sections.append(_section_header("八、异常波动案例"))
        if report.abnormal_cases:
            for p in report.abnormal_cases:
                sections.append(f"\n  患者：{p.patient_name}（{p.patient_id}）· {p.insurance_type}")
                sections.append(f"    波动原因：{p.fluctuation_reason}")
                sections.append(f"    旧自付：{money(p.old_total_self)} → 新自付：{money(p.new_total_self)}")
                sections.append(f"    旧基金：{money(p.old_total_fund)} → 新基金：{money(p.new_total_fund)}")
                sections.append(f"    基金变化：{sign_money(p.fund_diff)}    自付降幅：{pct(p.self_reduction_rate)}")
        else:
            sections.append("\n  未检测到异常波动案例。")

        sections.append(_section_header("九、政策落地后需重点解释的人群"))
        if report.key_population:
            for i, p in enumerate(report.key_population, 1):
                sections.append(f"\n  第{i}类：{p.patient_name}（{p.patient_id}）· {p.insurance_type}")
                sections.append(f"    解释原因：{p.explanation_reason}")
                sections.append(f"    旧自付：{money(p.old_total_self)} → 新自付：{money(p.new_total_self)}")
                sections.append(f"    旧基金：{money(p.old_total_fund)} → 新基金：{money(p.new_total_fund)}")
                sections.append(f"    是否受益：{'是' if p.is_beneficiary else '否'}    自付降幅：{pct(p.self_reduction_rate)}")
        else:
            sections.append("\n  未识别到需要重点解释的人群。")

        sections.append(_section_header("十、每位患者明细"))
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
        if report.top_fund_increase_drugs:
            top = report.top_fund_increase_drugs[0]
            lines.append(f"  基金增量最大药品: {top.drug_name} ({sign_money(top.fund_diff)})")
        if report.key_population:
            lines.append(f"  需重点解释人群: {len(report.key_population)} 人")
        if report.abnormal_cases:
            lines.append(f"  异常波动案例: {len(report.abnormal_cases)} 例")
        return "\n".join(lines)
