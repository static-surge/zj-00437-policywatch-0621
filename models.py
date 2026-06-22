from dataclasses import dataclass, field
from typing import Optional, List, Dict, Tuple
from datetime import date, datetime
from enum import Enum


class InsuranceType(str, Enum):
    EMPLOYEE = "职工"
    RESIDENT = "居民"


class Gender(str, Enum):
    MALE = "男"
    FEMALE = "女"


class RecordStatus(str, Enum):
    NORMAL = "正常"
    REFUND = "退费冲正"
    ADJUSTMENT = "调整"


@dataclass
class InsuranceTier:
    insurance_type: InsuranceType
    name: str
    deductible: float = 0.0
    reimbursement_rate_primary: float = 0.7
    reimbursement_rate_secondary: float = 0.6
    reimbursement_rate_tertiary: float = 0.5
    annual_limit: float = 0.0
    separate_pay_drugs: List[str] = field(default_factory=list)
    separate_pay_rate: float = 0.0
    outpatient_special_deductible: float = 0.0
    outpatient_special_rate: float = 0.7
    outpatient_special_limit: float = 0.0


@dataclass
class Policy:
    policy_id: str
    name: str
    effective_date: date
    tiers: Dict[str, InsuranceTier] = field(default_factory=dict)
    disease_catalog: Dict[str, Dict] = field(default_factory=dict)
    general_outpatient_rate: float = 0.5
    general_outpatient_limit: float = 0.0
    special_drugs: List[str] = field(default_factory=list)
    chronic_drugs: List[str] = field(default_factory=list)


@dataclass
class DiseaseRecord:
    disease_code: str
    disease_name: str
    record_date: date
    end_date: Optional[date] = None
    is_active: bool = True
    special_outpatient: bool = False
    notes: str = ""


@dataclass
class Patient:
    patient_id: str
    name: str
    gender: Gender
    birth_date: date
    insurance_type: InsuranceType
    insurance_tier: str
    institution_level: str = "secondary"
    disease_records: List[DiseaseRecord] = field(default_factory=list)
    address: str = ""

    @property
    def age(self) -> int:
        today = date.today()
        return today.year - self.birth_date.year - (
            (today.month, today.day) < (self.birth_date.month, self.birth_date.day)
        )

    def get_active_diseases(self, as_of: date) -> List[DiseaseRecord]:
        return [
            d for d in self.disease_records
            if d.is_active
            and d.record_date <= as_of
            and (d.end_date is None or d.end_date >= as_of)
        ]

    def has_special_outpatient(self, as_of: date) -> bool:
        return any(d.special_outpatient for d in self.get_active_diseases(as_of))


@dataclass
class DrugInfo:
    drug_code: str
    drug_name: str
    is_insured: bool = True
    is_separate_pay: bool = False
    is_special_drug: bool = False
    is_chronic_drug: bool = False
    price_per_unit: float = 0.0
    unit: str = "片"
    category: str = "普通药品"


@dataclass
class Institution:
    institution_id: str
    institution_name: str
    level: str
    address: str = ""


@dataclass
class PharmacyRecord:
    record_id: str
    patient_id: str
    institution_id: str
    transaction_date: date
    drug_code: str
    drug_name: str
    quantity: int
    unit_price: float
    total_amount: float
    self_amount: float = 0.0
    fund_amount: float = 0.0
    disease_code: Optional[str] = None
    status: RecordStatus = RecordStatus.NORMAL
    related_record_id: Optional[str] = None
    notes: str = ""
    is_refund: bool = False


@dataclass
class AnnualAccumulation:
    patient_id: str
    year: int
    total_amount: float = 0.0
    fund_paid: float = 0.0
    self_paid: float = 0.0
    deductible_reached: float = 0.0
    special_fund_paid: float = 0.0
    separate_pay_fund: float = 0.0
    general_outpatient_fund: float = 0.0
    institution_totals: Dict[str, float] = field(default_factory=dict)
    institution_fund: Dict[str, float] = field(default_factory=dict)

    def reset(self):
        self.total_amount = 0.0
        self.fund_paid = 0.0
        self.self_paid = 0.0
        self.deductible_reached = 0.0
        self.special_fund_paid = 0.0
        self.separate_pay_fund = 0.0
        self.general_outpatient_fund = 0.0
        self.institution_totals = {}
        self.institution_fund = {}


@dataclass
class FundChangeBreakdown:
    rate_change_effect: float = 0.0
    deductible_change_effect: float = 0.0
    limit_change_effect: float = 0.0
    separate_pay_change_effect: float = 0.0
    refund_effect: float = 0.0
    non_insured_effect: float = 0.0
    other_effect: float = 0.0

    @property
    def total(self) -> float:
        return (
            self.rate_change_effect
            + self.deductible_change_effect
            + self.limit_change_effect
            + self.separate_pay_change_effect
            + self.refund_effect
            + self.non_insured_effect
            + self.other_effect
        )

    def primary_factor(self) -> Tuple[str, float]:
        factors = [
            ("政策比例调整", self.rate_change_effect),
            ("起付线调整", self.deductible_change_effect),
            ("年度限额调整", self.limit_change_effect),
            ("单独支付政策", self.separate_pay_change_effect),
            ("退费冲正", self.refund_effect),
            ("非医保剔除", self.non_insured_effect),
            ("其他因素", self.other_effect),
        ]
        return max(factors, key=lambda x: abs(x[1]))


@dataclass
class SingleCalculationResult:
    patient_id: str
    record_id: str
    policy_name: str
    total_amount: float
    self_amount: float
    fund_amount: float
    deductible_applied: float
    rate_applied: float
    limit_hit: bool = False
    calculation_path: str = ""
    error_msg: str = ""
    special_fund_applied: float = 0.0
    separate_pay_applied: float = 0.0
    is_separate_pay: bool = False
    is_special_outpatient: bool = False
    is_general_outpatient: bool = False
    is_non_insured: bool = False
    is_refund: bool = False
    non_insured_amount: float = 0.0
    fund_breakdown: FundChangeBreakdown = field(default_factory=FundChangeBreakdown)


@dataclass
class PatientSummary:
    patient_id: str
    patient_name: str
    insurance_type: str
    old_total_self: float = 0.0
    old_total_fund: float = 0.0
    new_total_self: float = 0.0
    new_total_fund: float = 0.0
    self_diff: float = 0.0
    fund_diff: float = 0.0
    self_reduction_rate: float = 0.0
    record_count: int = 0
    is_beneficiary: bool = False
    abnormal_fluctuation: bool = False
    fluctuation_reason: str = ""
    key_explanation_needed: bool = False
    explanation_reason: str = ""
    fund_breakdown: FundChangeBreakdown = field(default_factory=FundChangeBreakdown)
    refund_amount: float = 0.0
    non_insured_amount: float = 0.0
    separate_pay_amount: float = 0.0
    limit_hit_count: int = 0
    detail_records: List[SingleCalculationResult] = field(default_factory=list)


@dataclass
class DrugSummary:
    drug_code: str
    drug_name: str
    patient_count: int = 0
    old_total_fund: float = 0.0
    new_total_fund: float = 0.0
    fund_diff: float = 0.0
    old_total_self: float = 0.0
    new_total_self: float = 0.0
    total_quantity: int = 0
    fund_breakdown: FundChangeBreakdown = field(default_factory=FundChangeBreakdown)
    is_separate_pay: bool = False
    is_non_insured: bool = False
    primary_driver: str = ""
    primary_driver_amount: float = 0.0


@dataclass
class DiseaseSummary:
    disease_code: str
    disease_name: str
    patient_count: int = 0
    old_total_fund: float = 0.0
    new_total_fund: float = 0.0
    fund_diff: float = 0.0


@dataclass
class InstitutionSummary:
    institution_id: str
    institution_name: str
    level: str
    patient_count: int = 0
    old_total_fund: float = 0.0
    new_total_fund: float = 0.0
    fund_diff: float = 0.0
    record_count: int = 0


@dataclass
class InsuranceSummary:
    insurance_type: str
    patient_count: int = 0
    old_total_fund: float = 0.0
    new_total_fund: float = 0.0
    fund_diff: float = 0.0
    old_avg_self_pct: float = 0.0
    new_avg_self_pct: float = 0.0


@dataclass
class FinalReport:
    total_patients: int = 0
    beneficiary_count: int = 0
    beneficiary_rate: float = 0.0
    total_fund_increase: float = 0.0
    avg_self_reduction: float = 0.0
    abnormal_cases: List[PatientSummary] = field(default_factory=list)
    key_population: List[PatientSummary] = field(default_factory=list)
    drug_breakdown: List[DrugSummary] = field(default_factory=list)
    disease_breakdown: List[DiseaseSummary] = field(default_factory=list)
    institution_breakdown: List[InstitutionSummary] = field(default_factory=list)
    insurance_breakdown: List[InsuranceSummary] = field(default_factory=list)
    top_beneficiaries: List[PatientSummary] = field(default_factory=list)
    top_fund_increase_drugs: List[DrugSummary] = field(default_factory=list)
    patient_breakdown: List[PatientSummary] = field(default_factory=list)
    calculation_timestamp: str = ""
    total_fund_breakdown: FundChangeBreakdown = field(default_factory=FundChangeBreakdown)


@dataclass
class PatientPolicyMetric:
    policy_name: str
    total_self: float = 0.0
    total_fund: float = 0.0
    self_vs_baseline_diff: float = 0.0
    fund_vs_baseline_diff: float = 0.0
    self_reduction_rate: float = 0.0
    is_beneficiary: bool = False


@dataclass
class MultiPolicyPatientSummary:
    patient_id: str
    patient_name: str
    insurance_type: str
    record_count: int = 0
    baseline_total_self: float = 0.0
    baseline_total_fund: float = 0.0
    policy_metrics: Dict[str, PatientPolicyMetric] = field(default_factory=dict)
    best_policy: str = ""
    worst_policy: str = ""
    self_diff_range: float = 0.0
    fund_diff_range: float = 0.0
    abnormal_fluctuation: bool = False
    fluctuation_reason: str = ""
    key_explanation_needed: bool = False
    explanation_reason: str = ""
    policy_fund_breakdown: Dict[str, FundChangeBreakdown] = field(default_factory=dict)
    refund_amount: float = 0.0
    non_insured_amount: float = 0.0


@dataclass
class MultiPolicyDrugSummary:
    drug_code: str
    drug_name: str
    patient_count: int = 0
    total_quantity: int = 0
    baseline_fund: float = 0.0
    policy_fund: Dict[str, float] = field(default_factory=dict)
    policy_fund_diff: Dict[str, float] = field(default_factory=dict)
    max_fund_diff: float = 0.0
    min_fund_diff: float = 0.0
    fund_volatility: float = 0.0
    policy_fund_breakdown: Dict[str, FundChangeBreakdown] = field(default_factory=dict)
    is_separate_pay: bool = False
    is_non_insured: bool = False


@dataclass
class MultiPolicyInstitutionSummary:
    institution_id: str
    institution_name: str
    level: str
    patient_count: int = 0
    record_count: int = 0
    baseline_fund: float = 0.0
    policy_fund: Dict[str, float] = field(default_factory=dict)
    policy_fund_diff: Dict[str, float] = field(default_factory=dict)
    fund_share_baseline: Dict[str, float] = field(default_factory=dict)
    policy_fund_share: Dict[str, Dict[str, float]] = field(default_factory=dict)
    share_change_max: float = 0.0


@dataclass
class PolicyVersionMetrics:
    policy_name: str
    policy_id: str
    total_patients: int = 0
    beneficiary_count: int = 0
    beneficiary_rate: float = 0.0
    total_fund_vs_baseline: float = 0.0
    avg_self_reduction: float = 0.0
    self_reduction_std: float = 0.0
    fund_increase_std: float = 0.0
    abnormal_case_count: int = 0
    key_population_count: int = 0
    high_cost_drug_volatility: float = 0.0
    institution_diversion_index: float = 0.0
    stability_score: float = 0.0
    fund_risk_score: float = 0.0
    overall_score: float = 0.0


@dataclass
class MultiPolicyFinalReport:
    baseline_policy_name: str
    comparison_policy_names: List[str] = field(default_factory=list)
    policy_metrics: Dict[str, PolicyVersionMetrics] = field(default_factory=dict)
    policy_rankings: List[str] = field(default_factory=list)
    patient_breakdown: List[MultiPolicyPatientSummary] = field(default_factory=list)
    drug_breakdown: List[MultiPolicyDrugSummary] = field(default_factory=list)
    institution_breakdown: List[MultiPolicyInstitutionSummary] = field(default_factory=list)
    patients_needing_explanation: List[MultiPolicyPatientSummary] = field(default_factory=list)
    high_volatility_drugs: List[MultiPolicyDrugSummary] = field(default_factory=list)
    institution_diversion_detail: List[MultiPolicyInstitutionSummary] = field(default_factory=list)
    self_pay_change_matrix: Dict[str, Dict[str, float]] = field(default_factory=dict)
    calculation_timestamp: str = ""
    policy_fund_breakdown: Dict[str, FundChangeBreakdown] = field(default_factory=dict)
