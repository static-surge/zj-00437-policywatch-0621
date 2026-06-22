#!/usr/bin/env python3
import unittest
from datetime import date
from typing import Dict, List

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
    SingleCalculationResult,
    FundChangeBreakdown,
)
from engine import ReimbursementEngine, MultiPolicySimulator
from analysis import MultiPolicyAnalysisAggregator, AnalysisAggregator


def _round2(x: float) -> float:
    return round(x, 2)


class TestRefundAndCrossInstitutionFlow(unittest.TestCase):
    """业务场景验证：同一患者 正常购药 → 退费 → 跨机构购药

    分别在 基线政策、新政策、备选政策 下运行，
    断言：逐笔明细、年度累计、患者汇总、药品排行榜、异常波动、主报告 基金支出变化保持一致。
    """

    @classmethod
    def setUpClass(cls):
        cls.drugs = cls._create_drugs()
        cls.institutions = cls._create_institutions()
        cls.patients = cls._create_patients()
        cls.records = cls._create_records()
        cls.policies = cls._create_three_policies()
        cls.policy_id_to_name = {p.policy_id: p.name for p in cls.policies}

    @staticmethod
    def _create_drugs() -> Dict[str, DrugInfo]:
        return {
            "DRUG_A": DrugInfo(
                drug_code="DRUG_A",
                drug_name="二甲双胍片",
                is_insured=True,
                is_separate_pay=False,
                is_chronic_drug=True,
                price_per_unit=30.0,
                unit="盒",
                category="慢性病用药",
            ),
            "DRUG_B": DrugInfo(
                drug_code="DRUG_B",
                drug_name="吉非替尼片",
                is_insured=True,
                is_separate_pay=True,
                is_special_drug=True,
                price_per_unit=2000.0,
                unit="盒",
                category="抗肿瘤靶向药",
            ),
        }

    @staticmethod
    def _create_institutions() -> Dict[str, Institution]:
        return {
            "INST_SEC": Institution(
                institution_id="INST_SEC",
                institution_name="市第二医院",
                level="secondary",
            ),
            "INST_TER": Institution(
                institution_id="INST_TER",
                institution_name="省人民医院",
                level="tertiary",
            ),
        }

    @staticmethod
    def _create_patients() -> Dict[str, Patient]:
        return {
            "PAT_001": Patient(
                patient_id="PAT_001",
                name="王测试",
                gender=Gender.MALE,
                birth_date=date(1970, 6, 15),
                insurance_type=InsuranceType.EMPLOYEE,
                insurance_tier="EMPLOYEE_BASIC",
                disease_records=[
                    DiseaseRecord(
                        disease_code="DIABETES",
                        disease_name="糖尿病",
                        record_date=date(2020, 1, 1),
                        special_outpatient=True,
                        is_active=True,
                    ),
                ],
            ),
        }

    @staticmethod
    def _create_records() -> List[PharmacyRecord]:
        """构建场景：
        1. 第1天 在二级医院 正常购药（二甲双胍 5盒，总额150）
        2. 第3天 在同一家医院 全额退费（关联第1笔）
        3. 第7天 跨机构到三级医院 再次购药（二甲双胍 8盒，总额240）
        4. 第10天 在二级医院 购靶向药 1盒（单独支付，总额2000，糖尿病门诊特病）
        """
        records = []

        rec1 = PharmacyRecord(
            record_id="REC_001",
            patient_id="PAT_001",
            institution_id="INST_SEC",
            transaction_date=date(2025, 1, 5),
            drug_code="DRUG_A",
            drug_name="二甲双胍片",
            quantity=5,
            unit_price=30.0,
            total_amount=150.0,
            disease_code="DIABETES",
            status=RecordStatus.NORMAL,
            notes="首次购药",
        )
        records.append(rec1)

        rec2 = PharmacyRecord(
            record_id="REC_002",
            patient_id="PAT_001",
            institution_id="INST_SEC",
            transaction_date=date(2025, 1, 7),
            drug_code="DRUG_A",
            drug_name="二甲双胍片",
            quantity=5,
            unit_price=30.0,
            total_amount=150.0,
            disease_code="DIABETES",
            status=RecordStatus.REFUND,
            related_record_id="REC_001",
            is_refund=True,
            notes="药品不适，全额退费",
        )
        records.append(rec2)

        rec3 = PharmacyRecord(
            record_id="REC_003",
            patient_id="PAT_001",
            institution_id="INST_TER",
            transaction_date=date(2025, 1, 12),
            drug_code="DRUG_A",
            drug_name="二甲双胍片",
            quantity=8,
            unit_price=30.0,
            total_amount=240.0,
            disease_code="DIABETES",
            status=RecordStatus.NORMAL,
            notes="跨机构到三甲医院购药",
        )
        records.append(rec3)

        rec4 = PharmacyRecord(
            record_id="REC_004",
            patient_id="PAT_001",
            institution_id="INST_SEC",
            transaction_date=date(2025, 2, 10),
            drug_code="DRUG_B",
            drug_name="吉非替尼片",
            quantity=1,
            unit_price=2000.0,
            total_amount=2000.0,
            disease_code="DIABETES",
            status=RecordStatus.NORMAL,
            notes="门诊特病单独支付药",
        )
        records.append(rec4)

        return records

    @staticmethod
    def _create_three_policies() -> List[Policy]:
        """三套政策：基线（旧）、新政策、备选方案
        - 基线：起付线500，二级报销70%，三级65%，单独支付80%，特病起付300、比例80%、限额2万
        - 新政策：起付线400，二级75%，三级70%，单独支付85%，特病起付200、比例85%、限额3万
        - 备选：起付线300，二级80%，三级75%，单独支付90%，特病起付100、比例90%、限额5万
        """
        disease_catalog = {
            "DIABETES": {"name": "糖尿病", "special": True},
        }

        def _make_tier(deductible, sec_rate, ter_rate, sep_rate, sp_deduct, sp_rate, sp_limit):
            return InsuranceTier(
                insurance_type=InsuranceType.EMPLOYEE,
                name="职工医保",
                deductible=deductible,
                reimbursement_rate_primary=sec_rate + 0.05,
                reimbursement_rate_secondary=sec_rate,
                reimbursement_rate_tertiary=ter_rate,
                annual_limit=50000.0,
                separate_pay_drugs=["DRUG_B"],
                separate_pay_rate=sep_rate,
                outpatient_special_deductible=sp_deduct,
                outpatient_special_rate=sp_rate,
                outpatient_special_limit=sp_limit,
            )

        baseline = Policy(
            policy_id="POL_BASELINE",
            name="基线政策（旧）",
            effective_date=date(2025, 1, 1),
            tiers={
                "EMPLOYEE_BASIC": _make_tier(500, 0.70, 0.65, 0.80, 300, 0.80, 20000),
            },
            disease_catalog=disease_catalog,
        )

        new_policy = Policy(
            policy_id="POL_NEW",
            name="新政策",
            effective_date=date(2025, 1, 1),
            tiers={
                "EMPLOYEE_BASIC": _make_tier(400, 0.75, 0.70, 0.85, 200, 0.85, 30000),
            },
            disease_catalog=disease_catalog,
        )

        alt_policy = Policy(
            policy_id="POL_ALT",
            name="备选政策",
            effective_date=date(2025, 1, 1),
            tiers={
                "EMPLOYEE_BASIC": _make_tier(300, 0.80, 0.75, 0.90, 100, 0.90, 50000),
            },
            disease_catalog=disease_catalog,
        )

        return [baseline, new_policy, alt_policy]

    def _run_single_policy(self, policy: Policy):
        """运行单政策计算，返回 (results_by_patient, engine)"""
        engine = ReimbursementEngine(policy, self.drugs, self.institutions)
        results = engine.calculate_all(self.patients, self.records)
        return results, engine

    def _run_multi_policy(self):
        """运行多政策模拟器，返回 all_results"""
        sim = MultiPolicySimulator(self.policies, self.drugs, self.institutions)
        sim.load_data(self.patients, self.records)
        return sim.run_simulation()

    def _build_aggregator(self):
        disease_name_map = {
            code: info["name"]
            for code, info in self.policies[0].disease_catalog.items()
        }
        return MultiPolicyAnalysisAggregator(
            patients=self.patients,
            records=self.records,
            drugs=self.drugs,
            institutions=self.institutions,
            disease_name_map=disease_name_map,
            policy_id_to_name=self.policy_id_to_name,
            baseline_policy_id=self.policies[0].policy_id,
        )

    # ====== 测试1：逐笔明细 自洽 ======
    def test_01_record_level_self_consistency(self):
        """逐笔明细：自付 + 基金 == 总额；退费记录与原记录金额相反"""
        for policy in self.policies:
            results, _ = self._run_single_policy(policy)
            p_results = results.get("PAT_001", {})

            with self.subTest(policy=policy.name):
                for rec_id, r in p_results.items():
                    self.assertAlmostEqual(
                        r.self_amount + r.fund_amount,
                        r.total_amount,
                        places=2,
                        msg=f"{rec_id}: 自付+基金 应等于总额",
                    )

                rec001 = p_results["REC_001"]
                rec002 = p_results["REC_002"]

                self.assertTrue(rec002.is_refund, "REC_002 应为退费记录")
                self.assertAlmostEqual(
                    rec002.total_amount,
                    -rec001.total_amount,
                    places=2,
                    msg="退费总额应与原记录相反",
                )
                self.assertAlmostEqual(
                    rec002.self_amount,
                    -rec001.self_amount,
                    places=2,
                    msg="退费自付应与原记录相反",
                )
                self.assertAlmostEqual(
                    rec002.fund_amount,
                    -rec001.fund_amount,
                    places=2,
                    msg="退费基金应与原记录相反",
                )

    # ====== 测试2：年度累计 与 逐笔求和 一致 ======
    def test_02_annual_accumulation_matches_sum(self):
        """年度累计：基金支付总额 == 各笔记录基金之和；机构维度也一致"""
        for policy in self.policies:
            results, engine = self._run_single_policy(policy)

            with self.subTest(policy=policy.name):
                accum = engine._get_accumulation("PAT_001", 2025)

                sum_fund = 0.0
                sum_self = 0.0
                sum_total = 0.0
                inst_fund_check = {}
                inst_total_check = {}

                p_results = results.get("PAT_001", {})
                for rec in self.records:
                    r = p_results.get(rec.record_id)
                    if r:
                        sum_fund += r.fund_amount
                        sum_self += r.self_amount
                        sum_total += r.total_amount

                        inst_fund_check[rec.institution_id] = (
                            inst_fund_check.get(rec.institution_id, 0.0) + r.fund_amount
                        )
                        inst_total_check[rec.institution_id] = (
                            inst_total_check.get(rec.institution_id, 0.0) + r.total_amount
                        )

                self.assertAlmostEqual(accum.fund_paid, sum_fund, places=2,
                                       msg="年度累计基金应等于逐笔基金之和")
                self.assertAlmostEqual(accum.self_paid, sum_self, places=2,
                                       msg="年度累计自付应等于逐笔自付之和")
                self.assertAlmostEqual(accum.total_amount, sum_total, places=2,
                                       msg="年度累计总额应等于逐笔总额之和")

                for inst_id, expected_fund in inst_fund_check.items():
                    self.assertAlmostEqual(
                        accum.institution_fund.get(inst_id, 0.0),
                        expected_fund,
                        places=2,
                        msg=f"机构 {inst_id} 累计基金不符",
                    )

    # ====== 测试3：患者汇总 与 逐笔 一致 ======
    def test_03_patient_summary_matches_records(self):
        """患者汇总：总自付、总基金、基金变化分解 与 逐笔求和 一致"""
        all_results = self._run_multi_policy()
        aggregator = self._build_aggregator()
        patient_summaries = aggregator.build_patient_summaries(all_results)

        self.assertEqual(len(patient_summaries), 1)
        ps = patient_summaries[0]
        self.assertEqual(ps.patient_id, "PAT_001")

        baseline_pid = self.policies[0].policy_id
        baseline_results = all_results[baseline_pid]["PAT_001"]

        # 基线自付/基金应等于逐笔之和
        sum_baseline_self = 0.0
        sum_baseline_fund = 0.0
        for rec in self.records:
            r = baseline_results.get(rec.record_id)
            if r:
                sum_baseline_self += r.self_amount
                sum_baseline_fund += r.fund_amount

        self.assertAlmostEqual(ps.baseline_total_self, _round2(sum_baseline_self), places=2,
                               msg="患者汇总基线自付与逐笔求和不符")
        self.assertAlmostEqual(ps.baseline_total_fund, _round2(sum_baseline_fund), places=2,
                               msg="患者汇总基线基金与逐笔求和不符")

        # 各政策方案的基金变化 == 方案基金 - 基线基金
        for policy in self.policies[1:]:
            pid = policy.policy_id
            pm = ps.policy_metrics.get(pid)
            self.assertIsNotNone(pm, f"缺少 {policy.name} 的患者指标")

            policy_results = all_results[pid]["PAT_001"]
            sum_policy_fund = sum(
                r.fund_amount for r in policy_results.values()
            )
            expected_diff = sum_policy_fund - sum_baseline_fund

            self.assertAlmostEqual(
                pm.fund_vs_baseline_diff,
                _round2(expected_diff),
                places=2,
                msg=f"{policy.name}: 患者汇总基金变化与逐笔计算不符",
            )

            # 基金变化因素分解 total 应等于基金变化
            bd = ps.policy_fund_breakdown.get(pid)
            if bd:
                self.assertAlmostEqual(
                    bd.total,
                    _round2(expected_diff),
                    places=2,
                    msg=f"{policy.name}: 患者基金因素分解总和 != 基金变化",
                )

    # ====== 测试4：药品排行榜 基金支出 与 逐笔 一致 ======
    def test_04_drug_summary_matches_records(self):
        """药品排行榜：每个药品的基线基金、各方案基金、基金变化 与 逐笔求和一致"""
        all_results = self._run_multi_policy()
        aggregator = self._build_aggregator()
        drug_summaries = aggregator.build_drug_summaries(all_results)

        baseline_pid = self.policies[0].policy_id

        drug_map = {d.drug_code: d for d in drug_summaries}

        for drug_code in ["DRUG_A", "DRUG_B"]:
            self.assertIn(drug_code, drug_map, f"药品 {drug_code} 应在排行榜中")

        for drug_code in ["DRUG_A", "DRUG_B"]:
            ds = drug_map[drug_code]

            expected_baseline_fund = 0.0
            policy_expected_fund = {}
            for policy in self.policies:
                pid = policy.policy_id
                p_results = all_results[pid]["PAT_001"]
                total = 0.0
                for rec in self.records:
                    if rec.drug_code == drug_code:
                        r = p_results.get(rec.record_id)
                        if r:
                            total += r.fund_amount
                if pid == baseline_pid:
                    expected_baseline_fund = total
                else:
                    policy_expected_fund[pid] = total

            with self.subTest(drug=drug_code):
                self.assertAlmostEqual(
                    ds.baseline_fund, _round2(expected_baseline_fund), places=2,
                    msg=f"{drug_code} 基线基金不符",
                )

                for policy in self.policies[1:]:
                    pid = policy.policy_id
                    actual_fund = ds.policy_fund.get(pid, 0.0)
                    expected_fund = policy_expected_fund.get(pid, 0.0)
                    self.assertAlmostEqual(
                        actual_fund, _round2(expected_fund), places=2,
                        msg=f"{drug_code} @ {policy.name} 基金不符",
                    )

                    actual_diff = ds.policy_fund_diff.get(pid, 0.0)
                    expected_diff = expected_fund - expected_baseline_fund
                    self.assertAlmostEqual(
                        actual_diff, _round2(expected_diff), places=2,
                        msg=f"{drug_code} @ {policy.name} 基金变化不符",
                    )

                    bd = ds.policy_fund_breakdown.get(pid)
                    if bd and abs(expected_diff) > 0.01:
                        self.assertAlmostEqual(
                            bd.total,
                            _round2(expected_diff),
                            places=2,
                            msg=f"{drug_code} @ {policy.name} 基金因素分解总和 != 基金变化",
                        )

    # ====== 测试5：主报告 基金总支出 与 患者汇总求和 一致 ======
    def test_05_final_report_fund_matches_patient_sum(self):
        """主报告：总基金新增支出 == 所有患者基金变化之和 == 药品基金变化之和"""
        all_results = self._run_multi_policy()
        aggregator = self._build_aggregator()
        report = aggregator.build_final_report(all_results)

        patient_summaries = aggregator.build_patient_summaries(all_results)
        drug_summaries = aggregator.build_drug_summaries(all_results)

        baseline_pid = self.policies[0].policy_id

        for policy in self.policies[1:]:
            pid = policy.policy_id
            pm = report.policy_metrics.get(pid)
            self.assertIsNotNone(pm, f"缺少 {policy.name} 的政策指标")

            patient_sum_fund_diff = sum(
                ps.policy_metrics[pid].fund_vs_baseline_diff
                for ps in patient_summaries
                if pid in ps.policy_metrics
            )

            drug_sum_fund_diff = sum(
                ds.policy_fund_diff.get(pid, 0.0) for ds in drug_summaries
            )

            with self.subTest(policy=policy.name):
                self.assertAlmostEqual(
                    pm.total_fund_vs_baseline,
                    _round2(patient_sum_fund_diff),
                    places=2,
                    msg="主报告基金新增 != 患者汇总基金变化之和",
                )
                self.assertAlmostEqual(
                    pm.total_fund_vs_baseline,
                    _round2(drug_sum_fund_diff),
                    places=2,
                    msg="主报告基金新增 != 药品排行榜基金变化之和",
                )

    # ====== 测试6：异常波动 与 基金变化幅度匹配 ======
    def test_06_abnormal_fluctuation_consistency(self):
        """异常波动：被标记为异常的患者，其基金变化幅度应超过阈值（50%）或自付降幅超40%"""
        all_results = self._run_multi_policy()
        aggregator = self._build_aggregator()
        patient_summaries = aggregator.build_patient_summaries(all_results)

        baseline_pid = self.policies[0].policy_id

        for ps in patient_summaries:
            if ps.abnormal_fluctuation:
                has_big_change = False
                for policy in self.policies[1:]:
                    pid = policy.policy_id
                    pm = ps.policy_metrics.get(pid)
                    if not pm:
                        continue
                    if ps.baseline_total_fund > 300 and ps.baseline_total_fund > 0:
                        pct_change = pm.fund_vs_baseline_diff / ps.baseline_total_fund
                        if abs(pct_change) > 0.5:
                            has_big_change = True
                            break
                    if pm.self_reduction_rate > 0.4:
                        has_big_change = True
                        break

                self.assertTrue(
                    has_big_change or ps.refund_amount > 500 or ps.self_diff_range > 2000,
                    f"患者 {ps.patient_name} 被标记异常，但未发现超过阈值的变化",
                )

    # ====== 测试7：多政策并行结果 与 单政策串行结果 一致 ======
    def test_07_multi_policy_equals_single_policy(self):
        """多政策模拟器结果应与逐政策单独计算结果完全一致"""
        all_results_multi = self._run_multi_policy()

        for policy in self.policies:
            pid = policy.policy_id
            single_results, _ = self._run_single_policy(policy)
            multi_results = all_results_multi.get(pid, {})

            with self.subTest(policy=policy.name):
                self.assertEqual(
                    set(single_results.keys()),
                    set(multi_results.keys()),
                    "多政策与单政策计算的患者集合不同",
                )

                for pat_id in single_results:
                    single_p = single_results[pat_id]
                    multi_p = multi_results.get(pat_id, {})

                    self.assertEqual(
                        set(single_p.keys()),
                        set(multi_p.keys()),
                        f"患者 {pat_id} 的记录数不一致",
                    )

                    for rec_id in single_p:
                        s_r = single_p[rec_id]
                        m_r = multi_p[rec_id]
                        self.assertAlmostEqual(
                            s_r.fund_amount, m_r.fund_amount, places=2,
                            msg=f"{rec_id} 基金金额不一致",
                        )
                        self.assertAlmostEqual(
                            s_r.self_amount, m_r.self_amount, places=2,
                            msg=f"{rec_id} 自付金额不一致",
                        )

    # ====== 测试8：退费后年度累计正确归零（针对被冲销的那笔） ======
    def test_08_refund_resets_accumulation_correctly(self):
        """退费后，起付线、基金支付等累计应正确回退"""
        for policy in self.policies:
            results, engine = self._run_single_policy(policy)
            p_results = results["PAT_001"]

            with self.subTest(policy=policy.name):
                rec1 = p_results["REC_001"]
                rec2 = p_results["REC_002"]

                self.assertTrue(rec2.is_refund)

                self.assertAlmostEqual(
                    rec2.deductible_applied,
                    -rec1.deductible_applied,
                    places=2,
                    msg="退费的起付线应用额应与原记录相反",
                )
                self.assertAlmostEqual(
                    rec2.special_fund_applied,
                    -rec1.special_fund_applied,
                    places=2,
                    msg="退费的特病基金应与原记录相反",
                )
                self.assertAlmostEqual(
                    rec2.separate_pay_applied,
                    -rec1.separate_pay_applied,
                    places=2,
                    msg="退费的单独支付基金应与原记录相反",
                )

    # ====== 测试9：跨机构购药 机构级累计分别统计 ======
    def test_09_cross_institution_accumulation_separate(self):
        """跨机构购药：二级医院 和 三级医院 的累计基金应分别统计，且总和等于总基金"""
        for policy in self.policies:
            results, engine = self._run_single_policy(policy)
            accum = engine._get_accumulation("PAT_001", 2025)

            with self.subTest(policy=policy.name):
                sec_fund = accum.institution_fund.get("INST_SEC", 0.0)
                ter_fund = accum.institution_fund.get("INST_TER", 0.0)

                self.assertAlmostEqual(
                    sec_fund + ter_fund,
                    accum.fund_paid,
                    places=2,
                    msg="各机构基金之和应等于总基金",
                )

                inst_list = ["INST_SEC", "INST_TER"]
                for iid in inst_list:
                    self.assertIn(iid, accum.institution_totals,
                                  f"机构 {iid} 应在累计字典中")

    # ====== 测试10：三套政策排序的合理性 ======
    def test_10_policy_ranking_reasonable(self):
        """备选政策优惠力度最大 → 基金新增最多 → 受益率最高"""
        all_results = self._run_multi_policy()
        aggregator = self._build_aggregator()
        report = aggregator.build_final_report(all_results)

        baseline_pid = self.policies[0].policy_id
        new_pid = self.policies[1].policy_id
        alt_pid = self.policies[2].policy_id

        new_metrics = report.policy_metrics[new_pid]
        alt_metrics = report.policy_metrics[alt_pid]

        self.assertGreater(
            alt_metrics.total_fund_vs_baseline,
            new_metrics.total_fund_vs_baseline,
            "备选政策更优惠，基金新增应大于新政策",
        )
        self.assertGreaterEqual(
            alt_metrics.beneficiary_rate,
            new_metrics.beneficiary_rate - 0.001,
            "备选政策受益率不应低于新政策（容差0.1%）",
        )
        self.assertGreaterEqual(
            alt_metrics.avg_self_reduction,
            new_metrics.avg_self_reduction - 0.001,
            "备选政策平均自付降幅不应低于新政策（容差0.1%）",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
