"""신용 개선 액션 모델 (Phase 3: P2.3)"""
from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field


class ActionType(str, Enum):
    """액션 타입"""
    # 긴급 액션 (신용점수 직접 영향)
    RESOLVE_OVERDUE = "연체 해결"
    PAY_OFF_DEBT = "부채 상환"
    REDUCE_CREDIT_USAGE = "신용카드 사용률 감소"

    # 중요 액션 (중기적 영향)
    CONSOLIDATE_LOANS = "대출 통합/대환"
    REDUCE_LOAN_COUNT = "대출 건수 감소"
    IMPROVE_PAYMENT_HISTORY = "상환 이력 개선"

    # 일반 액션 (장기적 영향)
    REDUCE_SPENDING = "지출 절약"
    INCREASE_INCOME = "소득 증대"
    BUILD_SAVINGS = "비상금 마련"
    DIVERSIFY_CREDIT = "신용 다양화"


class ActionCategory(str, Enum):
    """액션 카테고리"""
    DEBT_MANAGEMENT = "부채 관리"
    PAYMENT_BEHAVIOR = "상환 행동"
    SPENDING_CONTROL = "지출 관리"
    INCOME_IMPROVEMENT = "소득 개선"
    CREDIT_BUILDING = "신용 구축"


class ActionPriority(str, Enum):
    """액션 우선순위"""
    CRITICAL = "긴급"  # 즉시 실행 필요
    HIGH = "높음"      # 1-2주 내 실행
    MEDIUM = "보통"    # 1-2개월 내 실행
    LOW = "낮음"       # 3개월 이상


class CreditAction(BaseModel):
    """신용 개선 액션"""
    action_id: str = Field(..., description="액션 고유 ID")
    action_type: ActionType = Field(..., description="액션 타입")
    category: ActionCategory = Field(..., description="액션 카테고리")
    priority: ActionPriority = Field(..., description="우선순위")

    # 액션 설명
    title: str = Field(..., description="액션 제목")
    description: str = Field(..., description="상세 설명")
    rationale: str = Field(..., description="추천 이유")

    # 영향도 분석
    credit_score_impact: int = Field(..., ge=0, le=100, description="신용점수 영향도 (0-100)")
    expected_score_change: int = Field(..., description="예상 점수 변화 (+/- 점수)")
    impact_timeline: str = Field(..., description="효과 발생 시기 (예: 3개월)")

    # ROI 분석
    effort_required: str = Field(..., description="필요 노력 (낮음/보통/높음)")
    cost_required: Optional[int] = Field(None, description="필요 비용 (원)")
    roi_score: float = Field(..., ge=0, le=10, description="ROI 점수 (0-10, 높을수록 좋음)")

    # 실행 계획
    action_steps: List[str] = Field(..., description="실행 단계")
    prerequisites: List[str] = Field(default_factory=list, description="선행 조건")

    # 측정 가능한 목표
    measurable_goals: List[str] = Field(..., description="측정 가능한 목표")
    success_criteria: str = Field(..., description="성공 기준")

    # 시뮬레이션 연동
    scenario_params: Optional[dict] = Field(None, description="시나리오 시뮬레이터 파라미터")


class ActionRecommendation(BaseModel):
    """액션 추천 결과"""
    user_id: str = Field(..., description="사용자 ID")
    current_score: int = Field(..., description="현재 신용점수")
    target_score: int = Field(..., description="목표 신용점수")

    # 추천 액션 목록
    recommended_actions: List[CreditAction] = Field(..., description="추천 액션 목록 (우선순위 순)")

    # 종합 예상 효과
    total_expected_improvement: int = Field(..., description="전체 액션 실행 시 예상 점수 향상")
    achievement_timeline: str = Field(..., description="목표 달성 예상 기간")

    # 단계별 로드맵
    short_term_actions: List[str] = Field(..., description="단기 액션 (1-2개월)")
    mid_term_actions: List[str] = Field(..., description="중기 액션 (3-6개월)")
    long_term_actions: List[str] = Field(..., description="장기 액션 (6개월 이상)")

    # 추가 안내
    warnings: List[str] = Field(default_factory=list, description="주의사항")
    tips: List[str] = Field(default_factory=list, description="추가 팁")


class ActionImpactMatrix(BaseModel):
    """액션 영향도 매트릭스 (설정용)"""
    action_type: ActionType
    base_impact: int = Field(..., ge=0, le=100, description="기본 영향도")
    min_score_change: int = Field(..., description="최소 점수 변화")
    max_score_change: int = Field(..., description="최대 점수 변화")
    timeline_months: int = Field(..., description="효과 발생 기간 (개월)")
    effort_level: str = Field(..., description="필요 노력 (낮음/보통/높음)")


# 액션별 영향도 매트릭스 (데이터 기반 설정)
ACTION_IMPACT_MATRIX = {
    ActionType.RESOLVE_OVERDUE: ActionImpactMatrix(
        action_type=ActionType.RESOLVE_OVERDUE,
        base_impact=95,
        min_score_change=30,
        max_score_change=80,
        timeline_months=1,
        effort_level="높음"
    ),
    ActionType.PAY_OFF_DEBT: ActionImpactMatrix(
        action_type=ActionType.PAY_OFF_DEBT,
        base_impact=80,
        min_score_change=20,
        max_score_change=60,
        timeline_months=3,
        effort_level="높음"
    ),
    ActionType.REDUCE_CREDIT_USAGE: ActionImpactMatrix(
        action_type=ActionType.REDUCE_CREDIT_USAGE,
        base_impact=75,
        min_score_change=15,
        max_score_change=50,
        timeline_months=2,
        effort_level="보통"
    ),
    ActionType.CONSOLIDATE_LOANS: ActionImpactMatrix(
        action_type=ActionType.CONSOLIDATE_LOANS,
        base_impact=70,
        min_score_change=15,
        max_score_change=40,
        timeline_months=3,
        effort_level="높음"
    ),
    ActionType.REDUCE_LOAN_COUNT: ActionImpactMatrix(
        action_type=ActionType.REDUCE_LOAN_COUNT,
        base_impact=65,
        min_score_change=10,
        max_score_change=35,
        timeline_months=6,
        effort_level="높음"
    ),
    ActionType.IMPROVE_PAYMENT_HISTORY: ActionImpactMatrix(
        action_type=ActionType.IMPROVE_PAYMENT_HISTORY,
        base_impact=60,
        min_score_change=10,
        max_score_change=30,
        timeline_months=6,
        effort_level="보통"
    ),
    ActionType.REDUCE_SPENDING: ActionImpactMatrix(
        action_type=ActionType.REDUCE_SPENDING,
        base_impact=50,
        min_score_change=5,
        max_score_change=20,
        timeline_months=6,
        effort_level="보통"
    ),
    ActionType.INCREASE_INCOME: ActionImpactMatrix(
        action_type=ActionType.INCREASE_INCOME,
        base_impact=45,
        min_score_change=5,
        max_score_change=15,
        timeline_months=12,
        effort_level="높음"
    ),
    ActionType.BUILD_SAVINGS: ActionImpactMatrix(
        action_type=ActionType.BUILD_SAVINGS,
        base_impact=40,
        min_score_change=3,
        max_score_change=10,
        timeline_months=12,
        effort_level="보통"
    ),
    ActionType.DIVERSIFY_CREDIT: ActionImpactMatrix(
        action_type=ActionType.DIVERSIFY_CREDIT,
        base_impact=35,
        min_score_change=3,
        max_score_change=10,
        timeline_months=12,
        effort_level="낮음"
    ),
}


def get_action_impact(action_type: ActionType) -> ActionImpactMatrix:
    """액션 타입의 영향도 매트릭스 반환"""
    return ACTION_IMPACT_MATRIX[action_type]
