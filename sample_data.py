from typing import Dict, List
from datetime import date, timedelta
from models import (
    Policy,
    InsuranceTier,
    InsuranceType,
    Patient,
    Gender,
    DiseaseRecord,
    DrugInfo,
    Institution,
    PharmacyRecord,
    RecordStatus,
)


def create_policies() -> tuple[Policy, Policy]:
    old_employee_tier = InsuranceTier(
        insurance_type=InsuranceType.EMPLOYEE,
        name="职工医保",
        deductible=1000.0,
        reimbursement_rate_primary=0.75,
        reimbursement_rate_secondary=0.70,
        reimbursement_rate_tertiary=0.65,
        annual_limit=20000.0,
        separate_pay_drugs=["DRUG008"],
        separate_pay_rate=0.80,
        outpatient_special_deductible=500.0,
        outpatient_special_rate=0.85,
        outpatient_special_limit=50000.0,
    )

    old_resident_tier = InsuranceTier(
        insurance_type=InsuranceType.RESIDENT,
        name="居民医保",
        deductible=500.0,
        reimbursement_rate_primary=0.55,
        reimbursement_rate_secondary=0.50,
        reimbursement_rate_tertiary=0.45,
        annual_limit=8000.0,
        separate_pay_drugs=[],
        separate_pay_rate=0.0,
        outpatient_special_deductible=300.0,
        outpatient_special_rate=0.70,
        outpatient_special_limit=20000.0,
    )

    new_employee_tier = InsuranceTier(
        insurance_type=InsuranceType.EMPLOYEE,
        name="职工医保",
        deductible=800.0,
        reimbursement_rate_primary=0.80,
        reimbursement_rate_secondary=0.75,
        reimbursement_rate_tertiary=0.70,
        annual_limit=30000.0,
        separate_pay_drugs=["DRUG008", "DRUG009"],
        separate_pay_rate=0.85,
        outpatient_special_deductible=300.0,
        outpatient_special_rate=0.90,
        outpatient_special_limit=80000.0,
    )

    new_resident_tier = InsuranceTier(
        insurance_type=InsuranceType.RESIDENT,
        name="居民医保",
        deductible=300.0,
        reimbursement_rate_primary=0.60,
        reimbursement_rate_secondary=0.55,
        reimbursement_rate_tertiary=0.50,
        annual_limit=12000.0,
        separate_pay_drugs=["DRUG008"],
        separate_pay_rate=0.75,
        outpatient_special_deductible=200.0,
        outpatient_special_rate=0.78,
        outpatient_special_limit=35000.0,
    )

    disease_catalog = {
        "DIABETES": {"name": "糖尿病", "special": True},
        "HYPERTENSION": {"name": "高血压", "special": True},
        "CANCER": {"name": "恶性肿瘤", "special": True},
        "KIDNEY_DIALYSIS": {"name": "透析", "special": True},
        "COMMON_COLD": {"name": "感冒", "special": False},
        "GASTRITIS": {"name": "胃炎", "special": False},
    }

    old_policy = Policy(
        policy_id="POL_OLD_2025",
        name="2025年度医保政策（旧）",
        effective_date=date(2025, 1, 1),
        tiers={
            "EMPLOYEE_BASIC": old_employee_tier,
            "RESIDENT_BASIC": old_resident_tier,
        },
        disease_catalog=disease_catalog,
        general_outpatient_rate=0.50,
        general_outpatient_limit=2000.0,
        special_drugs=["DRUG008", "DRUG009", "DRUG010"],
        chronic_drugs=["DRUG001", "DRUG002", "DRUG003"],
    )

    new_policy = Policy(
        policy_id="POL_NEW_2026",
        name="2026年度医保政策（新）",
        effective_date=date(2026, 1, 1),
        tiers={
            "EMPLOYEE_BASIC": new_employee_tier,
            "RESIDENT_BASIC": new_resident_tier,
        },
        disease_catalog=disease_catalog,
        general_outpatient_rate=0.55,
        general_outpatient_limit=3000.0,
        special_drugs=["DRUG008", "DRUG009", "DRUG010", "DRUG011"],
        chronic_drugs=["DRUG001", "DRUG002", "DRUG003", "DRUG004"],
    )

    return old_policy, new_policy


def create_all_policies() -> list[Policy]:
    disease_catalog = {
        "DIABETES": {"name": "糖尿病", "special": True},
        "HYPERTENSION": {"name": "高血压", "special": True},
        "CANCER": {"name": "恶性肿瘤", "special": True},
        "KIDNEY_DIALYSIS": {"name": "透析", "special": True},
        "COMMON_COLD": {"name": "感冒", "special": False},
        "GASTRITIS": {"name": "胃炎", "special": False},
    }

    baseline_employee = InsuranceTier(
        insurance_type=InsuranceType.EMPLOYEE,
        name="职工医保",
        deductible=1000.0,
        reimbursement_rate_primary=0.75,
        reimbursement_rate_secondary=0.70,
        reimbursement_rate_tertiary=0.65,
        annual_limit=20000.0,
        separate_pay_drugs=["DRUG008"],
        separate_pay_rate=0.80,
        outpatient_special_deductible=500.0,
        outpatient_special_rate=0.85,
        outpatient_special_limit=50000.0,
    )
    baseline_resident = InsuranceTier(
        insurance_type=InsuranceType.RESIDENT,
        name="居民医保",
        deductible=500.0,
        reimbursement_rate_primary=0.55,
        reimbursement_rate_secondary=0.50,
        reimbursement_rate_tertiary=0.45,
        annual_limit=8000.0,
        separate_pay_drugs=[],
        separate_pay_rate=0.0,
        outpatient_special_deductible=300.0,
        outpatient_special_rate=0.70,
        outpatient_special_limit=20000.0,
    )
    baseline = Policy(
        policy_id="POL_BASELINE",
        name="基线政策（2025版）",
        effective_date=date(2025, 1, 1),
        tiers={
            "EMPLOYEE_BASIC": baseline_employee,
            "RESIDENT_BASIC": baseline_resident,
        },
        disease_catalog=disease_catalog,
        general_outpatient_rate=0.50,
        general_outpatient_limit=2000.0,
        special_drugs=["DRUG008", "DRUG009", "DRUG010"],
        chronic_drugs=["DRUG001", "DRUG002", "DRUG003"],
    )

    b_employee = InsuranceTier(
        insurance_type=InsuranceType.EMPLOYEE,
        name="职工医保",
        deductible=900.0,
        reimbursement_rate_primary=0.77,
        reimbursement_rate_secondary=0.72,
        reimbursement_rate_tertiary=0.67,
        annual_limit=24000.0,
        separate_pay_drugs=["DRUG008"],
        separate_pay_rate=0.82,
        outpatient_special_deductible=450.0,
        outpatient_special_rate=0.87,
        outpatient_special_limit=60000.0,
    )
    b_resident = InsuranceTier(
        insurance_type=InsuranceType.RESIDENT,
        name="居民医保",
        deductible=450.0,
        reimbursement_rate_primary=0.57,
        reimbursement_rate_secondary=0.52,
        reimbursement_rate_tertiary=0.47,
        annual_limit=10000.0,
        separate_pay_drugs=[],
        separate_pay_rate=0.0,
        outpatient_special_deductible=280.0,
        outpatient_special_rate=0.73,
        outpatient_special_limit=25000.0,
    )
    plan_b = Policy(
        policy_id="POL_PLAN_B",
        name="方案B（保守稳健版）",
        effective_date=date(2026, 1, 1),
        tiers={
            "EMPLOYEE_BASIC": b_employee,
            "RESIDENT_BASIC": b_resident,
        },
        disease_catalog=disease_catalog,
        general_outpatient_rate=0.52,
        general_outpatient_limit=2400.0,
        special_drugs=["DRUG008", "DRUG009", "DRUG010"],
        chronic_drugs=["DRUG001", "DRUG002", "DRUG003"],
    )

    c_employee = InsuranceTier(
        insurance_type=InsuranceType.EMPLOYEE,
        name="职工医保",
        deductible=600.0,
        reimbursement_rate_primary=0.88,
        reimbursement_rate_secondary=0.83,
        reimbursement_rate_tertiary=0.78,
        annual_limit=50000.0,
        separate_pay_drugs=["DRUG008", "DRUG009", "DRUG010"],
        separate_pay_rate=0.92,
        outpatient_special_deductible=100.0,
        outpatient_special_rate=0.95,
        outpatient_special_limit=120000.0,
    )
    c_resident = InsuranceTier(
        insurance_type=InsuranceType.RESIDENT,
        name="居民医保",
        deductible=200.0,
        reimbursement_rate_primary=0.70,
        reimbursement_rate_secondary=0.65,
        reimbursement_rate_tertiary=0.60,
        annual_limit=20000.0,
        separate_pay_drugs=["DRUG008", "DRUG009"],
        separate_pay_rate=0.85,
        outpatient_special_deductible=100.0,
        outpatient_special_rate=0.88,
        outpatient_special_limit=60000.0,
    )
    plan_c = Policy(
        policy_id="POL_PLAN_C",
        name="方案C（激进惠民版）",
        effective_date=date(2026, 1, 1),
        tiers={
            "EMPLOYEE_BASIC": c_employee,
            "RESIDENT_BASIC": c_resident,
        },
        disease_catalog=disease_catalog,
        general_outpatient_rate=0.65,
        general_outpatient_limit=5000.0,
        special_drugs=["DRUG008", "DRUG009", "DRUG010", "DRUG011", "DRUG012"],
        chronic_drugs=["DRUG001", "DRUG002", "DRUG003", "DRUG004", "DRUG014", "DRUG015"],
    )

    d_employee = InsuranceTier(
        insurance_type=InsuranceType.EMPLOYEE,
        name="职工医保",
        deductible=800.0,
        reimbursement_rate_primary=0.90,
        reimbursement_rate_secondary=0.72,
        reimbursement_rate_tertiary=0.60,
        annual_limit=28000.0,
        separate_pay_drugs=["DRUG008", "DRUG009"],
        separate_pay_rate=0.85,
        outpatient_special_deductible=300.0,
        outpatient_special_rate=0.90,
        outpatient_special_limit=80000.0,
    )
    d_resident = InsuranceTier(
        insurance_type=InsuranceType.RESIDENT,
        name="居民医保",
        deductible=300.0,
        reimbursement_rate_primary=0.72,
        reimbursement_rate_secondary=0.52,
        reimbursement_rate_tertiary=0.40,
        annual_limit=11000.0,
        separate_pay_drugs=["DRUG008"],
        separate_pay_rate=0.75,
        outpatient_special_deductible=200.0,
        outpatient_special_rate=0.80,
        outpatient_special_limit=35000.0,
    )
    plan_d = Policy(
        policy_id="POL_PLAN_D",
        name="方案D（分级引导版）",
        effective_date=date(2026, 1, 1),
        tiers={
            "EMPLOYEE_BASIC": d_employee,
            "RESIDENT_BASIC": d_resident,
        },
        disease_catalog=disease_catalog,
        general_outpatient_rate=0.55,
        general_outpatient_limit=3000.0,
        special_drugs=["DRUG008", "DRUG009", "DRUG010", "DRUG011"],
        chronic_drugs=["DRUG001", "DRUG002", "DRUG003", "DRUG004"],
    )

    return [baseline, plan_b, plan_c, plan_d]


def create_drugs() -> Dict[str, DrugInfo]:
    return {
        "DRUG001": DrugInfo(
            drug_code="DRUG001",
            drug_name="二甲双胍片",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=True,
            price_per_unit=2.50,
            unit="盒",
            category="慢性病用药",
        ),
        "DRUG002": DrugInfo(
            drug_code="DRUG002",
            drug_name="氨氯地平片",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=True,
            price_per_unit=18.00,
            unit="盒",
            category="慢性病用药",
        ),
        "DRUG003": DrugInfo(
            drug_code="DRUG003",
            drug_name="格列美脲片",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=True,
            price_per_unit=32.00,
            unit="盒",
            category="慢性病用药",
        ),
        "DRUG004": DrugInfo(
            drug_code="DRUG004",
            drug_name="缬沙坦胶囊",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=False,
            price_per_unit=45.00,
            unit="盒",
            category="慢性病用药",
        ),
        "DRUG005": DrugInfo(
            drug_code="DRUG005",
            drug_name="阿莫西林胶囊",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=False,
            price_per_unit=25.00,
            unit="盒",
            category="普通药品",
        ),
        "DRUG006": DrugInfo(
            drug_code="DRUG006",
            drug_name="奥美拉唑肠溶胶囊",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=False,
            price_per_unit=28.00,
            unit="盒",
            category="普通药品",
        ),
        "DRUG007": DrugInfo(
            drug_code="DRUG007",
            drug_name="布洛芬缓释胶囊",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=False,
            price_per_unit=15.00,
            unit="盒",
            category="普通药品",
        ),
        "DRUG008": DrugInfo(
            drug_code="DRUG008",
            drug_name="吉非替尼片",
            is_insured=True,
            is_separate_pay=True,
            is_special_drug=True,
            is_chronic_drug=False,
            price_per_unit=2280.00,
            unit="盒",
            category="抗肿瘤靶向药",
        ),
        "DRUG009": DrugInfo(
            drug_code="DRUG009",
            drug_name="阿美替尼片",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=True,
            is_chronic_drug=False,
            price_per_unit=3560.00,
            unit="盒",
            category="抗肿瘤靶向药",
        ),
        "DRUG010": DrugInfo(
            drug_code="DRUG010",
            drug_name="厄洛替尼片",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=True,
            is_chronic_drug=False,
            price_per_unit=4200.00,
            unit="盒",
            category="抗肿瘤靶向药",
        ),
        "DRUG011": DrugInfo(
            drug_code="DRUG011",
            drug_name="奥希替尼片",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=False,
            price_per_unit=5180.00,
            unit="盒",
            category="抗肿瘤靶向药",
        ),
        "DRUG012": DrugInfo(
            drug_code="DRUG012",
            drug_name="复方氨基酸注射液",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=False,
            price_per_unit=180.00,
            unit="袋",
            category="营养支持",
        ),
        "DRUG013": DrugInfo(
            drug_code="DRUG013",
            drug_name="维生素C泡腾片",
            is_insured=False,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=False,
            price_per_unit=38.00,
            unit="盒",
            category="自费保健品",
        ),
        "DRUG014": DrugInfo(
            drug_code="DRUG014",
            drug_name="氯吡格雷片",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=False,
            price_per_unit=98.00,
            unit="盒",
            category="心血管用药",
        ),
        "DRUG015": DrugInfo(
            drug_code="DRUG015",
            drug_name="阿托伐他汀钙片",
            is_insured=True,
            is_separate_pay=False,
            is_special_drug=False,
            is_chronic_drug=False,
            price_per_unit=68.00,
            unit="盒",
            category="调脂药",
        ),
    }


def create_institutions() -> Dict[str, Institution]:
    return {
        "INST001": Institution(
            institution_id="INST001",
            institution_name="省人民医院",
            level="tertiary",
            address="杭州市上城区",
        ),
        "INST002": Institution(
            institution_id="INST002",
            institution_name="市第一人民医院",
            level="secondary",
            address="杭州市下城区",
        ),
        "INST003": Institution(
            institution_id="INST003",
            institution_name="西湖区社区卫生服务中心",
            level="primary",
            address="杭州市西湖区",
        ),
        "INST004": Institution(
            institution_id="INST004",
            institution_name="省肿瘤医院",
            level="tertiary",
            address="杭州市拱墅区",
        ),
        "INST005": Institution(
            institution_id="INST005",
            institution_name="滨江区中西医结合医院",
            level="secondary",
            address="杭州市滨江区",
        ),
    }


def create_patients() -> Dict[str, Patient]:
    return {
        "P001": Patient(
            patient_id="P001",
            name="张三",
            gender=Gender.MALE,
            birth_date=date(1965, 5, 12),
            insurance_type=InsuranceType.EMPLOYEE,
            insurance_tier="EMPLOYEE_BASIC",
            institution_level="secondary",
            address="杭州市西湖区",
            disease_records=[
                DiseaseRecord(
                    disease_code="DIABETES",
                    disease_name="糖尿病",
                    record_date=date(2020, 3, 15),
                    special_outpatient=True,
                    is_active=True,
                    notes="二型糖尿病，需长期用药",
                ),
                DiseaseRecord(
                    disease_code="HYPERTENSION",
                    disease_name="高血压",
                    record_date=date(2021, 7, 8),
                    special_outpatient=True,
                    is_active=True,
                    notes="原发性高血压2级",
                ),
            ],
        ),
        "P002": Patient(
            patient_id="P002",
            name="李四",
            gender=Gender.FEMALE,
            birth_date=date(1978, 11, 23),
            insurance_type=InsuranceType.EMPLOYEE,
            insurance_tier="EMPLOYEE_BASIC",
            institution_level="secondary",
            address="杭州市上城区",
            disease_records=[
                DiseaseRecord(
                    disease_code="CANCER",
                    disease_name="恶性肿瘤",
                    record_date=date(2024, 2, 20),
                    special_outpatient=True,
                    is_active=True,
                    notes="肺癌术后靶向治疗",
                ),
            ],
        ),
        "P003": Patient(
            patient_id="P003",
            name="王五",
            gender=Gender.MALE,
            birth_date=date(1952, 8, 30),
            insurance_type=InsuranceType.RESIDENT,
            insurance_tier="RESIDENT_BASIC",
            institution_level="secondary",
            address="杭州市滨江区",
            disease_records=[
                DiseaseRecord(
                    disease_code="HYPERTENSION",
                    disease_name="高血压",
                    record_date=date(2019, 1, 10),
                    special_outpatient=True,
                    is_active=True,
                    notes="高血压3级",
                ),
            ],
        ),
        "P004": Patient(
            patient_id="P004",
            name="赵六",
            gender=Gender.FEMALE,
            birth_date=date(2005, 3, 17),
            insurance_type=InsuranceType.RESIDENT,
            insurance_tier="RESIDENT_BASIC",
            institution_level="secondary",
            address="杭州市拱墅区",
            disease_records=[],
        ),
        "P005": Patient(
            patient_id="P005",
            name="钱七",
            gender=Gender.MALE,
            birth_date=date(1948, 12, 1),
            insurance_type=InsuranceType.RESIDENT,
            insurance_tier="RESIDENT_BASIC",
            institution_level="secondary",
            address="杭州市下城区",
            disease_records=[
                DiseaseRecord(
                    disease_code="DIABETES",
                    disease_name="糖尿病",
                    record_date=date(2025, 6, 1),
                    special_outpatient=False,
                    is_active=True,
                    notes="未备案门诊特殊病种",
                ),
                DiseaseRecord(
                    disease_code="GASTRITIS",
                    disease_name="胃炎",
                    record_date=date(2024, 9, 15),
                    special_outpatient=False,
                    is_active=True,
                    notes="慢性胃炎",
                ),
            ],
        ),
        "P006": Patient(
            patient_id="P006",
            name="孙八",
            gender=Gender.FEMALE,
            birth_date=date(1972, 4, 9),
            insurance_type=InsuranceType.EMPLOYEE,
            insurance_tier="EMPLOYEE_BASIC",
            institution_level="secondary",
            address="杭州市西湖区",
            disease_records=[
                DiseaseRecord(
                    disease_code="CANCER",
                    disease_name="恶性肿瘤",
                    record_date=date(2024, 11, 5),
                    special_outpatient=True,
                    is_active=True,
                    end_date=date(2025, 9, 30),
                    notes="乳腺癌治疗结束",
                ),
                DiseaseRecord(
                    disease_code="CANCER",
                    disease_name="恶性肿瘤",
                    record_date=date(2025, 10, 1),
                    special_outpatient=True,
                    is_active=True,
                    notes="乳腺癌复发，重新备案",
                ),
            ],
        ),
        "P007": Patient(
            patient_id="P007",
            name="周九",
            gender=Gender.MALE,
            birth_date=date(1985, 7, 22),
            insurance_type=InsuranceType.EMPLOYEE,
            insurance_tier="EMPLOYEE_BASIC",
            institution_level="secondary",
            address="杭州市滨江区",
            disease_records=[
                DiseaseRecord(
                    disease_code="GASTRITIS",
                    disease_name="胃炎",
                    record_date=date(2025, 3, 1),
                    special_outpatient=False,
                    is_active=True,
                ),
            ],
        ),
        "P008": Patient(
            patient_id="P008",
            name="吴十",
            gender=Gender.FEMALE,
            birth_date=date(1990, 9, 18),
            insurance_type=InsuranceType.RESIDENT,
            insurance_tier="RESIDENT_BASIC",
            institution_level="secondary",
            address="杭州市上城区",
            disease_records=[
                DiseaseRecord(
                    disease_code="COMMON_COLD",
                    disease_name="感冒",
                    record_date=date(2025, 11, 20),
                    special_outpatient=False,
                    is_active=True,
                    end_date=date(2025, 12, 5),
                ),
            ],
        ),
        "P009": Patient(
            patient_id="P009",
            name="郑十一",
            gender=Gender.MALE,
            birth_date=date(1955, 2, 14),
            insurance_type=InsuranceType.EMPLOYEE,
            insurance_tier="EMPLOYEE_BASIC",
            institution_level="secondary",
            address="杭州市拱墅区",
            disease_records=[
                DiseaseRecord(
                    disease_code="DIABETES",
                    disease_name="糖尿病",
                    record_date=date(2015, 10, 1),
                    special_outpatient=True,
                    is_active=True,
                ),
                DiseaseRecord(
                    disease_code="HYPERTENSION",
                    disease_name="高血压",
                    record_date=date(2018, 5, 20),
                    special_outpatient=True,
                    is_active=True,
                ),
                DiseaseRecord(
                    disease_code="KIDNEY_DIALYSIS",
                    disease_name="透析",
                    record_date=date(2024, 6, 15),
                    special_outpatient=True,
                    is_active=True,
                    notes="糖尿病肾病，规律透析",
                ),
            ],
        ),
        "P010": Patient(
            patient_id="P010",
            name="陈十二",
            gender=Gender.FEMALE,
            birth_date=date(1960, 1, 8),
            insurance_type=InsuranceType.RESIDENT,
            insurance_tier="RESIDENT_BASIC",
            institution_level="secondary",
            address="杭州市下城区",
            disease_records=[
                DiseaseRecord(
                    disease_code="CANCER",
                    disease_name="恶性肿瘤",
                    record_date=date(2025, 4, 1),
                    special_outpatient=True,
                    is_active=True,
                    notes="结直肠癌",
                ),
            ],
        ),
    }


def create_records() -> List[PharmacyRecord]:
    records = []
    rid = 1

    def next_rid() -> str:
        nonlocal rid
        r = f"REC{rid:05d}"
        rid += 1
        return r

    # P001 张三 - 职工，糖尿病+高血压，跨机构长期购药
    for i, month in enumerate(range(1, 13)):
        day = 10 + (i % 3) * 5
        # 社区医院 - 慢性病常规配药
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P001",
            institution_id="INST003",
            transaction_date=date(2025, month, day),
            drug_code="DRUG001",
            drug_name="二甲双胍片",
            quantity=3,
            unit_price=2.50,
            total_amount=7.50,
            disease_code="DIABETES",
            status=RecordStatus.NORMAL,
            notes="糖尿病常规用药",
        ))
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P001",
            institution_id="INST003",
            transaction_date=date(2025, month, day),
            drug_code="DRUG002",
            drug_name="氨氯地平片",
            quantity=2,
            unit_price=18.00,
            total_amount=36.00,
            disease_code="HYPERTENSION",
            status=RecordStatus.NORMAL,
            notes="高血压常规用药",
        ))
        # 年中去大医院配新药
        if month in [3, 6, 9, 12]:
            records.append(PharmacyRecord(
                record_id=next_rid(),
                patient_id="P001",
                institution_id="INST001",
                transaction_date=date(2025, month, 20),
                drug_code="DRUG003",
                drug_name="格列美脲片",
                quantity=1,
                unit_price=32.00,
                total_amount=32.00,
                disease_code="DIABETES",
                status=RecordStatus.NORMAL,
            ))

    # P002 李四 - 职工，肺癌靶向治疗
    target_dates = [
        (1, 15), (2, 15), (3, 15), (4, 15), (5, 15), (6, 15),
        (7, 15), (8, 15), (9, 15), (10, 15), (11, 15), (12, 15),
    ]
    for month, day in target_dates:
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P002",
            institution_id="INST004",
            transaction_date=date(2025, month, day),
            drug_code="DRUG008",
            drug_name="吉非替尼片",
            quantity=1,
            unit_price=2280.00,
            total_amount=2280.00,
            disease_code="CANCER",
            status=RecordStatus.NORMAL,
            notes="靶向治疗按月配药",
        ))
    # 6月出现耐药，换用新药，退费一笔
    refund_date = date(2025, 6, 18)
    orig_rec_id = next_rid()
    records.append(PharmacyRecord(
        record_id=orig_rec_id,
        patient_id="P002",
        institution_id="INST004",
        transaction_date=refund_date,
        drug_code="DRUG008",
        drug_name="吉非替尼片",
        quantity=1,
        unit_price=2280.00,
        total_amount=2280.00,
        disease_code="CANCER",
        status=RecordStatus.NORMAL,
    ))
    # 退费
    records.append(PharmacyRecord(
        record_id=next_rid(),
        patient_id="P002",
        institution_id="INST004",
        transaction_date=date(2025, 6, 19),
        drug_code="DRUG008",
        drug_name="吉非替尼片",
        quantity=1,
        unit_price=2280.00,
        total_amount=2280.00,
        disease_code="CANCER",
        status=RecordStatus.REFUND,
        related_record_id=orig_rec_id,
        is_refund=True,
        notes="耐药退费",
    ))
    # 换用阿美替尼
    for month in [7, 8, 9, 10, 11, 12]:
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P002",
            institution_id="INST004",
            transaction_date=date(2025, month, 20),
            drug_code="DRUG009",
            drug_name="阿美替尼片",
            quantity=1,
            unit_price=3560.00,
            total_amount=3560.00,
            disease_code="CANCER",
            status=RecordStatus.NORMAL,
            notes="换药后靶向治疗",
        ))

    # P003 王五 - 居民，高血压，多机构
    for month in range(1, 13):
        # 年初1-3月在社区，后来嫌远改去二级医院
        if month <= 3:
            inst = "INST003"
        else:
            inst = "INST002"
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P003",
            institution_id=inst,
            transaction_date=date(2025, month, 5),
            drug_code="DRUG002",
            drug_name="氨氯地平片",
            quantity=4,
            unit_price=18.00,
            total_amount=72.00,
            disease_code="HYPERTENSION",
            status=RecordStatus.NORMAL,
        ))
        if month in [3, 9]:
            records.append(PharmacyRecord(
                record_id=next_rid(),
                patient_id="P003",
                institution_id="INST001",
                transaction_date=date(2025, month, 22),
                drug_code="DRUG015",
                drug_name="阿托伐他汀钙片",
                quantity=2,
                unit_price=68.00,
                total_amount=136.00,
                disease_code="HYPERTENSION",
                status=RecordStatus.NORMAL,
                notes="复查加药",
            ))

    # P004 赵六 - 居民，学生，偶尔感冒，无备案
    cold_visits = [
        (1, 20, "DRUG005", 1, 25.00, None),
        (1, 20, "DRUG007", 2, 15.00, None),
        (4, 10, "DRUG005", 1, 25.00, "COMMON_COLD"),
        (8, 5, "DRUG007", 1, 15.00, None),
        (8, 5, "DRUG013", 1, 38.00, None),
        (12, 18, "DRUG005", 2, 25.00, "COMMON_COLD"),
    ]
    for month, day, dcode, qty, price, dcode_disease in cold_visits:
        drug = create_drugs()[dcode]
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P004",
            institution_id="INST005",
            transaction_date=date(2025, month, day),
            drug_code=dcode,
            drug_name=drug.drug_name,
            quantity=qty,
            unit_price=price,
            total_amount=qty * price,
            disease_code=dcode_disease,
            status=RecordStatus.NORMAL,
        ))

    # P005 钱七 - 居民，糖尿病但未备案门诊特病
    for month in range(1, 13):
        # 按普通门诊购药，因为没备案
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P005",
            institution_id="INST002",
            transaction_date=date(2025, month, 8),
            drug_code="DRUG001",
            drug_name="二甲双胍片",
            quantity=5,
            unit_price=2.50,
            total_amount=12.50,
            disease_code="DIABETES",
            status=RecordStatus.NORMAL,
            notes="糖尿病未备案特殊门诊",
        ))
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P005",
            institution_id="INST002",
            transaction_date=date(2025, month, 8),
            drug_code="DRUG006",
            drug_name="奥美拉唑肠溶胶囊",
            quantity=1,
            unit_price=28.00,
            total_amount=28.00,
            disease_code="GASTRITIS",
            status=RecordStatus.NORMAL,
        ))
    # 年底配一次氨基酸
    records.append(PharmacyRecord(
        record_id=next_rid(),
        patient_id="P005",
        institution_id="INST001",
        transaction_date=date(2025, 12, 28),
        drug_code="DRUG012",
        drug_name="复方氨基酸注射液",
        quantity=3,
        unit_price=180.00,
        total_amount=540.00,
        disease_code="DIABETES",
        status=RecordStatus.NORMAL,
        notes="营养支持",
    ))

    # P006 孙八 - 职工，乳腺癌备案变更（10月复发重新备案）
    for month in range(1, 10):
        # 1-9月原备案，9月30日结束
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P006",
            institution_id="INST004",
            transaction_date=date(2025, month, 12),
            drug_code="DRUG010",
            drug_name="厄洛替尼片",
            quantity=1,
            unit_price=4200.00,
            total_amount=4200.00,
            disease_code="CANCER",
            status=RecordStatus.NORMAL,
            notes="乳腺癌术后辅助治疗",
        ))
    # 10月重新备案后换奥希替尼（DRUG011）
    for month in [10, 11, 12]:
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P006",
            institution_id="INST004",
            transaction_date=date(2025, month, 18),
            drug_code="DRUG011",
            drug_name="奥希替尼片",
            quantity=1,
            unit_price=5180.00,
            total_amount=5180.00,
            disease_code="CANCER",
            status=RecordStatus.NORMAL,
            notes="复发后重新备案，换药",
        ))

    # P007 周九 - 职工，胃炎，偶尔购药，有一次退费
    records.append(PharmacyRecord(
        record_id=next_rid(),
        patient_id="P007",
        institution_id="INST005",
        transaction_date=date(2025, 2, 14),
        drug_code="DRUG006",
        drug_name="奥美拉唑肠溶胶囊",
        quantity=2,
        unit_price=28.00,
        total_amount=56.00,
        disease_code="GASTRITIS",
        status=RecordStatus.NORMAL,
    ))
    records.append(PharmacyRecord(
        record_id=next_rid(),
        patient_id="P007",
        institution_id="INST005",
        transaction_date=date(2025, 5, 8),
        drug_code="DRUG006",
        drug_name="奥美拉唑肠溶胶囊",
        quantity=1,
        unit_price=28.00,
        total_amount=28.00,
        disease_code="GASTRITIS",
        status=RecordStatus.NORMAL,
    ))
    # 11月配了氯吡格雷，出现不适退费
    refund_orig = next_rid()
    records.append(PharmacyRecord(
        record_id=refund_orig,
        patient_id="P007",
        institution_id="INST001",
        transaction_date=date(2025, 11, 5),
        drug_code="DRUG014",
        drug_name="氯吡格雷片",
        quantity=2,
        unit_price=98.00,
        total_amount=196.00,
        status=RecordStatus.NORMAL,
    ))
    records.append(PharmacyRecord(
        record_id=next_rid(),
        patient_id="P007",
        institution_id="INST001",
        transaction_date=date(2025, 11, 7),
        drug_code="DRUG014",
        drug_name="氯吡格雷片",
        quantity=2,
        unit_price=98.00,
        total_amount=196.00,
        status=RecordStatus.REFUND,
        related_record_id=refund_orig,
        is_refund=True,
        notes="药物过敏退费",
    ))
    records.append(PharmacyRecord(
        record_id=next_rid(),
        patient_id="P007",
        institution_id="INST002",
        transaction_date=date(2025, 12, 20),
        drug_code="DRUG006",
        drug_name="奥美拉唑肠溶胶囊",
        quantity=3,
        unit_price=28.00,
        total_amount=84.00,
        disease_code="GASTRITIS",
        status=RecordStatus.NORMAL,
    ))

    # P008 吴十 - 居民，年轻，感冒一次
    records.append(PharmacyRecord(
        record_id=next_rid(),
        patient_id="P008",
        institution_id="INST003",
        transaction_date=date(2025, 11, 22),
        drug_code="DRUG005",
        drug_name="阿莫西林胶囊",
        quantity=1,
        unit_price=25.00,
        total_amount=25.00,
        disease_code="COMMON_COLD",
        status=RecordStatus.NORMAL,
    ))
    records.append(PharmacyRecord(
        record_id=next_rid(),
        patient_id="P008",
        institution_id="INST003",
        transaction_date=date(2025, 11, 22),
        drug_code="DRUG007",
        drug_name="布洛芬缓释胶囊",
        quantity=1,
        unit_price=15.00,
        total_amount=15.00,
        disease_code="COMMON_COLD",
        status=RecordStatus.NORMAL,
    ))

    # P009 郑十一 - 职工，糖尿病+高血压+透析，高自付
    for month in range(1, 13):
        # 每月糖尿病药
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P009",
            institution_id="INST001",
            transaction_date=date(2025, month, 3),
            drug_code="DRUG001",
            drug_name="二甲双胍片",
            quantity=4,
            unit_price=2.50,
            total_amount=10.00,
            disease_code="DIABETES",
            status=RecordStatus.NORMAL,
        ))
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P009",
            institution_id="INST001",
            transaction_date=date(2025, month, 3),
            drug_code="DRUG003",
            drug_name="格列美脲片",
            quantity=2,
            unit_price=32.00,
            total_amount=64.00,
            disease_code="DIABETES",
            status=RecordStatus.NORMAL,
        ))
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P009",
            institution_id="INST001",
            transaction_date=date(2025, month, 3),
            drug_code="DRUG002",
            drug_name="氨氯地平片",
            quantity=3,
            unit_price=18.00,
            total_amount=54.00,
            disease_code="HYPERTENSION",
            status=RecordStatus.NORMAL,
        ))
        # 透析每2周1次
        for week in [1, 2, 3, 4]:
            records.append(PharmacyRecord(
                record_id=next_rid(),
                patient_id="P009",
                institution_id="INST001",
                transaction_date=date(2025, month, 3 + (week - 1) * 7),
                drug_code="DRUG012",
                drug_name="复方氨基酸注射液",
                quantity=2,
                unit_price=180.00,
                total_amount=360.00,
                disease_code="KIDNEY_DIALYSIS",
                status=RecordStatus.NORMAL,
                notes="透析用营养",
            ))

    # P010 陈十二 - 居民，结直肠癌，靶向治疗，年度高花费
    for month in range(4, 13):
        records.append(PharmacyRecord(
            record_id=next_rid(),
            patient_id="P010",
            institution_id="INST004",
            transaction_date=date(2025, month, 15),
            drug_code="DRUG010",
            drug_name="厄洛替尼片",
            quantity=1,
            unit_price=4200.00,
            total_amount=4200.00,
            disease_code="CANCER",
            status=RecordStatus.NORMAL,
            notes="结直肠癌靶向治疗",
        ))
    # 8月额外开了免疫营养
    records.append(PharmacyRecord(
        record_id=next_rid(),
        patient_id="P010",
        institution_id="INST004",
        transaction_date=date(2025, 8, 20),
        drug_code="DRUG012",
        drug_name="复方氨基酸注射液",
        quantity=5,
        unit_price=180.00,
        total_amount=900.00,
        disease_code="CANCER",
        status=RecordStatus.NORMAL,
        notes="化疗后营养支持",
    ))
    # 12月一次配了2盒（备货过年）
    records.append(PharmacyRecord(
        record_id=next_rid(),
        patient_id="P010",
        institution_id="INST004",
        transaction_date=date(2025, 12, 28),
        drug_code="DRUG010",
        drug_name="厄洛替尼片",
        quantity=1,
        unit_price=4200.00,
        total_amount=4200.00,
        disease_code="CANCER",
        status=RecordStatus.NORMAL,
        notes="春节提前配药",
    ))

    return records


def get_all_sample_data():
    old_policy, new_policy = create_policies()
    drugs = create_drugs()
    institutions = create_institutions()
    patients = create_patients()
    records = create_records()
    return old_policy, new_policy, drugs, institutions, patients, records


def get_all_sample_data_multi_policy():
    all_policies = create_all_policies()
    drugs = create_drugs()
    institutions = create_institutions()
    patients = create_patients()
    records = create_records()
    return all_policies, drugs, institutions, patients, records
