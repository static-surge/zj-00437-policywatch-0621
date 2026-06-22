from typing import Dict, List, Set
from collections import defaultdict
from datetime import datetime

def money(n: float) -> str:
    return f"¥{n:,.2f}"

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

            for rec in patient_records:
                old_r = old_patient_results.get(rec.record_id)
                new_r = new_patient_results.get(rec.record_id)
                if old_r:
                    old_total_self += old_r.self_amount
                    old_total_fund += old_r.fund_amount
                if new_r:
                    new_total_self += new_r.self_amount
                    new_total_fund += new_r.fund_amount

            self_diff = old_total_self - new_total_self
            fund_diff = new_total_fund - old_total_fund

            self_reduction_rate = 0.0
            if old_total_self > 0:
                self_reduction_rate = self_diff / old_total_self

            is_beneficiary = self_diff > 0.0

            abnormal_fluctuation = False
            fluctuation_reason = ""

            if old_total_fund > 0:
                fund_change_pct = fund_diff / old_total_fund
                if abs(fund_change_pct) > 0.5 and old_total_fund > 300:
                    abnormal_fluctuation = True
                    if fund_change_pct > 0:
                        fluctuation_reason = f"基金支出增幅{fund_change_pct:.0%}，超过50%"
                    else:
                        fluctuation_reason = f"基金支出降幅{abs(fund_change_pct):.0%}，超过50%"

            if old_total_self > 0 and self_reduction_rate > 0.4:
                abnormal_fluctuation = True
                if fluctuation_reason:
                    fluctuation_reason += "；"
                fluctuation_reason += f"自付下降{self_reduction_rate:.0%}，超过40%"

            if old_total_self > 20000:
                abnormal_fluctuation = True
                if fluctuation_reason:
                    fluctuation_reason += "；"
                fluctuation_reason += f"年度自付总额较高（{money(old_total_self)}）"

            key_explanation_needed = False
            explanation_reason = ""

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
                explanation_reason = "已备案门诊特殊病种但未受益"

            if patient.insurance_type.value == "居民" and fund_diff < 0:
                key_explanation_needed = True
                if explanation_reason:
                    explanation_reason += "；"
                explanation_reason += "居民医保基金支出反而下降"

            if not has_special and old_total_self > 5000:
                key_explanation_needed = True
                if explanation_reason:
                    explanation_reason += "；"
                explanation_reason += "年度自付超5千但未备案特殊病种"

            if has_disease_but_unfiled_special:
                key_explanation_needed = True
                if explanation_reason:
                    explanation_reason += "；"
                explanation_reason += "患有慢性病/重病但未备案门诊特殊病种（建议办理备案以提高报销）"

            if patient.insurance_type.value == "居民" and is_beneficiary and self_reduction_rate < 0.1:
                key_explanation_needed = True
                if explanation_reason:
                    explanation_reason += "；"
                explanation_reason += "居民医保受益幅度较小，需解释政策差异"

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

        for dcode, drug in drug_map.items():
            drug.patient_count = len(drug_patients.get(dcode, set()))
            drug.total_quantity = drug_qty.get(dcode, 0)
            drug.old_total_fund = round(drug.old_total_fund, 2)
            drug.new_total_fund = round(drug.new_total_fund, 2)
            drug.fund_diff = round(drug.new_total_fund - drug.old_total_fund, 2)
            drug.old_total_self = round(drug.old_total_self, 2)
            drug.new_total_self = round(drug.new_total_self, 2)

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
        )

        return report
