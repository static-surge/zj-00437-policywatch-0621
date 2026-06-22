from typing import List, Dict, Tuple, Optional
from collections import defaultdict
from datetime import date
from models import (
    Policy,
    Patient,
    PharmacyRecord,
    DrugInfo,
    Institution,
    AnnualAccumulation,
    SingleCalculationResult,
    RecordStatus,
    InsuranceTier,
    DiseaseRecord,
    FundChangeBreakdown,
)


class ReimbursementEngine:
    def __init__(
        self,
        policy: Policy,
        drugs: Dict[str, DrugInfo],
        institutions: Dict[str, Institution],
    ):
        self.policy = policy
        self.drugs = drugs
        self.institutions = institutions
        self.annual_accumulations: Dict[Tuple[str, int], AnnualAccumulation] = {}

    def _get_tier(self, patient: Patient) -> Optional[InsuranceTier]:
        return self.policy.tiers.get(patient.insurance_tier)

    def _get_accumulation(self, patient_id: str, year: int) -> AnnualAccumulation:
        key = (patient_id, year)
        if key not in self.annual_accumulations:
            self.annual_accumulations[key] = AnnualAccumulation(
                patient_id=patient_id, year=year
            )
        return self.annual_accumulations[key]

    def _get_institution_level(self, institution_id: str) -> str:
        inst = self.institutions.get(institution_id)
        return inst.level if inst else "secondary"

    def _get_level_rate(self, tier: InsuranceTier, level: str) -> float:
        level_map = {
            "primary": tier.reimbursement_rate_primary,
            "secondary": tier.reimbursement_rate_secondary,
            "tertiary": tier.reimbursement_rate_tertiary,
        }
        return level_map.get(level, tier.reimbursement_rate_secondary)

    def _is_separate_pay(self, drug_code: str, tier: InsuranceTier) -> bool:
        return drug_code in tier.separate_pay_drugs

    def calculate_single_record(
        self,
        record: PharmacyRecord,
        patient: Patient,
    ) -> SingleCalculationResult:
        result = SingleCalculationResult(
            patient_id=patient.patient_id,
            record_id=record.record_id,
            policy_name=self.policy.name,
            total_amount=record.total_amount,
            self_amount=0.0,
            fund_amount=0.0,
            deductible_applied=0.0,
            rate_applied=0.0,
        )

        try:
            tier = self._get_tier(patient)
            if tier is None:
                result.self_amount = record.total_amount
                result.error_msg = f"未找到参保类型 {patient.insurance_tier} 的政策配置"
                result.calculation_path = "全额自付（无政策配置）"
                return result

            drug = self.drugs.get(record.drug_code)
            if drug is None or not drug.is_insured:
                result.self_amount = record.total_amount
                result.calculation_path = "全额自付（非医保药品）"
                result.is_non_insured = True
                result.non_insured_amount = record.total_amount
                return result

            inst_level = self._get_institution_level(record.institution_id)
            year = record.transaction_date.year
            accum = self._get_accumulation(patient.patient_id, year)

            active_diseases = patient.get_active_diseases(record.transaction_date)
            has_special_op = patient.has_special_outpatient(record.transaction_date)

            disease_match = None
            if record.disease_code:
                for d in active_diseases:
                    if d.disease_code == record.disease_code:
                        disease_match = d
                        break

            calc_path = []

            if self._is_separate_pay(record.drug_code, tier):
                sep_rate = tier.separate_pay_rate
                result.rate_applied = sep_rate
                fund = record.total_amount * sep_rate
                result.fund_amount = fund
                result.self_amount = record.total_amount - fund
                result.separate_pay_applied = fund
                result.is_separate_pay = True
                calc_path.append(f"单独支付（比例{sep_rate:.0%}）")
                result.calculation_path = " | ".join(calc_path)
                self._apply_accumulation_delta(accum, record, result)
                return result

            if has_special_op and disease_match and disease_match.special_outpatient:
                special_deduct_remaining = max(
                    0.0, tier.outpatient_special_deductible - accum.deductible_reached
                )
                special_rate = tier.outpatient_special_rate
                special_limit_remaining = max(
                    0.0, tier.outpatient_special_limit - accum.special_fund_paid
                )

                deductible_amount = min(special_deduct_remaining, record.total_amount)
                result.deductible_applied = deductible_amount

                remaining_after_deduct = record.total_amount - deductible_amount
                calc_base = remaining_after_deduct

                potential_fund = calc_base * special_rate
                actual_fund = min(potential_fund, special_limit_remaining)

                result.rate_applied = special_rate
                result.fund_amount = actual_fund
                result.self_amount = record.total_amount - actual_fund
                result.special_fund_applied = actual_fund
                result.is_special_outpatient = True

                if special_limit_remaining <= potential_fund:
                    result.limit_hit = True

                calc_path.append(
                    f"门诊特殊病种（起付线${deductible_amount:.2f}，比例{special_rate:.0%}"
                )
                if result.limit_hit:
                    calc_path[-1] += "，触达限额"
                calc_path[-1] += "）"
                result.calculation_path = " | ".join(calc_path)
                self._apply_accumulation_delta(accum, record, result)
                return result

            general_deduct_remaining = max(
                0.0, tier.deductible - accum.deductible_reached
            )
            level_rate = self._get_level_rate(tier, inst_level)
            annual_limit_remaining = max(
                0.0, tier.annual_limit - accum.fund_paid
            )

            deductible_amount = min(general_deduct_remaining, record.total_amount)
            result.deductible_applied = deductible_amount

            remaining_after_deduct = record.total_amount - deductible_amount
            calc_base = remaining_after_deduct

            potential_fund = calc_base * level_rate
            actual_fund = min(potential_fund, annual_limit_remaining)

            result.rate_applied = level_rate
            result.fund_amount = actual_fund
            result.self_amount = record.total_amount - actual_fund
            result.is_general_outpatient = True

            if annual_limit_remaining <= potential_fund:
                result.limit_hit = True

            calc_path.append(
                f"普通门诊（起付线${deductible_amount:.2f}，比例{level_rate:.0%}"
            )
            if result.limit_hit:
                calc_path[-1] += "，触达年度限额"
            calc_path[-1] += f"，机构等级：{inst_level}）"
            result.calculation_path = " | ".join(calc_path)
            self._apply_accumulation_delta(accum, record, result)
            return result

        except Exception as e:
            result.self_amount = record.total_amount
            result.error_msg = f"计算异常: {str(e)}"
            result.calculation_path = "全额自付（计算错误）"
            return result

    def _apply_accumulation_delta(
        self,
        accum: AnnualAccumulation,
        record: PharmacyRecord,
        result: SingleCalculationResult,
    ):
        accum.total_amount += result.total_amount
        accum.fund_paid += result.fund_amount
        accum.self_paid += result.self_amount
        accum.deductible_reached += result.deductible_applied
        accum.special_fund_paid += result.special_fund_applied
        accum.separate_pay_fund += result.separate_pay_applied

        inst_id = record.institution_id
        accum.institution_totals[inst_id] = (
            accum.institution_totals.get(inst_id, 0.0)
            + result.total_amount
        )
        accum.institution_fund[inst_id] = (
            accum.institution_fund.get(inst_id, 0.0)
            + result.fund_amount
        )

    @staticmethod
    def calculate_factor_effects(
        old_result: SingleCalculationResult,
        new_result: SingleCalculationResult,
        record: PharmacyRecord,
        old_policy: Optional[Policy] = None,
        new_policy: Optional[Policy] = None,
    ) -> FundChangeBreakdown:
        breakdown = FundChangeBreakdown()
        fund_diff = new_result.fund_amount - old_result.fund_amount

        if record.is_refund or new_result.is_refund or old_result.is_refund:
            breakdown.refund_effect = fund_diff
            return breakdown

        if new_result.is_non_insured or old_result.is_non_insured:
            if old_result.is_non_insured and not new_result.is_non_insured:
                breakdown.non_insured_effect = fund_diff
            elif not old_result.is_non_insured and new_result.is_non_insured:
                breakdown.non_insured_effect = fund_diff
            else:
                breakdown.non_insured_effect = 0.0
            return breakdown

        if old_result.is_separate_pay or new_result.is_separate_pay:
            if old_result.is_separate_pay and new_result.is_separate_pay:
                base = record.total_amount
                old_rate = old_result.rate_applied
                new_rate = new_result.rate_applied
                breakdown.separate_pay_change_effect = base * (new_rate - old_rate)
            elif not old_result.is_separate_pay and new_result.is_separate_pay:
                breakdown.separate_pay_change_effect = fund_diff
            else:
                breakdown.separate_pay_change_effect = fund_diff

            remaining = fund_diff - breakdown.separate_pay_change_effect
            if abs(remaining) > 0.01:
                breakdown.other_effect += remaining
            return breakdown

        base_amount = record.total_amount

        old_deductible = old_result.deductible_applied
        new_deductible = new_result.deductible_applied
        old_rate = old_result.rate_applied
        new_rate = new_result.rate_applied
        old_limit_hit = old_result.limit_hit
        new_limit_hit = new_result.limit_hit

        calc_base_old = base_amount - old_deductible
        calc_base_new = base_amount - new_deductible

        rate_effect_without_limit = calc_base_old * (new_rate - old_rate)
        deductible_effect = (old_deductible - new_deductible) * old_rate
        deductible_rate_interaction = (old_deductible - new_deductible) * (new_rate - old_rate)

        breakdown.rate_change_effect = rate_effect_without_limit
        breakdown.deductible_change_effect = deductible_effect + deductible_rate_interaction

        if old_limit_hit or new_limit_hit:
            old_fund_without_limit = calc_base_old * old_rate
            new_fund_without_limit = calc_base_new * new_rate
            old_limit_effect = old_result.fund_amount - old_fund_without_limit
            new_limit_effect = new_result.fund_amount - new_fund_without_limit
            breakdown.limit_change_effect = new_limit_effect - old_limit_effect

        total_calculated = (
            breakdown.rate_change_effect
            + breakdown.deductible_change_effect
            + breakdown.limit_change_effect
            + breakdown.separate_pay_change_effect
        )
        residual = fund_diff - total_calculated
        if abs(residual) > 0.01:
            breakdown.other_effect = residual

        return breakdown

    def _build_refund_result(
        self,
        record: PharmacyRecord,
        orig_result: Optional[SingleCalculationResult],
    ) -> SingleCalculationResult:
        if orig_result is None:
            res = SingleCalculationResult(
                patient_id=record.patient_id,
                record_id=record.record_id,
                policy_name=self.policy.name,
                total_amount=-record.total_amount,
                self_amount=-record.total_amount,
                fund_amount=0.0,
                deductible_applied=0.0,
                rate_applied=0.0,
                calculation_path="退费冲正（未找到原记录，按全额退费）",
                error_msg="未找到关联的原记录",
                is_refund=True,
            )
            res.fund_breakdown.refund_effect = res.fund_amount
            return res

        res = SingleCalculationResult(
            patient_id=record.patient_id,
            record_id=record.record_id,
            policy_name=self.policy.name,
            total_amount=-orig_result.total_amount,
            self_amount=-orig_result.self_amount,
            fund_amount=-orig_result.fund_amount,
            deductible_applied=-orig_result.deductible_applied,
            rate_applied=orig_result.rate_applied,
            limit_hit=False,
            calculation_path="退费冲正（关联原记录）",
            special_fund_applied=-orig_result.special_fund_applied,
            separate_pay_applied=-orig_result.separate_pay_applied,
            is_separate_pay=orig_result.is_separate_pay,
            is_special_outpatient=orig_result.is_special_outpatient,
            is_general_outpatient=orig_result.is_general_outpatient,
            is_refund=True,
            is_non_insured=orig_result.is_non_insured,
            non_insured_amount=-orig_result.non_insured_amount,
        )
        res.fund_breakdown.refund_effect = res.fund_amount
        return res

    def calculate_patient(
        self, patient: Patient, records: List[PharmacyRecord]
    ) -> Dict[str, SingleCalculationResult]:
        sorted_records = sorted(records, key=lambda r: r.transaction_date)
        results: Dict[str, SingleCalculationResult] = {}

        for record in sorted_records:
            year = record.transaction_date.year
            accum = self._get_accumulation(patient.patient_id, year)

            if record.is_refund and record.related_record_id:
                orig_result = results.get(record.related_record_id)
                result = self._build_refund_result(record, orig_result)
                self._apply_accumulation_delta(accum, record, result)
            else:
                result = self.calculate_single_record(record, patient)

            results[record.record_id] = result

        return results

    def calculate_all(
        self,
        patients: Dict[str, Patient],
        records: List[PharmacyRecord],
    ) -> Dict[str, Dict[str, SingleCalculationResult]]:
        records_by_patient: Dict[str, List[PharmacyRecord]] = defaultdict(list)
        for r in records:
            records_by_patient[r.patient_id].append(r)

        all_results: Dict[str, Dict[str, SingleCalculationResult]] = {}
        for pid, patient in patients.items():
            if pid in records_by_patient:
                all_results[pid] = self.calculate_patient(
                    patient, records_by_patient[pid]
                )
        return all_results

    def reset_accumulations(self):
        self.annual_accumulations = {}


class DualPolicySimulator:
    def __init__(
        self,
        old_policy: Policy,
        new_policy: Policy,
        drugs: Dict[str, DrugInfo],
        institutions: Dict[str, Institution],
    ):
        self.old_engine = ReimbursementEngine(old_policy, drugs, institutions)
        self.new_engine = ReimbursementEngine(new_policy, drugs, institutions)
        self.patients: Dict[str, Patient] = {}
        self.records: List[PharmacyRecord] = []

    def load_data(
        self,
        patients: Dict[str, Patient],
        records: List[PharmacyRecord],
    ):
        self.patients = patients
        self.records = records

    def run_simulation(
        self,
    ) -> Tuple[
        Dict[str, Dict[str, SingleCalculationResult]],
        Dict[str, Dict[str, SingleCalculationResult]],
    ]:
        self.old_engine.reset_accumulations()
        self.new_engine.reset_accumulations()

        old_results = self.old_engine.calculate_all(self.patients, self.records)
        new_results = self.new_engine.calculate_all(self.patients, self.records)

        return old_results, new_results


class MultiPolicySimulator:
    def __init__(
        self,
        policies: List[Policy],
        drugs: Dict[str, DrugInfo],
        institutions: Dict[str, Institution],
    ):
        if len(policies) < 2:
            raise ValueError("至少需要提供 2 套政策（基线 + 备选）")
        self.policies = policies
        self.baseline_policy = policies[0]
        self.comparison_policies = policies[1:]
        self.engines: Dict[str, ReimbursementEngine] = {}
        for p in policies:
            self.engines[p.policy_id] = ReimbursementEngine(p, drugs, institutions)
        self.patients: Dict[str, Patient] = {}
        self.records: List[PharmacyRecord] = []

    def load_data(
        self,
        patients: Dict[str, Patient],
        records: List[PharmacyRecord],
    ):
        self.patients = patients
        self.records = records

    def run_simulation(
        self,
    ) -> Dict[str, Dict[str, Dict[str, SingleCalculationResult]]]:
        all_results: Dict[str, Dict[str, Dict[str, SingleCalculationResult]]] = {}
        for p in self.policies:
            engine = self.engines[p.policy_id]
            engine.reset_accumulations()
            all_results[p.policy_id] = engine.calculate_all(self.patients, self.records)
        return all_results

    def policy_name_map(self) -> Dict[str, str]:
        return {p.policy_id: p.name for p in self.policies}
