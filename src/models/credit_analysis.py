"""신용 분석 관련 데이터 모델"""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field
from .credit_score import CreditScoreInfo, CreditScore
from .user_data import SavedUserData


class RiskFactor(BaseModel):
    """신용 위험 요소"""
    category: str = Field(..., description="위험 카테고리 (연체, 과도한대출, 신용카드과다사용 등)")
    severity: str = Field(..., description="심각도 (높음/보통/낮음)")
    description: str = Field(..., description="위험 요소 설명")
    impact: str = Field(..., description="신용점수에 미치는 영향")
    recommendation: str = Field(..., description="개선 권장사항")


class ImprovementPoint(BaseModel):
    """신용 개선 포인트"""
    priority: int = Field(..., ge=1, description="우선순위 (1이 가장 높음)")
    area: str = Field(..., description="개선 영역")
    current_status: str = Field(..., description="현재 상태")
    target_status: str = Field(..., description="목표 상태")
    expected_impact: str = Field(..., description="예상 효과")
    action_plan: List[str] = Field(..., description="실행 계획")
    estimated_period: str = Field(..., description="예상 기간")


class DebtInfo(BaseModel):
    """부채 정보"""
    total_debt: int = Field(..., description="총 부채액")
    monthly_payment: int = Field(..., description="월 상환액")
    debt_ratio: float = Field(..., description="DSR (총부채원리금상환비율, %)")
    loan_details: List[dict] = Field(default_factory=list, description="대출 상세")
    card_details: List[dict] = Field(default_factory=list, description="카드 상세")
    # 추가 필드 (v0.6.0)
    estimated_monthly_income: Optional[int] = Field(None, description="추정 월소득")
    income_confidence: Optional[str] = Field(None, description="소득 추정 신뢰도 (높음/보통/낮음/추정)")
    total_assets: Optional[int] = Field(None, description="총 자산")


class CreditImprovementScore(BaseModel):
    """신용 개선 가능성 점수 (사용자가 직접 개선할 수 있는 요소 평가)

    평가 기준:
    - DSR 점수 (40%): 한국 금융당국 공식 기준
    - 카드 사용률 점수 (30%): FICO/VantageScore 공식 기준
    - 연체 이력 점수 (30%): 신용평가 공통 기준
    """
    overall_score: int = Field(..., ge=0, le=100, description="종합 점수")
    dsr_score: int = Field(..., ge=0, le=100, description="DSR 점수 (부채상환비율)")
    card_usage_score: int = Field(..., ge=0, le=100, description="카드 사용률 점수")
    overdue_score: int = Field(..., ge=0, le=100, description="연체 이력 점수")


# 하위 호환성을 위한 별칭
CreditHealthScore = CreditImprovementScore
CreditManagementScore = CreditImprovementScore


class CreditAnalysis(BaseModel):
    """종합 신용 분석 결과"""
    user_id: str = Field(..., description="사용자 ID")
    analysis_date: datetime = Field(default_factory=datetime.now, description="분석 일시")

    # 신용점수 정보
    credit_score_info: CreditScoreInfo = Field(..., description="신용점수 상세 정보")

    # 부채 정보
    debt_info: DebtInfo = Field(..., description="부채 정보")

    # 신용 개선 가능성 점수
    credit_improvement: CreditImprovementScore = Field(..., description="신용 개선 가능성 점수")

    # 위험 요소
    risk_factors: List[RiskFactor] = Field(default_factory=list, description="위험 요소 목록")

    # 개선 포인트
    improvement_points: List[ImprovementPoint] = Field(
        default_factory=list,
        description="개선 포인트 목록"
    )

    # 종합 평가
    overall_assessment: str = Field(..., description="종합 평가")
    data_reliability_note: str = Field(..., description="데이터 신뢰도 안내")

    # 예상 개선 효과
    expected_improvement: Optional[dict] = Field(None, description="예상 신용점수 개선 효과")

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "user123",
                "analysis_date": "2025-01-15T10:30:00",
                "credit_score_info": {
                    "credit_score": {
                        "score": 685,
                        "grade": "6등급",
                        "source": "user_input_recent",
                        "check_date": "2025-01-10"
                    },
                    "reliability": {
                        "level": "높음",
                        "score": 80,
                        "description": "🟡 사용자 입력 - 최근 (신뢰도: 높음)"
                    }
                },
                "overall_assessment": "현재 신용상태는 보통 수준이며, 개선 여지가 있습니다."
            }
        }


class MyDataAnalysisRequest(BaseModel):
    """마이데이터 분석 요청"""
    user_id: str = Field(..., description="사용자 ID")
    consent: dict = Field(..., description="마이데이터 정보제공 동의")
    credit_score_info: Optional[CreditScoreInfo] = Field(None, description="신용점수 정보")
    analysis_scope: List[str] = Field(
        default=["loan_status", "card_usage", "account_transactions"],
        description="분석 범위"
    )


class StoredDataAnalysisRequest(BaseModel):
    """저장된 데이터 기반 분석 요청 (v0.4.0 신규)"""
    user_id: str = Field(..., description="사용자 ID")
    credit_score: CreditScore = Field(..., description="신용점수 정보")
    saved_data: SavedUserData = Field(..., description="저장된 사용자 데이터")
    analysis_scope: List[str] = Field(
        default=["loan_status", "card_usage", "payment_history"],
        description="분석 범위"
    )


# ===== 시나리오 비교 관련 모델 (v0.5.0) =====

class ScenarioResult(BaseModel):
    """개별 시나리오 결과"""
    scenario_name: str = Field(..., description="시나리오 이름")
    scenario_type: str = Field(..., description="시나리오 유형 (loan_payoff, card_optimization, overdue_resolution, combined)")
    description: str = Field(..., description="시나리오 설명")

    # 예상 효과
    expected_score_change: int = Field(..., description="예상 점수 변화")
    expected_score_after: int = Field(..., description="예상 점수 (실행 후)")

    # 비용/난이도
    estimated_cost: int = Field(0, description="예상 비용 (원)")
    difficulty: str = Field(..., description="실행 난이도 (쉬움/보통/어려움)")
    time_to_effect: str = Field(..., description="효과 발현 기간")

    # 실행 계획
    action_steps: List[str] = Field(default_factory=list, description="실행 단계")

    # 추가 효과
    interest_saved: Optional[int] = Field(None, description="예상 이자 절감액 (연간)")
    monthly_payment_change: Optional[int] = Field(None, description="월 상환액 변화")


class ScenarioComparison(BaseModel):
    """시나리오 비교 결과"""
    scenarios: List[ScenarioResult] = Field(default_factory=list, description="시나리오 목록")
    recommended_scenario: Optional[str] = Field(None, description="추천 시나리오 이름")
    recommended_reason: Optional[str] = Field(None, description="추천 이유")
    optimal_path: List[str] = Field(default_factory=list, description="최적 실행 순서")


class CreditAnalysisWithScenarios(CreditAnalysis):
    """시나리오 비교가 포함된 종합 신용 분석 결과 (v0.5.0)"""
    scenario_comparison: Optional[ScenarioComparison] = Field(None, description="시나리오 비교 결과")
