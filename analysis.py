from typing import Dict, List, Set
from collections import defaultdict
from datetime import datetime
import math

def money(n: float) -> str:
    return f"¥{n:,.2f}"


def sign_money(n: float) -> str:
    sign = "+" if n >= 0 else ""
    return f"{sign}¥{n:,.2f}"

from engine import ReimbursementEngine
from models import (
    Patient,
    PharmacyRecord,
    SingleCalculationResult,
    PatientSummary,
    DrugSummary,
    DiseaseSummary,
    InstitutionSummary,
    InsuranceSummary,
    FinalReport,
    DrugInfo,
    Institution,
    PatientPolicyMetric,
    MultiPolicyPatientSummary,
    MultiPolicyDrugSummary,
    MultiPolicyInstitutionSummary,
    PolicyVersionMetrics,
    MultiPolicyFinalReport,
    FundChangeBreakdown,
)


class AnalysisAggregator:
    def __init__(
        self,
        patients: Dict[str, Patient],
        records: List[PharmacyRecord],
        drugs: Dict[str, DrugInfo],
        institutions: Dict[str, Institution],
        disease_name_map: Dict[str, str],
    ):
        self.patients = patients
        self.records = records
        self.drugs = drugs
        self.institutions = institutions
        self.disease_name_map = disease_name_map

        self.records_by_patient: Dict[str, List[PharmacyRecord]] = defaultdict(list)
        for r in records:
            self.records_by_patient[r.patient_id].append(r)

        self.records_by_id: Dict[str, PharmacyRecord] = {}
        for r in records:
            self.records_by_id[r.record_id] = r

    def build_patient_summaries(
        self,
        old_results: Dict[str, Dict[str, SingleCalculationResult]],
        new_results: Dict[str, Dict[str, SingleCalculationResult]],
    ) -> List[PatientSummary]:
        summaries: List[PatientSummary] = []

        for pid, patient in self.patients.items():
            patient_records = self.records_by_patient.get(pid, [])
            valid_records = [r for r in patient_records if not r.is_refund]
            record_count = len(valid_records)

            if record_count == 0:
                continue

            old_patient_results = old_results.get(pid, {})
            new_patient_results = new_results.get(pid, {})

            old_total_self = 0.0
            old_total_fund = 0.0
            new_total_self = 0.0
            new_total_fund = 0.0

            fund_breakdown = FundChangeBreakdown()
            refund_amount = 0.0
            non_insured_amount = 0.0
            separate_pay_amount = 0.0
            limit_hit_count = 0
            detail_records = []

            for rec in patient_records:
                old_r = old_patient_results.get(rec.record_id)
                new_r = new_patient_results.get(rec.record_id)

                if old_r:
                    old_total_self += old_r.self_amount
                    old_total_fund += old_r.fund_amount
                if new_r:
                    new_total_self += new_r.self_amount
                    new_total_fund += new_r.fund_amount

                if old_r and new_r:
                    bd = ReimbursementEngine.calculate_factor_effects(
                        old_r, new_r, rec
                    )
                    fund_breakdown.rate_change_effect += bd.rate_change_effect
                    fund_breakdown.deductible_change_effect += bd.deductible_change_effect
                    fund_breakdown.limit_change_effect += bd.limit_change_effect
                    fund_breakdown.separate_pay_change_effect += bd.separate_pay_change_effect
                    fund_breakdown.refund_effect += bd.refund_effect
                    fund_breakdown.non_insured_effect += bd.non_insured_effect
                    fund_breakdown.other_effect += bd.other_effect

                    new_r.fund_breakdown = bd

                    if new_r.is_refund:
                        refund_amount += abs(new_r.fund_amount)
                    if new_r.is_non_insured:
                        non_insured_amount += new_r.non_insured_amount
                    if new_r.is_separate_pay:
                        separate_pay_amount += new_r.separate_pay_applied
                    if new_r.limit_hit:
                        limit_hit_count += 1

                    detail_records.append(new_r)

            self_diff = old_total_self - new_total_self
            fund_diff = new_total_fund - old_total_fund

            self_reduction_rate = 0.0
            if old_total_self > 0:
                self_reduction_rate = self_diff / old_total_self

            is_beneficiary = self_diff > 0.0

            abnormal_fluctuation = False
            fluctuation_reason_parts = []

            if old_total_fund > 0:
                fund_change_pct = fund_diff / old_total_fund
                if abs(fund_change_pct) > 0.5 and old_total_fund > 300:
                    abnormal_fluctuation = True
                    direction = "增幅" if fund_change_pct > 0 else "降幅"
                    base_msg = f"基金{direction}{abs(fund_change_pct):.0%}（超50%阈值）"
                    factor_parts = []
                    if abs(fund_breakdown.rate_change_effect) > 100:
                        factor_parts.append(f"政策比例调整{sign_money(fund_breakdown.rate_change_effect)}")
                    if abs(fund_breakdown.deductible_change_effect) > 100:
                        factor_parts.append(f"起付线调整{sign_money(fund_breakdown.deductible_change_effect)}")
                    if abs(fund_breakdown.limit_change_effect) > 100:
                        factor_parts.append(f"年度限额调整{sign_money(fund_breakdown.limit_change_effect)}")
                    if abs(fund_breakdown.separate_pay_change_effect) > 100:
                        factor_parts.append(f"单独支付政策{sign_money(fund_breakdown.separate_pay_change_effect)}")
                    if abs(fund_breakdown.refund_effect) > 100:
                        factor_parts.append(f"退费冲正{sign_money(fund_breakdown.refund_effect)}")
                    if abs(fund_breakdown.non_insured_effect) > 100:
                        factor_parts.append(f"非医保剔除{sign_money(fund_breakdown.non_insured_effect)}")
                    if factor_parts:
                        base_msg += "，主要来自：" + "、".join(factor_parts)
                    fluctuation_reason_parts.append(base_msg)

            if old_total_self > 0 and self_reduction_rate > 0.4:
                abnormal_fluctuation = True
                fluctuation_reason_parts.append(f"自付下降{self_reduction_rate:.0%}（超40%阈值）")

            if old_total_self > 20000:
                abnormal_fluctuation = True
                fluctuation_reason_parts.append(f"年度自付总额较高（{money(old_total_self)}）")

            if refund_amount > 500:
                abnormal_fluctuation = True
                fluctuation_reason_parts.append(f"存在大额退费（{money(refund_amount)}）")

            if non_insured_amount > 1000:
                fluctuation_reason_parts.append(f"含非医保药品自费（{money(non_insured_amount)}）")

            if limit_hit_count > 0:
                fluctuation_reason_parts.append(f"年度限额触达{limit_hit_count}次")

            fluctuation_reason = "；".join(fluctuation_reason_parts)

            key_explanation_needed = False
            explanation_reason_parts = []

            active_diseases = patient.get_active_diseases(
                max(r.transaction_date for r in patient_records)
            )
            has_special = any(d.special_outpatient for d in active_diseases)
            has_disease_but_unfiled_special = False
            for d in active_diseases:
                if d.disease_code in {"DIABETES", "HYPERTENSION", "CANCER", "KIDNEY_DIALYSIS"}:
                    if not d.special_outpatient:
                        has_disease_but_unfiled_special = True
                        break

            if has_special and not is_beneficiary:
                key_explanation_needed = True
                reason = "已备案门诊特殊病种但未受益"
                if abs(fund_breakdown.limit_change_effect) > 100 and fund_breakdown.limit_change_effect < 0:
                    reason += f"（可能受年度限额影响，限额调整影响{sign_money(fund_breakdown.limit_change_effect)}）"
                explanation_reason_parts.append(reason)

            if patient.insurance_type.value == "居民" and fund_diff < 0:
                key_explanation_needed = True
                reason = "居民医保基金支出反而下降"
                if abs(fund_breakdown.non_insured_effect) > 100:
                    reason += f"（含非医保药品{money(non_insured_amount)}）"
                if abs(fund_breakdown.refund_effect) > 100:
                    reason += f"（含退费冲正{money(refund_amount)}）"
                explanation_reason_parts.append(reason)

            if not has_special and old_total_self > 5000:
                key_explanation_needed = True
                explanation_reason_parts.append("年度自付超5千但未备案特殊病种（建议办理备案以提高报销）")

            if has_disease_but_unfiled_special:
                key_explanation_needed = True
                explanation_reason_parts.append("患有慢性病/重病但未备案门诊特殊病种（建议办理备案以提高报销）")

            if patient.insurance_type.value == "居民" and is_beneficiary and self_reduction_rate < 0.1:
                key_explanation_needed = True
                reason = "居民医保受益幅度较小，需解释政策差异"
                if separate_pay_amount > 0:
                    reason += f"（含单独支付药品{money(separate_pay_amount)}）"
                explanation_reason_parts.append(reason)

            if non_insured_amount > 2000:
                key_explanation_needed = True
                explanation_reason_parts.append(f"非医保药品自费较高（{money(non_insured_amount)}），建议优先选择医保目录内药品")

            explanation_reason = "；".join(explanation_reason_parts)

            summary = PatientSummary(
                patient_id=pid,
                patient_name=patient.name,
                insurance_type=patient.insurance_type.value,
                old_total_self=round(old_total_self, 2),
                old_total_fund=round(old_total_fund, 2),
                new_total_self=round(new_total_self, 2),
                new_total_fund=round(new_total_fund, 2),
                self_diff=round(self_diff, 2),
                fund_diff=round(fund_diff, 2),
                self_reduction_rate=round(self_reduction_rate, 4),
                record_count=record_count,
                is_beneficiary=is_beneficiary,
                abnormal_fluctuation=abnormal_fluctuation,
                fluctuation_reason=fluctuation_reason,
                key_explanation_needed=key_explanation_needed,
                explanation_reason=explanation_reason,
                fund_breakdown=fund_breakdown,
                refund_amount=round(refund_amount, 2),
                non_insured_amount=round(non_insured_amount, 2),
                separate_pay_amount=round(separate_pay_amount, 2),
                limit_hit_count=limit_hit_count,
                detail_records=detail_records,
            )
            summaries.append(summary)

        return summaries

    def build_drug_summaries(
        self,
        old_results: Dict[str, Dict[str, SingleCalculationResult]],
        new_results: Dict[str, Dict[str, SingleCalculationResult]],
        patient_summaries: List[PatientSummary],
    ) -> List[DrugSummary]:
        drug_map: Dict[str, DrugSummary] = {}
        drug_patients: Dict[str, Set[str]] = defaultdict(set)
        drug_qty: Dict[str, int] = defaultdict(int)

        for rec in self.records:
            drug = drug_map.get(rec.drug_code)
            if drug is None:
                drug_info = self.drugs.get(rec.drug_code)
                dname = drug_info.drug_name if drug_info else rec.drug_name
                drug = DrugSummary(
                    drug_code=rec.drug_code,
                    drug_name=dname,
                    is_separate_pay=drug_info.is_separate_pay if drug_info else False,
                    is_non_insured=not (drug_info.is_insured if drug_info else True),
                )
                drug_map[rec.drug_code] = drug

            if not rec.is_refund:
                drug_patients[rec.drug_code].add(rec.patient_id)
                drug_qty[rec.drug_code] += rec.quantity
            else:
                drug_qty[rec.drug_code] -= rec.quantity

            old_r = old_results.get(rec.patient_id, {}).get(rec.record_id)
            new_r = new_results.get(rec.patient_id, {}).get(rec.record_id)

            if old_r:
                drug.old_total_fund += old_r.fund_amount
                drug.old_total_self += old_r.self_amount
            if new_r:
                drug.new_total_fund += new_r.fund_amount
                drug.new_total_self += new_r.self_amount

            if old_r and new_r:
                bd = ReimbursementEngine.calculate_factor_effects(
                    old_r, new_r, rec
                )
                drug.fund_breakdown.rate_change_effect += bd.rate_change_effect
                drug.fund_breakdown.deductible_change_effect += bd.deductible_change_effect
                drug.fund_breakdown.limit_change_effect += bd.limit_change_effect
                drug.fund_breakdown.separate_pay_change_effect += bd.separate_pay_change_effect
                drug.fund_breakdown.refund_effect += bd.refund_effect
                drug.fund_breakdown.non_insured_effect += bd.non_insured_effect
                drug.fund_breakdown.other_effect += bd.other_effect

        for dcode, drug in drug_map.items():
            drug.patient_count = len(drug_patients.get(dcode, set()))
            drug.total_quantity = drug_qty.get(dcode, 0)
            drug.old_total_fund = round(drug.old_total_fund, 2)
            drug.new_total_fund = round(drug.new_total_fund, 2)
            drug.fund_diff = round(drug.new_total_fund - drug.old_total_fund, 2)
            drug.old_total_self = round(drug.old_total_self, 2)
            drug.new_total_self = round(drug.new_total_self, 2)

            drug.fund_breakdown.rate_change_effect = round(drug.fund_breakdown.rate_change_effect, 2)
            drug.fund_breakdown.deductible_change_effect = round(drug.fund_breakdown.deductible_change_effect, 2)
            drug.fund_breakdown.limit_change_effect = round(drug.fund_breakdown.limit_change_effect, 2)
            drug.fund_breakdown.separate_pay_change_effect = round(drug.fund_breakdown.separate_pay_change_effect, 2)
            drug.fund_breakdown.refund_effect = round(drug.fund_breakdown.refund_effect, 2)
            drug.fund_breakdown.non_insured_effect = round(drug.fund_breakdown.non_insured_effect, 2)
            drug.fund_breakdown.other_effect = round(drug.fund_breakdown.other_effect, 2)

            primary_factor, primary_amount = drug.fund_breakdown.primary_factor()
            drug.primary_driver = primary_factor
            drug.primary_driver_amount = round(primary_amount, 2)

        return sorted(drug_map.values(), key=lambda d: d.fund_diff, reverse=True)

    def build_disease_summaries(
        self,
        old_results: Dict[str, Dict[str, SingleCalculationResult]],
        new_results: Dict[str, Dict[str, SingleCalculationResult]],
    ) -> List[DiseaseSummary]:
        disease_map: Dict[str, DiseaseSummary] = {}
        disease_patients: Dict[str, Set[str]] = defaultdict(set)

        for rec in self.records:
            dcode = rec.disease_code
            if not dcode:
                continue

            disease = disease_map.get(dcode)
            if disease is None:
                dname = self.disease_name_map.get(dcode, dcode)
                disease = DiseaseSummary(
                    disease_code=dcode,
                    disease_name=dname,
                )
                disease_map[dcode] = disease

            if not rec.is_refund:
                disease_patients[dcode].add(rec.patient_id)

            old_r = old_results.get(rec.patient_id, {}).get(rec.record_id)
            new_r = new_results.get(rec.patient_id, {}).get(rec.record_id)

            if old_r:
                disease.old_total_fund += old_r.fund_amount
            if new_r:
                disease.new_total_fund += new_r.fund_amount

        for dcode, disease in disease_map.items():
            disease.patient_count = len(disease_patients.get(dcode, set()))
            disease.old_total_fund = round(disease.old_total_fund, 2)
            disease.new_total_fund = round(disease.new_total_fund, 2)
            disease.fund_diff = round(disease.new_total_fund - disease.old_total_fund, 2)

        return sorted(disease_map.values(), key=lambda d: d.fund_diff, reverse=True)

    def build_institution_summaries(
        self,
        old_results: Dict[str, Dict[str, SingleCalculationResult]],
        new_results: Dict[str, Dict[str, SingleCalculationResult]],
    ) -> List[InstitutionSummary]:
        inst_map: Dict[str, InstitutionSummary] = {}
        inst_patients: Dict[str, Set[str]] = defaultdict(set)
        inst_rec_count: Dict[str, int] = defaultdict(int)

        for rec in self.records:
            inst = inst_map.get(rec.institution_id)
            if inst is None:
                inst_info = self.institutions.get(rec.institution_id)
                iname = inst_info.institution_name if inst_info else rec.institution_id
                level = inst_info.level if inst_info else "secondary"
                inst = InstitutionSummary(
                    institution_id=rec.institution_id,
                    institution_name=iname,
                    level=level,
                )
                inst_map[rec.institution_id] = inst

            if not rec.is_refund:
                inst_patients[rec.institution_id].add(rec.patient_id)
                inst_rec_count[rec.institution_id] += 1

            old_r = old_results.get(rec.patient_id, {}).get(rec.record_id)
            new_r = new_results.get(rec.patient_id, {}).get(rec.record_id)

            if old_r:
                inst.old_total_fund += old_r.fund_amount
            if new_r:
                inst.new_total_fund += new_r.fund_amount

        level_map = {"primary": "一级", "secondary": "二级", "tertiary": "三级"}
        for iid, inst in inst_map.items():
            inst.patient_count = len(inst_patients.get(iid, set()))
            inst.record_count = inst_rec_count.get(iid, 0)
            inst.level = level_map.get(inst.level, inst.level)
            inst.old_total_fund = round(inst.old_total_fund, 2)
            inst.new_total_fund = round(inst.new_total_fund, 2)
            inst.fund_diff = round(inst.new_total_fund - inst.old_total_fund, 2)

        return sorted(inst_map.values(), key=lambda i: i.fund_diff, reverse=True)

    def build_insurance_summaries(
        self,
        patient_summaries: List[PatientSummary],
    ) -> List[InsuranceSummary]:
        ins_map: Dict[str, InsuranceSummary] = {}
        ins_total_old_self: Dict[str, float] = defaultdict(float)
        ins_total_new_self: Dict[str, float] = defaultdict(float)
        ins_total_old_total: Dict[str, float] = defaultdict(float)
        ins_total_new_total: Dict[str, float] = defaultdict(float)

        for ps in patient_summaries:
            ins = ins_map.get(ps.insurance_type)
            if ins is None:
                ins = InsuranceSummary(insurance_type=ps.insurance_type)
                ins_map[ps.insurance_type] = ins

            ins.patient_count += 1
            ins.old_total_fund += ps.old_total_fund
            ins.new_total_fund += ps.new_total_fund

            ins_total_old_self[ps.insurance_type] += ps.old_total_self
            ins_total_new_self[ps.insurance_type] += ps.new_total_self
            ins_total_old_total[ps.insurance_type] += ps.old_total_self + ps.old_total_fund
            ins_total_new_total[ps.insurance_type] += ps.new_total_self + ps.new_total_fund

        for itype, ins in ins_map.items():
            ins.fund_diff = round(ins.new_total_fund - ins.old_total_fund, 2)
            ins.old_total_fund = round(ins.old_total_fund, 2)
            ins.new_total_fund = round(ins.new_total_fund, 2)

            old_total = ins_total_old_total.get(itype, 0)
            new_total = ins_total_new_total.get(itype, 0)
            old_self = ins_total_old_self.get(itype, 0)
            new_self = ins_total_new_self.get(itype, 0)

            ins.old_avg_self_pct = round(old_self / old_total, 4) if old_total > 0 else 0.0
            ins.new_avg_self_pct = round(new_self / new_total, 4) if new_total > 0 else 0.0

        return sorted(ins_map.values(), key=lambda i: i.fund_diff, reverse=True)

    def build_final_report(
        self,
        old_results: Dict[str, Dict[str, SingleCalculationResult]],
        new_results: Dict[str, Dict[str, SingleCalculationResult]],
    ) -> FinalReport:
        patient_summaries = self.build_patient_summaries(old_results, new_results)
        drug_summaries = self.build_drug_summaries(
            old_results, new_results, patient_summaries
        )
        disease_summaries = self.build_disease_summaries(old_results, new_results)
        institution_summaries = self.build_institution_summaries(
            old_results, new_results
        )
        insurance_summaries = self.build_insurance_summaries(patient_summaries)

        total_patients = len(patient_summaries)
        beneficiary_count = sum(1 for p in patient_summaries if p.is_beneficiary)
        beneficiary_rate = round(beneficiary_count / total_patients, 4) if total_patients > 0 else 0.0

        total_fund_increase = sum(p.fund_diff for p in patient_summaries)
        total_old_self = sum(p.old_total_self for p in patient_summaries)
        total_self_diff = sum(p.self_diff for p in patient_summaries)
        avg_self_reduction = round(total_self_diff / total_old_self, 4) if total_old_self > 0 else 0.0

        total_fund_breakdown = FundChangeBreakdown()
        for p in patient_summaries:
            total_fund_breakdown.rate_change_effect += p.fund_breakdown.rate_change_effect
            total_fund_breakdown.deductible_change_effect += p.fund_breakdown.deductible_change_effect
            total_fund_breakdown.limit_change_effect += p.fund_breakdown.limit_change_effect
            total_fund_breakdown.separate_pay_change_effect += p.fund_breakdown.separate_pay_change_effect
            total_fund_breakdown.refund_effect += p.fund_breakdown.refund_effect
            total_fund_breakdown.non_insured_effect += p.fund_breakdown.non_insured_effect
            total_fund_breakdown.other_effect += p.fund_breakdown.other_effect

        total_fund_breakdown.rate_change_effect = round(total_fund_breakdown.rate_change_effect, 2)
        total_fund_breakdown.deductible_change_effect = round(total_fund_breakdown.deductible_change_effect, 2)
        total_fund_breakdown.limit_change_effect = round(total_fund_breakdown.limit_change_effect, 2)
        total_fund_breakdown.separate_pay_change_effect = round(total_fund_breakdown.separate_pay_change_effect, 2)
        total_fund_breakdown.refund_effect = round(total_fund_breakdown.refund_effect, 2)
        total_fund_breakdown.non_insured_effect = round(total_fund_breakdown.non_insured_effect, 2)
        total_fund_breakdown.other_effect = round(total_fund_breakdown.other_effect, 2)

        abnormal_cases = [p for p in patient_summaries if p.abnormal_fluctuation]
        key_population = [p for p in patient_summaries if p.key_explanation_needed]

        top_beneficiaries = sorted(
            [p for p in patient_summaries if p.is_beneficiary],
            key=lambda p: p.self_reduction_rate,
            reverse=True,
        )[:10]

        top_fund_increase_drugs = drug_summaries[:5]

        report = FinalReport(
            total_patients=total_patients,
            beneficiary_count=beneficiary_count,
            beneficiary_rate=round(beneficiary_rate, 4),
            total_fund_increase=round(total_fund_increase, 2),
            avg_self_reduction=round(avg_self_reduction, 4),
            abnormal_cases=sorted(abnormal_cases, key=lambda p: abs(p.fund_diff), reverse=True),
            key_population=sorted(key_population, key=lambda p: p.old_total_self, reverse=True),
            drug_breakdown=drug_summaries,
            disease_breakdown=disease_summaries,
            institution_breakdown=institution_summaries,
            insurance_breakdown=insurance_summaries,
            top_beneficiaries=top_beneficiaries,
            top_fund_increase_drugs=top_fund_increase_drugs,
            patient_breakdown=sorted(patient_summaries, key=lambda p: p.patient_id),
            calculation_timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            total_fund_breakdown=total_fund_breakdown,
        )

        return report


class MultiPolicyAnalysisAggregator:
    def __init__(
        self,
        patients: Dict[str, Patient],
        records: List[PharmacyRecord],
        drugs: Dict[str, DrugInfo],
        institutions: Dict[str, Institution],
        disease_name_map: Dict[str, str],
        policy_id_to_name: Dict[str, str],
        baseline_policy_id: str,
    ):
        self.patients = patients
        self.records = records
        self.drugs = drugs
        self.institutions = institutions
        self.disease_name_map = disease_name_map
        self.policy_id_to_name = policy_id_to_name
        self.baseline_policy_id = baseline_policy_id
        self.comparison_policy_ids = [
            pid for pid in policy_id_to_name.keys() if pid != baseline_policy_id
        ]

        self.records_by_patient: Dict[str, List[PharmacyRecord]] = defaultdict(list)
        for r in records:
            self.records_by_patient[r.patient_id].append(r)

    def _calc_std(self, values: List[float]) -> float:
        if len(values) < 2:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        return math.sqrt(variance)

    def build_patient_summaries(
        self,
        all_results: Dict[str, Dict[str, Dict[str, SingleCalculationResult]]],
    ) -> List[MultiPolicyPatientSummary]:
        summaries: List[MultiPolicyPatientSummary] = []

        baseline_results = all_results[self.baseline_policy_id]

        for pid, patient in self.patients.items():
            patient_records = self.records_by_patient.get(pid, [])
            valid_records = [r for r in patient_records if not r.is_refund]
            record_count = len(valid_records)
            if record_count == 0:
                continue

            baseline_p_results = baseline_results.get(pid, {})
            baseline_total_self = 0.0
            baseline_total_fund = 0.0
            refund_amount = 0.0
            non_insured_amount = 0.0
            for rec in patient_records:
                br = baseline_p_results.get(rec.record_id)
                if br:
                    baseline_total_self += br.self_amount
                    baseline_total_fund += br.fund_amount
                    if br.is_refund:
                        refund_amount += abs(br.fund_amount)
                    if br.is_non_insured:
                        non_insured_amount += br.non_insured_amount

            policy_metrics: Dict[str, PatientPolicyMetric] = {}
            policy_fund_breakdown: Dict[str, FundChangeBreakdown] = {}

            for policy_id in self.policy_id_to_name.keys():
                pname = self.policy_id_to_name[policy_id]
                policy_results = all_results.get(policy_id, {})
                p_p_results = policy_results.get(pid, {})
                total_self = 0.0
                total_fund = 0.0

                bd = FundChangeBreakdown()
                for rec in patient_records:
                    r = p_p_results.get(rec.record_id)
                    br = baseline_p_results.get(rec.record_id)
                    if r:
                        total_self += r.self_amount
                        total_fund += r.fund_amount
                    if r and br and policy_id != self.baseline_policy_id:
                        rec_bd = ReimbursementEngine.calculate_factor_effects(
                            br, r, rec
                        )
                        bd.rate_change_effect += rec_bd.rate_change_effect
                        bd.deductible_change_effect += rec_bd.deductible_change_effect
                        bd.limit_change_effect += rec_bd.limit_change_effect
                        bd.separate_pay_change_effect += rec_bd.separate_pay_change_effect
                        bd.refund_effect += rec_bd.refund_effect
                        bd.non_insured_effect += rec_bd.non_insured_effect
                        bd.other_effect += rec_bd.other_effect

                self_diff = baseline_total_self - total_self
                fund_diff = total_fund - baseline_total_fund
                self_reduction_rate = 0.0
                if baseline_total_self > 0:
                    self_reduction_rate = self_diff / baseline_total_self
                is_beneficiary = self_diff > 0.0
                policy_metrics[policy_id] = PatientPolicyMetric(
                    policy_name=pname,
                    total_self=round(total_self, 2),
                    total_fund=round(total_fund, 2),
                    self_vs_baseline_diff=round(self_diff, 2),
                    fund_vs_baseline_diff=round(fund_diff, 2),
                    self_reduction_rate=round(self_reduction_rate, 4),
                    is_beneficiary=is_beneficiary,
                )
                if policy_id != self.baseline_policy_id:
                    policy_fund_breakdown[policy_id] = FundChangeBreakdown(
                        rate_change_effect=round(bd.rate_change_effect, 2),
                        deductible_change_effect=round(bd.deductible_change_effect, 2),
                        limit_change_effect=round(bd.limit_change_effect, 2),
                        separate_pay_change_effect=round(bd.separate_pay_change_effect, 2),
                        refund_effect=round(bd.refund_effect, 2),
                        non_insured_effect=round(bd.non_insured_effect, 2),
                        other_effect=round(bd.other_effect, 2),
                    )

            comp_metrics = [
                (pid_m, m) for pid_m, m in policy_metrics.items()
                if pid_m != self.baseline_policy_id
            ]
            if comp_metrics:
                best = max(comp_metrics, key=lambda item: item[1].self_vs_baseline_diff)
                worst = min(comp_metrics, key=lambda item: item[1].self_vs_baseline_diff)
                best_policy = best[1].policy_name
                worst_policy = worst[1].policy_name
                self_diffs = [m.self_vs_baseline_diff for _, m in comp_metrics]
                fund_diffs = [m.fund_vs_baseline_diff for _, m in comp_metrics]
                self_diff_range = round(max(self_diffs) - min(self_diffs), 2)
                fund_diff_range = round(max(fund_diffs) - min(fund_diffs), 2)
            else:
                best_policy = ""
                worst_policy = ""
                self_diff_range = 0.0
                fund_diff_range = 0.0

            abnormal_fluctuation = False
            fluctuation_reason_parts = []
            if baseline_total_fund > 300:
                for pid_m, m in comp_metrics:
                    if baseline_total_fund > 0:
                        pct_change = m.fund_vs_baseline_diff / baseline_total_fund
                        if abs(pct_change) > 0.5:
                            abnormal_fluctuation = True
                            direction = "增幅" if pct_change > 0 else "降幅"
                            msg = f"{m.policy_name}基金{direction}{abs(pct_change):.0%}"
                            bd = policy_fund_breakdown.get(pid_m)
                            if bd:
                                factor_parts = []
                                if abs(bd.rate_change_effect) > 100:
                                    factor_parts.append(f"比例{sign_money(bd.rate_change_effect)}")
                                if abs(bd.deductible_change_effect) > 100:
                                    factor_parts.append(f"起付线{sign_money(bd.deductible_change_effect)}")
                                if abs(bd.limit_change_effect) > 100:
                                    factor_parts.append(f"限额{sign_money(bd.limit_change_effect)}")
                                if abs(bd.separate_pay_change_effect) > 100:
                                    factor_parts.append(f"单独支付{sign_money(bd.separate_pay_change_effect)}")
                                if abs(bd.refund_effect) > 100:
                                    factor_parts.append(f"退费{sign_money(bd.refund_effect)}")
                                if abs(bd.non_insured_effect) > 100:
                                    factor_parts.append(f"非医保{sign_money(bd.non_insured_effect)}")
                                if factor_parts:
                                    msg += "（" + "、".join(factor_parts) + "）"
                            if fluctuation_reason_parts:
                                fluctuation_reason_parts.append("；")
                            fluctuation_reason_parts.append(msg)

            if baseline_total_self > 0:
                for pid_m, m in comp_metrics:
                    if m.self_reduction_rate > 0.4:
                        abnormal_fluctuation = True
                        msg = f"{m.policy_name}自付下降{m.self_reduction_rate:.0%}"
                        if fluctuation_reason_parts:
                            fluctuation_reason_parts.append("；")
                        fluctuation_reason_parts.append(msg)

            if self_diff_range > 2000:
                abnormal_fluctuation = True
                msg = f"各方案自付差异跨度大({money(self_diff_range)})"
                if fluctuation_reason_parts:
                    fluctuation_reason_parts.append("；")
                fluctuation_reason_parts.append(msg)

            if refund_amount > 500:
                abnormal_fluctuation = True
                msg = f"存在大额退费（{money(refund_amount)}）"
                if fluctuation_reason_parts:
                    fluctuation_reason_parts.append("；")
                fluctuation_reason_parts.append(msg)

            if non_insured_amount > 1000:
                msg = f"含非医保药品自费（{money(non_insured_amount)}）"
                if fluctuation_reason_parts:
                    fluctuation_reason_parts.append("；")
                fluctuation_reason_parts.append(msg)

            fluctuation_reason = "".join(fluctuation_reason_parts)

            key_explanation_needed = False
            explanation_reason_parts = []
            active_diseases = patient.get_active_diseases(
                max(r.transaction_date for r in patient_records)
            )
            has_special = any(d.special_outpatient for d in active_diseases)
            has_disease_but_unfiled = False
            for d in active_diseases:
                if d.disease_code in {"DIABETES", "HYPERTENSION", "CANCER", "KIDNEY_DIALYSIS"}:
                    if not d.special_outpatient:
                        has_disease_but_unfiled = True
                        break

            non_baseline_beneficiary = any(m.is_beneficiary for _, m in comp_metrics)
            if has_special and not non_baseline_beneficiary:
                key_explanation_needed = True
                reason = "已备案门诊特殊病种但在所有备选方案中均未明显受益"
                for pid_m, bd in policy_fund_breakdown.items():
                    if abs(bd.limit_change_effect) > 100 and bd.limit_change_effect < 0:
                        reason += f"（{self.policy_id_to_name[pid_m]}限额调整影响{sign_money(bd.limit_change_effect)}）"
                        break
                explanation_reason_parts.append(reason)

            if patient.insurance_type.value == "居民":
                for pid_m, m in comp_metrics:
                    if m.fund_vs_baseline_diff < -100:
                        key_explanation_needed = True
                        reason = f"{m.policy_name}下居民医保基金支出反而下降"
                        bd = policy_fund_breakdown.get(pid_m)
                        if bd:
                            sub_parts = []
                            if abs(bd.non_insured_effect) > 100:
                                sub_parts.append(f"非医保{money(non_insured_amount)}")
                            if abs(bd.refund_effect) > 100:
                                sub_parts.append(f"退费{money(refund_amount)}")
                            if sub_parts:
                                reason += "（含" + "、".join(sub_parts) + "）"
                        if explanation_reason_parts:
                            explanation_reason_parts.append("；")
                        explanation_reason_parts.append(reason)
                        break

            if not has_special and baseline_total_self > 5000:
                key_explanation_needed = True
                if explanation_reason_parts:
                    explanation_reason_parts.append("；")
                explanation_reason_parts.append("年度自付超5千但未备案特殊病种（建议办理备案）")

            if has_disease_but_unfiled:
                key_explanation_needed = True
                if explanation_reason_parts:
                    explanation_reason_parts.append("；")
                explanation_reason_parts.append("患有慢性病/重病但未备案门诊特殊病种")

            if baseline_total_self > 10000:
                key_explanation_needed = True
                if explanation_reason_parts:
                    explanation_reason_parts.append("；")
                explanation_reason_parts.append(f"年度自付总额较高({money(baseline_total_self)})，需重点关注")

            if self_diff_range > 3000:
                key_explanation_needed = True
                if explanation_reason_parts:
                    explanation_reason_parts.append("；")
                explanation_reason_parts.append("不同政策方案下自付差异悬殊，需解释方案差异")

            if non_insured_amount > 2000:
                key_explanation_needed = True
                if explanation_reason_parts:
                    explanation_reason_parts.append("；")
                explanation_reason_parts.append(f"非医保药品自费较高（{money(non_insured_amount)}），建议优先选择医保目录内药品")

            explanation_reason = "".join(explanation_reason_parts)

            summary = MultiPolicyPatientSummary(
                patient_id=pid,
                patient_name=patient.name,
                insurance_type=patient.insurance_type.value,
                record_count=record_count,
                baseline_total_self=round(baseline_total_self, 2),
                baseline_total_fund=round(baseline_total_fund, 2),
                policy_metrics=policy_metrics,
                best_policy=best_policy,
                worst_policy=worst_policy,
                self_diff_range=self_diff_range,
                fund_diff_range=fund_diff_range,
                abnormal_fluctuation=abnormal_fluctuation,
                fluctuation_reason=fluctuation_reason,
                key_explanation_needed=key_explanation_needed,
                explanation_reason=explanation_reason,
                policy_fund_breakdown=policy_fund_breakdown,
                refund_amount=round(refund_amount, 2),
                non_insured_amount=round(non_insured_amount, 2),
            )
            summaries.append(summary)

        return summaries

    def build_drug_summaries(
        self,
        all_results: Dict[str, Dict[str, Dict[str, SingleCalculationResult]]],
    ) -> List[MultiPolicyDrugSummary]:
        drug_map: Dict[str, MultiPolicyDrugSummary] = {}
        drug_patients: Dict[str, Set[str]] = defaultdict(set)
        drug_qty: Dict[str, int] = defaultdict(int)

        baseline_results = all_results[self.baseline_policy_id]

        for rec in self.records:
            drug = drug_map.get(rec.drug_code)
            if drug is None:
                drug_info = self.drugs.get(rec.drug_code)
                dname = drug_info.drug_name if drug_info else rec.drug_name
                drug = MultiPolicyDrugSummary(
                    drug_code=rec.drug_code,
                    drug_name=dname,
                    is_separate_pay=drug_info.is_separate_pay if drug_info else False,
                    is_non_insured=not (drug_info.is_insured if drug_info else True),
                )
                drug_map[rec.drug_code] = drug

            if not rec.is_refund:
                drug_patients[rec.drug_code].add(rec.patient_id)
                drug_qty[rec.drug_code] += rec.quantity
            else:
                drug_qty[rec.drug_code] -= rec.quantity

            br = baseline_results.get(rec.patient_id, {}).get(rec.record_id)
            if br:
                drug.baseline_fund += br.fund_amount

            for policy_id in self.comparison_policy_ids:
                p_results = all_results.get(policy_id, {})
                r = p_results.get(rec.patient_id, {}).get(rec.record_id)
                if r:
                    drug.policy_fund[policy_id] = drug.policy_fund.get(policy_id, 0.0) + r.fund_amount

                if br and r:
                    rec_bd = ReimbursementEngine.calculate_factor_effects(br, r, rec)
                    if policy_id not in drug.policy_fund_breakdown:
                        drug.policy_fund_breakdown[policy_id] = FundChangeBreakdown()
                    bd = drug.policy_fund_breakdown[policy_id]
                    bd.rate_change_effect += rec_bd.rate_change_effect
                    bd.deductible_change_effect += rec_bd.deductible_change_effect
                    bd.limit_change_effect += rec_bd.limit_change_effect
                    bd.separate_pay_change_effect += rec_bd.separate_pay_change_effect
                    bd.refund_effect += rec_bd.refund_effect
                    bd.non_insured_effect += rec_bd.non_insured_effect
                    bd.other_effect += rec_bd.other_effect

        for dcode, drug in drug_map.items():
            drug.patient_count = len(drug_patients.get(dcode, set()))
            drug.total_quantity = drug_qty.get(dcode, 0)
            drug.baseline_fund = round(drug.baseline_fund, 2)
            for pid in self.comparison_policy_ids:
                pf = round(drug.policy_fund.get(pid, 0.0), 2)
                drug.policy_fund[pid] = pf
                drug.policy_fund_diff[pid] = round(pf - drug.baseline_fund, 2)
                if pid in drug.policy_fund_breakdown:
                    bd = drug.policy_fund_breakdown[pid]
                    bd.rate_change_effect = round(bd.rate_change_effect, 2)
                    bd.deductible_change_effect = round(bd.deductible_change_effect, 2)
                    bd.limit_change_effect = round(bd.limit_change_effect, 2)
                    bd.separate_pay_change_effect = round(bd.separate_pay_change_effect, 2)
                    bd.refund_effect = round(bd.refund_effect, 2)
                    bd.non_insured_effect = round(bd.non_insured_effect, 2)
                    bd.other_effect = round(bd.other_effect, 2)
            diffs = list(drug.policy_fund_diff.values())
            if diffs:
                drug.max_fund_diff = round(max(diffs), 2)
                drug.min_fund_diff = round(min(diffs), 2)
                drug.fund_volatility = round(self._calc_std(diffs), 2)

        return sorted(
            drug_map.values(),
            key=lambda d: d.fund_volatility,
            reverse=True,
        )

    def build_institution_summaries(
        self,
        all_results: Dict[str, Dict[str, Dict[str, SingleCalculationResult]]],
    ) -> List[MultiPolicyInstitutionSummary]:
        inst_map: Dict[str, MultiPolicyInstitutionSummary] = {}
        inst_patients: Dict[str, Set[str]] = defaultdict(set)
        inst_rec_count: Dict[str, int] = defaultdict(int)

        baseline_results = all_results[self.baseline_policy_id]

        total_baseline_fund = 0.0
        total_policy_fund: Dict[str, float] = defaultdict(float)

        for rec in self.records:
            inst = inst_map.get(rec.institution_id)
            if inst is None:
                inst_info = self.institutions.get(rec.institution_id)
                iname = inst_info.institution_name if inst_info else rec.institution_id
                level = inst_info.level if inst_info else "secondary"
                inst = MultiPolicyInstitutionSummary(
                    institution_id=rec.institution_id,
                    institution_name=iname,
                    level=level,
                )
                inst_map[rec.institution_id] = inst

            if not rec.is_refund:
                inst_patients[rec.institution_id].add(rec.patient_id)
                inst_rec_count[rec.institution_id] += 1

            br = baseline_results.get(rec.patient_id, {}).get(rec.record_id)
            if br:
                inst.baseline_fund += br.fund_amount
                total_baseline_fund += br.fund_amount

            for policy_id in self.comparison_policy_ids:
                p_results = all_results.get(policy_id, {})
                r = p_results.get(rec.patient_id, {}).get(rec.record_id)
                if r:
                    inst.policy_fund[policy_id] = inst.policy_fund.get(policy_id, 0.0) + r.fund_amount
                    total_policy_fund[policy_id] += r.fund_amount

        level_map = {"primary": "一级", "secondary": "二级", "tertiary": "三级"}

        for iid, inst in inst_map.items():
            inst.patient_count = len(inst_patients.get(iid, set()))
            inst.record_count = inst_rec_count.get(iid, 0)
            inst.level = level_map.get(inst.level, inst.level)
            inst.baseline_fund = round(inst.baseline_fund, 2)

            if total_baseline_fund > 0:
                inst.fund_share_baseline[self.baseline_policy_id] = round(
                    inst.baseline_fund / total_baseline_fund, 4
                )

            share_changes = []
            for pid in self.comparison_policy_ids:
                pf = round(inst.policy_fund.get(pid, 0.0), 2)
                inst.policy_fund[pid] = pf
                inst.policy_fund_diff[pid] = round(pf - inst.baseline_fund, 2)
                tpf = total_policy_fund.get(pid, 0.0)
                if tpf > 0:
                    share = round(pf / tpf, 4)
                    inst.policy_fund_share[pid] = {iid: share}
                    base_share = inst.fund_share_baseline.get(self.baseline_policy_id, 0.0)
                    change = abs(share - base_share)
                    share_changes.append(change)

            if share_changes:
                inst.share_change_max = round(max(share_changes), 4)

        return sorted(
            inst_map.values(),
            key=lambda i: i.share_change_max,
            reverse=True,
        )

    def build_policy_metrics(
        self,
        patient_summaries: List[MultiPolicyPatientSummary],
        drug_summaries: List[MultiPolicyDrugSummary],
        institution_summaries: List[MultiPolicyInstitutionSummary],
    ) -> Dict[str, PolicyVersionMetrics]:
        metrics_map: Dict[str, PolicyVersionMetrics] = {}

        for policy_id in self.policy_id_to_name.keys():
            pname = self.policy_id_to_name[policy_id]
            if policy_id == self.baseline_policy_id:
                metrics_map[policy_id] = PolicyVersionMetrics(
                    policy_name=pname,
                    policy_id=policy_id,
                    total_patients=len(patient_summaries),
                )
                continue

            self_reductions = []
            fund_increases = []
            beneficiary_count = 0

            for ps in patient_summaries:
                pm = ps.policy_metrics.get(policy_id)
                if pm:
                    self_reductions.append(pm.self_reduction_rate)
                    fund_increases.append(pm.fund_vs_baseline_diff)
                    if pm.is_beneficiary:
                        beneficiary_count += 1

            total_fund_vs_baseline = round(sum(fund_increases), 2)
            avg_self_reduction = round(
                sum(self_reductions) / len(self_reductions), 4
            ) if self_reductions else 0.0
            self_reduction_std = round(self._calc_std(self_reductions), 4)
            fund_increase_std = round(self._calc_std(fund_increases), 2)

            abnormal_count = sum(
                1 for ps in patient_summaries if ps.abnormal_fluctuation
            )
            key_pop_count = sum(
                1 for ps in patient_summaries if ps.key_explanation_needed
            )

            high_cost_drugs = [
                d for d in drug_summaries if d.baseline_fund > 5000
            ]
            if high_cost_drugs:
                drug_vols = [
                    d.fund_volatility / max(abs(d.baseline_fund), 1)
                    for d in high_cost_drugs
                ]
                high_cost_drug_volatility = round(
                    sum(drug_vols) / len(drug_vols), 4
                )
            else:
                high_cost_drug_volatility = 0.0

            diversion_index = round(
                sum(i.share_change_max for i in institution_summaries), 4
            )

            stability_score = 0.0
            if self_reduction_std <= 0.05:
                stability_score += 30
            elif self_reduction_std <= 0.1:
                stability_score += 20
            elif self_reduction_std <= 0.2:
                stability_score += 10

            if high_cost_drug_volatility <= 0.05:
                stability_score += 25
            elif high_cost_drug_volatility <= 0.1:
                stability_score += 15
            elif high_cost_drug_volatility <= 0.2:
                stability_score += 5

            if diversion_index <= 0.05:
                stability_score += 25
            elif diversion_index <= 0.1:
                stability_score += 15
            elif diversion_index <= 0.2:
                stability_score += 5

            if abnormal_count <= len(patient_summaries) * 0.05:
                stability_score += 20
            elif abnormal_count <= len(patient_summaries) * 0.1:
                stability_score += 10

            fund_risk_score = 0.0
            if total_fund_vs_baseline > 0:
                total_baseline_fund = sum(ps.baseline_total_fund for ps in patient_summaries)
                if total_baseline_fund > 0:
                    growth_rate = total_fund_vs_baseline / total_baseline_fund
                    if growth_rate <= 0.05:
                        fund_risk_score += 35
                    elif growth_rate <= 0.1:
                        fund_risk_score += 25
                    elif growth_rate <= 0.2:
                        fund_risk_score += 15
                    else:
                        fund_risk_score += 5

            if fund_increase_std <= 500:
                fund_risk_score += 35
            elif fund_increase_std <= 1500:
                fund_risk_score += 25
            elif fund_increase_std <= 3000:
                fund_risk_score += 15

            if key_pop_count <= len(patient_summaries) * 0.1:
                fund_risk_score += 30
            elif key_pop_count <= len(patient_summaries) * 0.2:
                fund_risk_score += 20

            stability_score = min(stability_score, 100)
            fund_risk_score = min(fund_risk_score, 100)
            overall_score = round(stability_score * 0.5 + fund_risk_score * 0.5, 2)
            beneficiary_rate = round(
                beneficiary_count / len(patient_summaries), 4
            ) if patient_summaries else 0.0

            metrics_map[policy_id] = PolicyVersionMetrics(
                policy_name=pname,
                policy_id=policy_id,
                total_patients=len(patient_summaries),
                beneficiary_count=beneficiary_count,
                beneficiary_rate=beneficiary_rate,
                total_fund_vs_baseline=total_fund_vs_baseline,
                avg_self_reduction=avg_self_reduction,
                self_reduction_std=self_reduction_std,
                fund_increase_std=fund_increase_std,
                abnormal_case_count=abnormal_count,
                key_population_count=key_pop_count,
                high_cost_drug_volatility=high_cost_drug_volatility,
                institution_diversion_index=diversion_index,
                stability_score=stability_score,
                fund_risk_score=fund_risk_score,
                overall_score=overall_score,
            )

        return metrics_map

    def build_final_report(
        self,
        all_results: Dict[str, Dict[str, Dict[str, SingleCalculationResult]]],
    ) -> MultiPolicyFinalReport:
        patient_summaries = self.build_patient_summaries(all_results)
        drug_summaries = self.build_drug_summaries(all_results)
        institution_summaries = self.build_institution_summaries(all_results)
        policy_metrics = self.build_policy_metrics(
            patient_summaries, drug_summaries, institution_summaries
        )

        comparison_ids = [
            pid for pid in self.policy_id_to_name.keys()
            if pid != self.baseline_policy_id
        ]
        policy_rankings = sorted(
            comparison_ids,
            key=lambda pid: policy_metrics[pid].overall_score,
            reverse=True,
        )

        self_pay_change_matrix: Dict[str, Dict[str, float]] = {}
        for ps in patient_summaries:
            row: Dict[str, float] = {}
            for pid in self.policy_id_to_name.keys():
                pm = ps.policy_metrics.get(pid)
                if pm:
                    row[pid] = pm.self_vs_baseline_diff
            self_pay_change_matrix[ps.patient_id] = row

        policy_fund_breakdown: Dict[str, FundChangeBreakdown] = {}
        for policy_id in comparison_ids:
            total_bd = FundChangeBreakdown()
            for ps in patient_summaries:
                bd = ps.policy_fund_breakdown.get(policy_id)
                if bd:
                    total_bd.rate_change_effect += bd.rate_change_effect
                    total_bd.deductible_change_effect += bd.deductible_change_effect
                    total_bd.limit_change_effect += bd.limit_change_effect
                    total_bd.separate_pay_change_effect += bd.separate_pay_change_effect
                    total_bd.refund_effect += bd.refund_effect
                    total_bd.non_insured_effect += bd.non_insured_effect
                    total_bd.other_effect += bd.other_effect
            total_bd.rate_change_effect = round(total_bd.rate_change_effect, 2)
            total_bd.deductible_change_effect = round(total_bd.deductible_change_effect, 2)
            total_bd.limit_change_effect = round(total_bd.limit_change_effect, 2)
            total_bd.separate_pay_change_effect = round(total_bd.separate_pay_change_effect, 2)
            total_bd.refund_effect = round(total_bd.refund_effect, 2)
            total_bd.non_insured_effect = round(total_bd.non_insured_effect, 2)
            total_bd.other_effect = round(total_bd.other_effect, 2)
            policy_fund_breakdown[policy_id] = total_bd

        report = MultiPolicyFinalReport(
            baseline_policy_name=self.policy_id_to_name[self.baseline_policy_id],
            comparison_policy_names=[
                self.policy_id_to_name[pid] for pid in comparison_ids
            ],
            policy_metrics=policy_metrics,
            policy_rankings=policy_rankings,
            patient_breakdown=sorted(patient_summaries, key=lambda p: p.patient_id),
            drug_breakdown=drug_summaries,
            institution_breakdown=institution_summaries,
            patients_needing_explanation=sorted(
                [p for p in patient_summaries if p.key_explanation_needed],
                key=lambda p: p.baseline_total_self,
                reverse=True,
            ),
            high_volatility_drugs=[
                d for d in drug_summaries if d.fund_volatility > 100
            ][:10],
            institution_diversion_detail=[
                i for i in institution_summaries if i.share_change_max > 0.01
            ][:10],
            self_pay_change_matrix=self_pay_change_matrix,
            calculation_timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            policy_fund_breakdown=policy_fund_breakdown,
        )

        return report
