"""신용 분석 엔진"""
from datetime import datetime, timedelta
from typing import List
from ..models.credit_score import CreditScoreInfo, CreditScore
from ..models.credit_analysis import (
    CreditAnalysis,
    CreditAnalysisWithScenarios,
    CreditImprovementScore,
    RiskFactor,
    ImprovementPoint,
    DebtInfo,
    MyDataAnalysisRequest,
    StoredDataAnalysisRequest,
    ScenarioResult,
    ScenarioComparison,
)
from ..models.user_data import MyDataConsent, SpendingOptimizationPlan, SavedUserData
from .credit_score_service import CreditScoreService
from .mydata_service import MyDataService
from .public_data_service import PublicDataService


class CreditAnalysisEngine:
    """종합 신용 분석 엔진"""

    def __init__(self):
        self.credit_score_service = CreditScoreService()
        self.mydata_service = MyDataService()
        self.public_data_service = PublicDataService()

    async def analyze_comprehensive_credit(
        self,
        request: MyDataAnalysisRequest
    ) -> CreditAnalysis:
        """종합 신용 분석"""
        # 1. 신용점수 정보 (이미 제공되었거나 조회)
        credit_score_info = request.credit_score_info
        if not credit_score_info:
            # credit_score_info가 없으면 조회
            from ..models.credit_score import CreditScoreRequest
            score_request = CreditScoreRequest(user_id=request.user_id)
            credit_score_info = await self.credit_score_service.get_credit_score(score_request)

            # 사용자 입력 요청이 반환된 경우 처리 필요
            if not isinstance(credit_score_info, CreditScoreInfo):
                raise ValueError("신용점수 정보가 필요합니다")

        # 2. 마이데이터 정보 조회
        consent = MyDataConsent(**request.consent)

        # 3. 부채 정보 분석
        debt_info = await self._analyze_debt_info(request.user_id, consent)

        # 4. 신용 개선 가능성 점수 평가
        credit_improvement = self._evaluate_credit_improvement(
            credit_score_info,
            debt_info
        )

        # 5. 위험 요소 식별
        risk_factors = self._identify_risk_factors(
            credit_score_info,
            debt_info,
            consent,
            request.user_id
        )

        # 6. 개선 포인트 도출
        improvement_points = await self._generate_improvement_points(
            credit_score_info,
            debt_info,
            risk_factors
        )

        # 7. 종합 평가
        overall_assessment = self._generate_overall_assessment(
            credit_score_info,
            credit_improvement,
            risk_factors
        )

        # 8. 데이터 신뢰도 안내
        reliability_note = self.credit_score_service.generate_reliability_note(
            credit_score_info
        )

        # 9. 예상 개선 효과
        expected_improvement = self._calculate_expected_improvement(
            credit_score_info,
            improvement_points
        )

        return CreditAnalysis(
            user_id=request.user_id,
            analysis_date=datetime.now(),
            credit_score_info=credit_score_info,
            debt_info=debt_info,
            credit_improvement=credit_improvement,
            risk_factors=risk_factors,
            improvement_points=improvement_points,
            overall_assessment=overall_assessment,
            data_reliability_note=reliability_note,
            expected_improvement=expected_improvement
        )

    async def _analyze_debt_info(
        self,
        user_id: str,
        consent: MyDataConsent
    ) -> DebtInfo:
        """부채 정보 분석 (실제 소득 추정 기반 DSR 계산)"""
        # 대출 정보 조회
        loans = await self.mydata_service.get_loan_info(user_id, consent)
        cards = await self.mydata_service.get_card_info(user_id, consent)

        # UserDataInputRequest 타입 체크 (대출 정보가 없는 경우)
        if not isinstance(loans, list):
            loans = []
        if not isinstance(cards, list):
            cards = []

        # 총 부채액 계산
        total_debt = sum(loan.balance for loan in loans)
        total_debt += sum(card.current_usage for card in cards)

        # 월 상환액 계산 (DSR 기준: 모든 대출의 원리금 + 카드 결제액)
        monthly_payment = sum(loan.monthly_payment for loan in loans)
        # 카드는 월 결제 예상액 (사용액 기준)
        monthly_payment += sum(card.current_usage for card in cards)

        # 실제 소득 추정 (거래 내역 기반)
        income_info = await self.mydata_service.estimate_monthly_income(user_id, consent)
        estimated_income = income_info.get('estimated_monthly_income', 0)
        income_confidence = income_info.get('confidence', '불가')

        # 소득 추정 실패 시 기본값 사용 (but 경고 표시)
        if estimated_income <= 0:
            # 월 상환액의 3배를 최소 소득으로 추정 (DSR 33% 가정)
            estimated_income = max(monthly_payment * 3, 2000000)
            income_confidence = '추정'

        # DSR 계산 (금융당국 공식 기준)
        # DSR = (연간 원리금 상환액 / 연간 소득) × 100
        annual_payment = monthly_payment * 12
        annual_income = estimated_income * 12
        dsr = (annual_payment / annual_income * 100) if annual_income > 0 else 0

        # 자산 정보 조회
        asset_info = await self.mydata_service.get_total_assets(user_id, consent)

        return DebtInfo(
            total_debt=total_debt,
            monthly_payment=monthly_payment,
            debt_ratio=dsr,  # DSR로 변경
            loan_details=[{
                "institution": loan.institution,
                "type": loan.loan_type,
                "balance": loan.balance,
                "rate": loan.interest_rate,
                "monthly_payment": loan.monthly_payment,
                "overdue_count": loan.overdue_count
            } for loan in loans],
            card_details=[{
                "institution": card.institution,
                "name": card.card_name,
                "limit": card.credit_limit,
                "usage": card.current_usage,
                "usage_rate": card.usage_rate,
                "overdue_count": card.overdue_count
            } for card in cards],
            # 추가 정보
            estimated_monthly_income=estimated_income,
            income_confidence=income_confidence,
            total_assets=asset_info.get('total_assets', 0)
        )

    def _evaluate_credit_improvement(
        self,
        credit_score_info: CreditScoreInfo,
        debt_info: DebtInfo
    ) -> CreditImprovementScore:
        """
        신용 개선 가능성 점수 평가 (사용자가 직접 개선할 수 있는 요소 기반)

        평가 기준:
        1. DSR 점수 (40%) - 한국 금융당국 공식 기준
           - 수집방식: 월상환액 합계(SUM) / 월소득 평균(AVG)
        2. 카드 사용률 점수 (30%) - FICO/VantageScore 공식 기준
           - 수집방식: 전체 카드 사용률 평균(AVG)
        3. 연체 이력 점수 (30%) - 신용평가 공통 기준
           - 수집방식: 연체 횟수 합계(SUM)
        """

        # 1. DSR 점수 (한국 금융당국 기준)
        # DSR ≤40%: 100점(양호), ≤50%: 70점(주의), ≤70%: 40점(경고), >70%: 10점(고위험)
        dsr = debt_info.debt_ratio
        if dsr <= 40:
            dsr_score = 100
        elif dsr <= 50:
            dsr_score = 70
        elif dsr <= 70:
            dsr_score = 40
        else:
            dsr_score = 10

        # 2. 카드 사용률 점수 (FICO 공식 기준)
        # ≤10%: 100점(우수), ≤30%: 80점(양호), ≤50%: 50점(주의), >50%: 20점(위험)
        card_usage_rates = [card.get("usage_rate", 0) for card in debt_info.card_details]
        avg_usage_rate = sum(card_usage_rates) / len(card_usage_rates) if card_usage_rates else 0

        if avg_usage_rate <= 10:
            card_score = 100
        elif avg_usage_rate <= 30:
            card_score = 80
        elif avg_usage_rate <= 50:
            card_score = 50
        else:
            card_score = 20

        # 3. 연체 이력 점수 (공통 기준)
        # 0회: 100점, 1회: 70점, 2-3회: 40점, 4회+: 10점
        total_overdues = sum(
            loan.get("overdue_count", 0) for loan in debt_info.loan_details
        )
        total_overdues += sum(
            card.get("overdue_count", 0) for card in debt_info.card_details
        )

        if total_overdues == 0:
            overdue_score = 100
        elif total_overdues == 1:
            overdue_score = 70
        elif total_overdues <= 3:
            overdue_score = 40
        else:
            overdue_score = 10

        # 종합 점수 (검증된 가중치)
        # DSR 40% + 카드사용률 30% + 연체이력 30%
        overall_score = int(
            (dsr_score * 0.4) +
            (card_score * 0.3) +
            (overdue_score * 0.3)
        )

        return CreditImprovementScore(
            overall_score=max(0, min(100, overall_score)),
            dsr_score=max(0, int(dsr_score)),
            card_usage_score=max(0, int(card_score)),
            overdue_score=max(0, int(overdue_score))
        )

    def _evaluate_credit_improvement_ml(
        self,
        credit_score_info: CreditScoreInfo,
        debt_info: DebtInfo,
        saved_data: SavedUserData
    ) -> CreditImprovementScore:
        """
        ML 시나리오 예측 기반 신용 개선 가능성 점수 평가

        ML 모델로 여러 개선 시나리오를 예측하고,
        실제 예상 점수 향상을 기반으로 개선 가능성을 계산합니다.

        Args:
            credit_score_info: 현재 신용점수 정보
            debt_info: 부채 정보
            saved_data: 저장된 마이데이터

        Returns:
            CreditImprovementScore: ML 기반 개선 가능성 점수
        """
        try:
            from .ml_predictor import MLCreditScorePredictor

            # 1. ML 예측기 초기화
            predictor = MLCreditScorePredictor()

            # 2. SavedUserData를 mydata_summary 형식으로 변환
            # credit_history_age: 개월 수 -> 년 수로 변환 (없으면 기본값 5년)
            credit_history_months = credit_score_info.credit_score.credit_history_age
            credit_history_years = credit_history_months / 12 if credit_history_months else 5

            # monthly_income: 저장된 값 사용 (없으면 기본값 500만원)
            monthly_income = credit_score_info.credit_score.monthly_income or 5_000_000

            mydata_summary = {
                'loans': [
                    {
                        'balance': loan.balance,
                        'monthly_payment': loan.monthly_payment,
                        'interest_rate': loan.interest_rate,
                        'overdue_count': loan.overdue_count
                    }
                    for loan in (saved_data.loans or [])
                ],
                'cards': [
                    {
                        'credit_limit': card.credit_limit,
                        'current_usage': card.current_usage,
                        'overdue_count': card.overdue_count
                    }
                    for card in (saved_data.cards or [])
                ],
                'accounts': [
                    {'balance': account.balance}
                    for account in (saved_data.accounts or [])
                ],
                'monthly_income': monthly_income,
                'credit_history_years': credit_history_years
            }

            # 3. ML 시나리오 예측 수행
            ml_result = predictor.predict_improvement_scenarios(mydata_summary)

            # 4. ML 결과를 0-100 점수로 변환
            # 최대 300점 향상 = 100점
            # 예: +150점 가능 → 50점, +300점 가능 → 100점
            max_improvement = ml_result['max_improvement']
            overall_score = min(100, int((max_improvement / 300) * 100))

            # 5. 시나리오별 점수 계산
            scenarios = ml_result['scenarios']

            # 연체 해소 시나리오
            overdue_improvement = scenarios.get('연체_해소', {}).get('improvement', 0)
            overdue_score = min(100, int((overdue_improvement / 150) * 100))

            # 카드 사용률 개선 시나리오
            card_improvement = scenarios.get('카드_개선', {}).get('improvement', 0)
            card_score = min(100, int((card_improvement / 100) * 100))

            # 부채비율 개선 시나리오 (DSR 대용)
            debt_improvement = scenarios.get('부채_감축', {}).get('improvement', 0)
            dsr_score = min(100, int((debt_improvement / 100) * 100))

            # 6. CreditImprovementScore 반환
            return CreditImprovementScore(
                overall_score=max(0, min(100, overall_score)),
                dsr_score=max(0, int(dsr_score)),
                card_usage_score=max(0, int(card_score)),
                overdue_score=max(0, int(overdue_score)),
                ml_scenarios=ml_result  # ML 시나리오 결과 추가 (옵션)
            )

        except Exception:
            # ML 실패 시 기존 규칙 기반으로 fallback
            return self._evaluate_credit_improvement(credit_score_info, debt_info)

    def _identify_risk_factors(
        self,
        credit_score_info: CreditScoreInfo,
        debt_info: DebtInfo,
        consent: MyDataConsent,
        user_id: str
    ) -> List[RiskFactor]:
        """위험 요소 식별"""
        risk_factors = []

        # 1. 연체 이력 체크
        total_overdues = sum(
            loan.get("overdue_count", 0) for loan in debt_info.loan_details
        )
        if total_overdues > 0:
            risk_factors.append(RiskFactor(
                category="연체",
                severity="높음" if total_overdues > 2 else "보통",
                description=f"최근 대출 연체 {total_overdues}회 발생",
                impact="신용점수 하락 및 추가 대출 승인 어려움",
                recommendation="즉시 연체금 상환 및 자동이체 설정으로 재발 방지"
            ))

        # 2. 높은 부채비율
        if debt_info.debt_ratio > 50:
            risk_factors.append(RiskFactor(
                category="과도한대출",
                severity="높음",
                description=f"부채비율 {debt_info.debt_ratio:.1f}% (권장: 30% 이하)",
                impact="신용등급 하락 및 추가 대출 불가 가능성",
                recommendation="대환대출을 통한 금리 절감 및 상환 부담 완화"
            ))

        # 3. 신용카드 과다 사용
        high_usage_cards = [
            card for card in debt_info.card_details
            if card.get("usage_rate", 0) > 80
        ]
        if high_usage_cards:
            risk_factors.append(RiskFactor(
                category="신용카드과다사용",
                severity="보통",
                description=f"신용카드 {len(high_usage_cards)}개 한도 80% 이상 사용",
                impact="신용점수 하락 요인 (카드 사용률 관리 필요)",
                recommendation="카드 사용액을 한도의 30% 이하로 낮추기"
            ))

        # 4. 오래된 신용점수 데이터
        if credit_score_info.update_required:
            risk_factors.append(RiskFactor(
                category="데이터최신성",
                severity="낮음",
                description=f"신용점수 정보 {credit_score_info.days_since_check}일 경과",
                impact="분석 정확도 저하",
                recommendation="최신 신용점수 업데이트 권장"
            ))

        return risk_factors

    async def _generate_improvement_points(
        self,
        credit_score_info: CreditScoreInfo,
        debt_info: DebtInfo,
        risk_factors: List[RiskFactor]
    ) -> List[ImprovementPoint]:
        """개선 포인트 도출"""
        improvement_points = []

        # 우선순위 1: 연체 해결
        if any(rf.category == "연체" for rf in risk_factors):
            improvement_points.append(ImprovementPoint(
                priority=1,
                area="연체금 해결",
                current_status="대출/카드 연체 발생 중",
                target_status="연체 완전 해소 및 정상 상환 중",
                expected_impact="신용점수 30-50점 향상 예상",
                action_plan=[
                    "즉시 연체금 전액 상환",
                    "자동이체 등록으로 재발 방지",
                    "3개월 정상 상환 이력 쌓기"
                ],
                estimated_period="1-3개월"
            ))

        # 우선순위 2: 부채비율 개선
        if debt_info.debt_ratio > 40:
            improvement_points.append(ImprovementPoint(
                priority=2,
                area="부채비율 감소",
                current_status=f"부채비율 {debt_info.debt_ratio:.1f}%",
                target_status="부채비율 30% 이하",
                expected_impact="신용점수 20-40점 향상",
                action_plan=[
                    "고금리 대출 우선 상환",
                    "대환대출로 금리 절감",
                    "월 지출 10% 절감하여 추가 상환"
                ],
                estimated_period="6-12개월"
            ))

        # 우선순위 3: 카드 사용률 낮추기
        high_usage_cards = [
            card for card in debt_info.card_details
            if card.get("usage_rate", 0) > 50
        ]
        if high_usage_cards:
            improvement_points.append(ImprovementPoint(
                priority=3,
                area="신용카드 사용률 관리",
                current_status=f"카드 {len(high_usage_cards)}개 과다 사용 중",
                target_status="전체 카드 사용률 30% 이하",
                expected_impact="신용점수 10-20점 향상",
                action_plan=[
                    "카드 사용액을 한도의 30% 이하로 조정",
                    "불필요한 카드 해지",
                    "체크카드 병행 사용"
                ],
                estimated_period="2-3개월"
            ))

        # 우선순위 4: 신용 이력 관리
        if credit_score_info.credit_score.score < 700:
            improvement_points.append(ImprovementPoint(
                priority=4,
                area="신용 이력 쌓기",
                current_status=f"신용점수 {credit_score_info.credit_score.score}점",
                target_status="신용점수 700점 이상",
                expected_impact="금융상품 접근성 대폭 향상",
                action_plan=[
                    "6개월 이상 연체 없이 정상 상환",
                    "소액이라도 꾸준히 신용거래",
                    "신용정보 정기적 모니터링"
                ],
                estimated_period="6-12개월"
            ))

        return improvement_points

    def _generate_overall_assessment(
        self,
        credit_score_info: CreditScoreInfo,
        credit_improvement: CreditImprovementScore,
        risk_factors: List[RiskFactor]
    ) -> str:
        """종합 평가 생성"""
        score = credit_score_info.credit_score.score
        improvement_score = credit_improvement.overall_score

        assessment = ""

        # 신용점수 평가
        if score >= 750:
            assessment += "신용점수가 우수한 수준입니다. "
        elif score >= 650:
            assessment += "신용점수가 보통 수준으로, 개선 여지가 있습니다. "
        else:
            assessment += "신용점수가 낮은 편으로, 적극적인 개선이 필요합니다. "

        # 신용 개선 가능성 점수 평가
        if improvement_score >= 80:
            assessment += "전반적인 신용 관리 상태가 양호합니다. "
        elif improvement_score >= 60:
            assessment += "신용 관리에 일부 개선이 필요합니다. "
        else:
            assessment += "신용 관리 전반에 걸친 개선이 시급합니다. "

        # 위험 요소 언급
        high_risks = [rf for rf in risk_factors if rf.severity == "높음"]
        if high_risks:
            assessment += f"\n\n⚠️ 주의: {len(high_risks)}개의 고위험 요소가 발견되었습니다. "
            assessment += "우선순위에 따라 단계적으로 해결하시기 바랍니다."
        elif risk_factors:
            assessment += f"\n\n💡 {len(risk_factors)}개의 개선 가능한 영역이 있습니다. "
            assessment += "체계적으로 관리하면 신용등급 향상이 가능합니다."

        return assessment

    def _calculate_expected_improvement(
        self,
        credit_score_info: CreditScoreInfo,
        improvement_points: List[ImprovementPoint]
    ) -> dict:
        """예상 개선 효과 계산"""
        current_score = credit_score_info.credit_score.score

        # 각 개선 포인트의 예상 향상치 추출 및 합산
        total_improvement = 0
        for point in improvement_points[:3]:  # 상위 3개 우선순위만
            # "30-50점" 같은 형식에서 중간값 추출
            impact_text = point.expected_impact
            if "점" in impact_text:
                numbers = [int(s) for s in impact_text.split() if s.isdigit()]
                if numbers:
                    total_improvement += sum(numbers) // len(numbers)

        expected_score = min(current_score + total_improvement, 850)

        # 개선 후 신용등급 계산
        expected_grade = self._score_to_grade(expected_score)

        return {
            "current_score": current_score,
            "expected_score": expected_score,
            "improvement_range": f"{total_improvement}점 향상 가능",
            "current_grade": credit_score_info.credit_score.grade,
            "expected_grade": expected_grade,
            "achievement_period": "3-12개월 (개선 항목에 따라 상이)",
            "conditions": "개선 계획을 성실히 이행할 경우의 예상치입니다"
        }

    def _score_to_grade(self, score: int) -> str:
        """신용점수를 등급으로 변환 (간소화된 기준)"""
        if score >= 800:
            return "1등급"
        elif score >= 750:
            return "2등급"
        elif score >= 700:
            return "3등급"
        elif score >= 650:
            return "4등급"
        elif score >= 600:
            return "5등급"
        elif score >= 550:
            return "6등급"
        elif score >= 500:
            return "7등급"
        elif score >= 450:
            return "8등급"
        elif score >= 400:
            return "9등급"
        else:
            return "10등급"

    async def optimize_spending(
        self,
        user_id: str,
        consent: MyDataConsent,
        target_saving: int,
        target_credit_improvement: int
    ) -> SpendingOptimizationPlan:
        """지출 최적화 계획 수립"""
        from ..models.user_data import UserDataInputRequest

        # 지출 패턴 분석
        spending_pattern = await self.mydata_service.analyze_spending_pattern(
            user_id,
            consent,
            months=3
        )

        # 사용자 입력 요청인 경우 에러 처리
        if isinstance(spending_pattern, UserDataInputRequest):
            raise ValueError(
                f"거래내역 데이터가 없습니다. {spending_pattern.message}\n\n"
                f"get_mydata_summary Tool을 사용하여 "
                f"거래내역 데이터를 먼저 조회해주세요."
            )

        # 실행 항목 생성
        action_items = []

        # 위험 지출 제거
        for risky in spending_pattern.risky_spendings:
            action_items.append({
                "priority": "긴급",
                "action": risky["recommendation"],
                "category": risky["category"],
                "expected_saving": risky.get("amount", 0) * 0.5,  # 50% 절감 목표
                "impact_on_credit": "높음"
            })

        # 절약 기회 활용
        for opportunity in spending_pattern.saving_opportunities:
            action_items.append({
                "priority": "중요",
                "action": opportunity["action"],
                "category": opportunity["category"],
                "expected_saving": opportunity["saving_potential"],
                "impact_on_credit": "보통"
            })

        # 우선순위 액션 추출
        priority_actions = [
            item["action"] for item in sorted(
                action_items,
                key=lambda x: x.get("expected_saving", 0),
                reverse=True
            )[:3]
        ]

        # 예상 효과 계산
        total_expected_saving = sum(
            item.get("expected_saving", 0) for item in action_items
        )

        return SpendingOptimizationPlan(
            user_id=user_id,
            current_pattern=spending_pattern,
            target_monthly_saving=target_saving,
            target_credit_improvement=target_credit_improvement,
            action_items=action_items,
            priority_actions=priority_actions,
            expected_monthly_saving=int(total_expected_saving),
            expected_credit_score_change=min(target_credit_improvement, 50),
            achievement_period="3-6개월"
        )

    async def analyze_from_stored_data(
        self,
        request: StoredDataAnalysisRequest
    ) -> CreditAnalysisWithScenarios:
        """저장된 데이터 기반 종합 신용 분석 (v0.4.0 신규)

        DB에 저장된 마이데이터를 활용하여 분석 수행
        API 조회 없이 저장된 데이터만으로 분석 가능

        Args:
            request: 저장된 데이터 분석 요청

        Returns:
            CreditAnalysis: 종합 신용 분석 결과
        """
        # 1. 신용점수 정보 구성
        from ..models.credit_score import ReliabilityInfo, ReliabilityLevel, DataSource
        from datetime import datetime, timedelta

        # DataSource enum 값 확인 및 매핑
        source_value = request.credit_score.source.value if hasattr(request.credit_score.source, 'value') else str(request.credit_score.source)

        # 경과일수 계산
        days_since_check = (datetime.now() - request.credit_score.check_date).days

        credit_score_info = CreditScoreInfo(
            credit_score=request.credit_score,
            reliability=ReliabilityInfo(
                level=ReliabilityLevel.HIGH if "api" in source_value.lower() else ReliabilityLevel.MEDIUM,
                score=90 if "api" in source_value.lower() else 70,
                description=f"저장된 데이터 기반 분석 (출처: {source_value})"
            ),
            update_required=days_since_check > 90,  # 90일 이상 경과시 업데이트 필요
            days_since_check=days_since_check
        )

        # 2. 부채 정보 구성
        loans = request.saved_data.loans or []
        cards = request.saved_data.cards or []

        total_debt = sum(loan.balance for loan in loans)
        monthly_payment = sum(loan.monthly_payment for loan in loans)

        # 부채비율 계산 (임시로 월소득 추정)
        estimated_monthly_income = monthly_payment * 3 if monthly_payment > 0 else 3000000
        debt_ratio = (total_debt / (estimated_monthly_income * 12) * 100) if estimated_monthly_income > 0 else 0

        loan_details = [
            {
                "institution": loan.institution,
                "type": loan.loan_type,
                "balance": loan.balance,
                "rate": loan.interest_rate,
                "monthly_payment": loan.monthly_payment,
                "overdue_count": loan.overdue_count
            }
            for loan in loans
        ]

        card_details = [
            {
                "institution": card.institution,
                "name": card.card_name,
                "limit": card.credit_limit,
                "usage": card.current_usage,
                "usage_rate": card.usage_rate,
                "overdue_count": card.overdue_count
            }
            for card in cards
        ]

        debt_info = DebtInfo(
            total_debt=total_debt,
            monthly_payment=monthly_payment,
            debt_ratio=debt_ratio,
            loan_details=loan_details,
            card_details=card_details
        )

        # 3. 신용 개선 가능성 점수 평가 (ML 시나리오 예측 사용)
        credit_improvement = self._evaluate_credit_improvement_ml(
            credit_score_info,
            debt_info,
            request.saved_data
        )

        # 4. 위험 요소 식별
        risk_factors = self._identify_risk_factors_from_stored_data(
            credit_score_info,
            debt_info,
            loans,
            cards
        )

        # 5. 개선 포인트 도출
        improvement_points = await self._generate_improvement_points(
            credit_score_info,
            debt_info,
            risk_factors
        )

        # 6. 종합 평가
        overall_assessment = self._generate_overall_assessment(
            credit_score_info,
            credit_improvement,
            risk_factors
        )

        # 7. 예상 개선 효과
        expected_improvement = self._calculate_expected_improvement(
            credit_score_info,
            improvement_points
        )

        # 8. 시나리오 비교 (v0.5.0 신규)
        scenario_comparison = self._generate_scenario_comparison(
            credit_score_info,
            debt_info,
            loans,
            cards
        )

        return CreditAnalysisWithScenarios(
            user_id=request.user_id,
            analysis_date=datetime.now(),
            credit_score_info=credit_score_info,
            debt_info=debt_info,
            credit_improvement=credit_improvement,
            risk_factors=risk_factors,
            improvement_points=improvement_points,
            overall_assessment=overall_assessment,
            data_reliability_note="이 분석은 저장된 마이데이터를 기반으로 수행되었습니다.",
            expected_improvement=expected_improvement,
            scenario_comparison=scenario_comparison
        )

    def _identify_risk_factors_from_stored_data(
        self,
        credit_score_info: CreditScoreInfo,
        debt_info: DebtInfo,
        loans: List,
        cards: List
    ) -> List[RiskFactor]:
        """저장된 데이터로부터 위험 요소 식별"""
        risks = []

        # 연체 확인
        total_overdue = sum(loan.overdue_count for loan in loans) + sum(card.overdue_count for card in cards)
        if total_overdue > 0:
            risks.append(RiskFactor(
                category="연체 이력",
                severity="높음" if total_overdue >= 3 else "보통",
                description=f"최근 {total_overdue}회의 연체 이력이 있습니다.",
                impact="신용점수에 직접적인 악영향을 미치고 있습니다.",
                recommendation="모든 대출 및 카드 대금을 제때 상환하고, 자동이체를 설정하세요."
            ))

        # 고금리 대출 확인
        high_rate_loans = [loan for loan in loans if loan.interest_rate > 10.0]
        if high_rate_loans:
            risks.append(RiskFactor(
                category="고금리 대출",
                severity="높음",
                description=f"{len(high_rate_loans)}건의 고금리 대출(연 10% 이상)이 있습니다.",
                impact="이자 부담이 커서 재무 건전성에 부정적입니다.",
                recommendation="저금리 대환대출을 검토하거나, 우선 상환 계획을 세우세요."
            ))

        # 카드 사용률 확인
        high_usage_cards = [card for card in cards if card.usage_rate > 70]
        if high_usage_cards:
            risks.append(RiskFactor(
                category="높은 카드 사용률",
                severity="보통",
                description=f"{len(high_usage_cards)}개 카드의 사용률이 70%를 초과합니다.",
                impact="신용 사용도가 높아 신용점수에 부정적 영향을 줍니다.",
                recommendation="카드 사용액을 줄이거나 한도를 늘려 사용률을 50% 이하로 유지하세요."
            ))

        # 부채비율 확인
        if debt_info.debt_ratio > 50:
            risks.append(RiskFactor(
                category="높은 부채비율",
                severity="높음" if debt_info.debt_ratio > 80 else "보통",
                description=f"부채비율이 {debt_info.debt_ratio:.1f}%로 높습니다.",
                impact="재무 건전성이 낮아 추가 대출 승인이 어려울 수 있습니다.",
                recommendation="소득 대비 부채를 줄이는 상환 계획을 수립하세요."
            ))

        return risks

    # ===== 시나리오 비교 기능 (v0.5.0) =====

    def _generate_scenario_comparison(
        self,
        credit_score_info: CreditScoreInfo,
        debt_info: DebtInfo,
        loans: List,
        cards: List
    ) -> ScenarioComparison:
        """
        사용자 상태 기반 자동 시나리오 생성 및 비교

        대표 시나리오:
        1. 대출 상환 시나리오 (고금리 우선)
        2. 카드 사용률 개선 시나리오
        3. 연체 해결 시나리오 (해당 시)
        4. 복합 시나리오 (최적 조합)
        """
        scenarios = []
        current_score = credit_score_info.credit_score.score

        # 1. 대출 상환 시나리오 (고금리 대출이 있는 경우)
        high_rate_loans = [l for l in loans if l.interest_rate > 7.0 and l.balance > 0]
        if high_rate_loans:
            # 가장 고금리 대출 선택
            target_loan = max(high_rate_loans, key=lambda x: x.interest_rate)
            payoff_amount = min(target_loan.balance, 5000000)  # 최대 500만원

            # 점수 변화 계산 (100만원당 +8점, 최대 +40점)
            score_change = min(int(payoff_amount / 1000000 * 8), 40)

            # 연간 이자 절감 계산
            interest_saved = int(payoff_amount * (target_loan.interest_rate / 100))

            scenarios.append(ScenarioResult(
                scenario_name="대출 상환 우선",
                scenario_type="loan_payoff",
                description=f"고금리 대출({target_loan.interest_rate}%) {payoff_amount:,}원 상환",
                expected_score_change=score_change,
                expected_score_after=min(850, current_score + score_change),
                estimated_cost=payoff_amount,
                difficulty="보통",
                time_to_effect="1-3개월",
                action_steps=[
                    f"{target_loan.institution} 대출 {payoff_amount:,}원 상환",
                    "상환 후 신용정보 업데이트 확인",
                    "남은 잔액 추가 상환 계획 수립"
                ],
                interest_saved=interest_saved,
                monthly_payment_change=-int(payoff_amount / 12)
            ))

        # 2. 카드 사용률 개선 시나리오
        high_usage_cards = [c for c in cards if c.usage_rate > 30]
        if high_usage_cards:
            # 평균 사용률 계산
            avg_usage = sum(c.usage_rate for c in high_usage_cards) / len(high_usage_cards)
            target_usage = 30  # 목표 사용률

            # 점수 변화 계산 (10%당 +5점)
            usage_reduction = avg_usage - target_usage
            score_change = min(int(usage_reduction / 10 * 5), 25)

            # 필요한 사용액 감소 또는 한도 증액 계산
            total_usage = sum(c.current_usage for c in high_usage_cards)
            total_limit = sum(c.credit_limit for c in high_usage_cards)
            target_limit_for_30pct = int(total_usage / 0.30)
            limit_increase_needed = target_limit_for_30pct - total_limit

            scenarios.append(ScenarioResult(
                scenario_name="카드 사용률 개선",
                scenario_type="card_optimization",
                description=f"카드 사용률 {avg_usage:.0f}% → 30% 이하로 개선",
                expected_score_change=score_change,
                expected_score_after=min(850, current_score + score_change),
                estimated_cost=0,  # 비용 없음
                difficulty="쉬움",
                time_to_effect="즉시-1개월",
                action_steps=[
                    f"카드 사용액 월 {int(total_usage * 0.3):,}원 줄이기" if limit_increase_needed > total_limit * 0.5 else f"카드 한도 {limit_increase_needed:,}원 증액 요청",
                    "결제일 전 일부 선결제로 사용률 관리",
                    "불필요한 카드 정리 검토"
                ]
            ))

        # 3. 연체 해결 시나리오 (연체가 있는 경우)
        total_overdue = sum(l.overdue_count for l in loans) + sum(c.overdue_count for c in cards)
        if total_overdue > 0:
            # 점수 변화 계산 (연체 건당 +15점)
            score_change = min(total_overdue * 15, 50)

            scenarios.append(ScenarioResult(
                scenario_name="연체 해결",
                scenario_type="overdue_resolution",
                description=f"연체 {total_overdue}건 해결",
                expected_score_change=score_change,
                expected_score_after=min(850, current_score + score_change),
                estimated_cost=0,  # 별도 비용 없음 (원래 갚아야 할 금액)
                difficulty="어려움",
                time_to_effect="3-6개월",
                action_steps=[
                    "연체 금액 즉시 상환",
                    "자동이체 설정으로 재발 방지",
                    "3개월 이상 정상 상환 이력 쌓기",
                    "연체 해소 후 신용정보 정정 요청"
                ]
            ))

        # 4. 복합 시나리오 (위 시나리오 중 효과 높은 것 조합)
        if len(scenarios) >= 2:
            # 상위 2개 시나리오 조합
            sorted_scenarios = sorted(scenarios, key=lambda x: x.expected_score_change, reverse=True)
            top_two = sorted_scenarios[:2]

            combined_change = sum(s.expected_score_change for s in top_two)
            # 시너지 효과 10% 추가
            combined_change = int(combined_change * 1.1)

            combined_cost = sum(s.estimated_cost for s in top_two)
            combined_steps = []
            for s in top_two:
                combined_steps.extend(s.action_steps[:2])

            scenarios.append(ScenarioResult(
                scenario_name="복합 전략 (추천)",
                scenario_type="combined",
                description=f"{top_two[0].scenario_name} + {top_two[1].scenario_name} 동시 실행",
                expected_score_change=combined_change,
                expected_score_after=min(850, current_score + combined_change),
                estimated_cost=combined_cost,
                difficulty="어려움",
                time_to_effect="3-6개월",
                action_steps=combined_steps
            ))

        # 시나리오가 없는 경우 (이미 양호한 상태)
        if not scenarios:
            scenarios.append(ScenarioResult(
                scenario_name="현상 유지",
                scenario_type="maintain",
                description="현재 신용 상태가 양호합니다",
                expected_score_change=0,
                expected_score_after=current_score,
                estimated_cost=0,
                difficulty="쉬움",
                time_to_effect="-",
                action_steps=[
                    "현재 상환 패턴 유지",
                    "정기적인 신용점수 모니터링",
                    "불필요한 신규 대출/카드 자제"
                ]
            ))

        # 추천 시나리오 선정 (효과/비용 비율 최적)
        def scenario_score(s: ScenarioResult) -> float:
            if s.estimated_cost == 0:
                return s.expected_score_change * 100  # 비용 0이면 효과만 고려
            return s.expected_score_change / (s.estimated_cost / 1000000)  # 100만원당 점수 개선

        best_scenario = max(scenarios, key=scenario_score)

        # 최적 실행 순서 결정
        optimal_path = []
        if total_overdue > 0:
            optimal_path.append("1단계: 연체 해결 (가장 급함)")
        if high_usage_cards:
            optimal_path.append(f"{len(optimal_path)+1}단계: 카드 사용률 개선 (빠른 효과)")
        if high_rate_loans:
            optimal_path.append(f"{len(optimal_path)+1}단계: 대출 상환 (장기 효과)")

        return ScenarioComparison(
            scenarios=scenarios,
            recommended_scenario=best_scenario.scenario_name,
            recommended_reason=f"비용 대비 효과가 가장 좋습니다 (예상 +{best_scenario.expected_score_change}점)",
            optimal_path=optimal_path if optimal_path else ["현재 상태 유지"]
        )
