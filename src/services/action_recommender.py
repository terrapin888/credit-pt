"""신용 개선 액션 추천 서비스 (Phase 3: P2.3)"""
import uuid
from typing import List, Dict, Optional
from ..models.credit_action import (
    CreditAction,
    ActionRecommendation,
    ActionType,
    ActionCategory,
    ActionPriority,
    get_action_impact
)
from ..models.credit_analysis import CreditAnalysis, RiskFactor
from ..models.user_data import SpendingPattern


class ActionRecommender:
    """
    신용 개선 액션 추천 엔진

    ROI 기반 우선순위 결정:
    - ROI Score = (예상 점수 향상 × 영향도) / (필요 노력 × 비용)
    - 우선순위: 긴급성 > ROI > 실행 용이성

    활동 패턴 기반 개인화:
    - 사용자가 잘 수행하는 액션 유형의 ROI 가산점
    - 지연되는 액션 유형에 대한 추가 팁 제공
    """

    def __init__(self):
        self.action_counter = 0

    def recommend_actions(
        self,
        credit_analysis: CreditAnalysis,
        spending_pattern: Optional[SpendingPattern] = None,
        target_score: Optional[int] = None,
        activity_pattern: Optional[Dict] = None
    ) -> ActionRecommendation:
        """
        신용 개선 액션 추천

        Args:
            credit_analysis: 신용 분석 결과
            spending_pattern: 지출 패턴 (선택)
            target_score: 목표 신용점수 (기본값: 현재 + 50점)
            activity_pattern: 사용자 활동 패턴 (선택, action_progress_tracker에서 수집)

        Returns:
            ActionRecommendation: 추천 액션 목록 및 로드맵
        """
        current_score = credit_analysis.credit_score_info.credit_score.score

        if target_score is None:
            target_score = min(current_score + 50, 850)

        # 1. 적용 가능한 액션 식별
        candidate_actions = self._identify_candidate_actions(
            credit_analysis,
            spending_pattern
        )

        # 2. 각 액션의 ROI 계산 (활동 패턴 기반 개인화 적용)
        scored_actions = self._calculate_action_roi(
            candidate_actions,
            current_score,
            target_score,
            activity_pattern
        )

        # 3. 우선순위 정렬
        sorted_actions = self._prioritize_actions(scored_actions)

        # 4. 단계별 로드맵 생성
        roadmap = self._create_action_roadmap(sorted_actions)

        # 5. 종합 예상 효과 계산
        total_improvement = self._calculate_total_improvement(sorted_actions)

        # 6. 주의사항 및 팁 생성 (활동 패턴 기반 개인화 적용)
        warnings, tips = self._generate_guidance(sorted_actions, current_score, activity_pattern)

        return ActionRecommendation(
            user_id=credit_analysis.user_id,
            current_score=current_score,
            target_score=target_score,
            recommended_actions=sorted_actions,
            total_expected_improvement=total_improvement,
            achievement_timeline=self._calculate_timeline(sorted_actions),
            short_term_actions=roadmap["short_term"],
            mid_term_actions=roadmap["mid_term"],
            long_term_actions=roadmap["long_term"],
            warnings=warnings,
            tips=tips
        )

    def _identify_candidate_actions(
        self,
        credit_analysis: CreditAnalysis,
        spending_pattern: Optional[SpendingPattern]
    ) -> List[Dict]:
        """적용 가능한 액션 식별"""
        candidates = []

        # 위험 요소 기반 액션
        for risk_factor in credit_analysis.risk_factors:
            if "연체" in risk_factor.category:
                candidates.append({
                    "type": ActionType.RESOLVE_OVERDUE,
                    "context": risk_factor
                })
            elif "과도한대출" in risk_factor.category or "부채" in risk_factor.category:
                candidates.append({
                    "type": ActionType.PAY_OFF_DEBT,
                    "context": risk_factor
                })
                candidates.append({
                    "type": ActionType.CONSOLIDATE_LOANS,
                    "context": risk_factor
                })
            elif "카드" in risk_factor.category:
                candidates.append({
                    "type": ActionType.REDUCE_CREDIT_USAGE,
                    "context": risk_factor
                })

        # 부채 정보 기반 액션
        debt_info = credit_analysis.debt_info
        if debt_info.total_debt > 0:
            if debt_info.debt_ratio > 50:  # 부채비율 50% 초과
                candidates.append({
                    "type": ActionType.PAY_OFF_DEBT,
                    "context": {"debt_ratio": debt_info.debt_ratio}
                })

            # 대출 건수가 3개 이상이면 통합 권장
            if len(debt_info.loan_details) >= 3:
                candidates.append({
                    "type": ActionType.REDUCE_LOAN_COUNT,
                    "context": {"loan_count": len(debt_info.loan_details)}
                })

        # 지출 패턴 기반 액션
        if spending_pattern:
            if spending_pattern.risky_spendings:
                candidates.append({
                    "type": ActionType.REDUCE_SPENDING,
                    "context": spending_pattern
                })

            # 저축 여력이 있으면 비상금 마련 권장
            if spending_pattern.saving_opportunities:
                candidates.append({
                    "type": ActionType.BUILD_SAVINGS,
                    "context": spending_pattern
                })

        # 일반 액션 (항상 추천)
        candidates.append({
            "type": ActionType.IMPROVE_PAYMENT_HISTORY,
            "context": None
        })

        # 신용점수가 낮으면 소득 증대 권장
        if credit_analysis.credit_score_info.credit_score.score < 650:
            candidates.append({
                "type": ActionType.INCREASE_INCOME,
                "context": None
            })

        return candidates

    def _calculate_action_roi(
        self,
        candidates: List[Dict],
        current_score: int,
        target_score: int,
        activity_pattern: Optional[Dict] = None
    ) -> List[CreditAction]:
        """액션의 ROI 계산 및 CreditAction 객체 생성 (활동 패턴 기반 개인화 적용)"""
        actions = []

        # 활동 패턴에서 선호/지연 유형 추출
        preferred_types = activity_pattern.get("preferred_action_types", []) if activity_pattern else []
        delayed_types = activity_pattern.get("delayed_action_types", []) if activity_pattern else []

        for candidate in candidates:
            action_type = candidate["type"]
            context = candidate.get("context")

            # 액션 영향도 매트릭스 조회
            impact_matrix = get_action_impact(action_type)

            # 예상 점수 변화 계산 (현재 점수 기반 조정)
            expected_change = self._calculate_expected_change(
                current_score,
                impact_matrix,
                context
            )

            # ROI 점수 계산
            roi_score = self._calculate_roi_score(
                expected_change,
                impact_matrix.base_impact,
                impact_matrix.effort_level
            )

            # 활동 패턴 기반 ROI 조정
            action_category = self._get_action_category_name(action_type)
            roi_score = self._adjust_roi_by_pattern(
                roi_score,
                action_category,
                preferred_types,
                delayed_types
            )

            # 우선순위 결정
            priority = self._determine_priority(
                action_type,
                expected_change,
                context
            )

            # CreditAction 객체 생성
            action = self._create_action(
                action_type,
                priority,
                expected_change,
                impact_matrix,
                roi_score,
                context
            )

            actions.append(action)

        return actions

    def _get_action_category_name(self, action_type: ActionType) -> str:
        """액션 타입에서 카테고리 이름 추출"""
        category_mapping = {
            ActionType.RESOLVE_OVERDUE: "납부 관리",
            ActionType.PAY_OFF_DEBT: "부채 관리",
            ActionType.REDUCE_CREDIT_USAGE: "납부 관리",
            ActionType.CONSOLIDATE_LOANS: "부채 관리",
            ActionType.REDUCE_LOAN_COUNT: "부채 관리",
            ActionType.IMPROVE_PAYMENT_HISTORY: "납부 관리",
            ActionType.REDUCE_SPENDING: "지출 관리",
            ActionType.INCREASE_INCOME: "소득 개선",
            ActionType.BUILD_SAVINGS: "신용 구축",
            ActionType.DIVERSIFY_CREDIT: "신용 구축"
        }
        return category_mapping.get(action_type, "기타")

    def _adjust_roi_by_pattern(
        self,
        roi_score: float,
        action_category: str,
        preferred_types: List[str],
        delayed_types: List[str]
    ) -> float:
        """활동 패턴 기반 ROI 점수 조정

        - 선호 유형: +0.5점 가산 (최대 10점)
        - 지연 유형: -0.3점 감점 (최소 1점)
        """
        adjusted_score = roi_score

        # 선호하는 액션 유형이면 ROI 가산
        if action_category in preferred_types:
            adjusted_score = min(roi_score + 0.5, 10.0)

        # 자주 지연하는 액션 유형이면 ROI 감점
        if action_category in delayed_types:
            adjusted_score = max(adjusted_score - 0.3, 1.0)

        return round(adjusted_score, 1)

    def _calculate_expected_change(
        self,
        current_score: int,
        impact_matrix,
        context
    ) -> int:
        """예상 점수 변화 계산"""
        # 기본 점수 변화
        base_change = (impact_matrix.min_score_change + impact_matrix.max_score_change) // 2

        # 현재 점수에 따른 조정 (점수가 낮을수록 개선 폭이 큼)
        if current_score < 600:
            multiplier = 1.3
        elif current_score < 700:
            multiplier = 1.1
        else:
            multiplier = 0.9

        adjusted_change = int(base_change * multiplier)

        # 상한선 체크 (850점 초과 불가)
        max_possible_change = 850 - current_score
        return min(adjusted_change, max_possible_change)

    def _calculate_roi_score(
        self,
        expected_change: int,
        base_impact: int,
        effort_level: str
    ) -> float:
        """
        ROI 점수 계산 (0-10 스케일)

        ROI = (예상 점수 변화 × 영향도) / 필요 노력
        """
        effort_weights = {
            "낮음": 1.0,
            "보통": 1.5,
            "높음": 2.5
        }

        effort_weight = effort_weights.get(effort_level, 1.5)

        # ROI 계산 (0-10 스케일로 정규화)
        raw_roi = (expected_change * (base_impact / 100)) / effort_weight
        normalized_roi = min(raw_roi / 10, 10.0)

        return round(normalized_roi, 1)

    def _determine_priority(
        self,
        action_type: ActionType,
        expected_change: int,
        context
    ) -> ActionPriority:
        """우선순위 결정"""
        # 연체는 항상 긴급
        if action_type == ActionType.RESOLVE_OVERDUE:
            return ActionPriority.CRITICAL

        # 기대 효과가 큰 액션은 높은 우선순위
        if expected_change >= 30:
            return ActionPriority.HIGH
        elif expected_change >= 15:
            return ActionPriority.MEDIUM
        else:
            return ActionPriority.LOW

    def _create_action(
        self,
        action_type: ActionType,
        priority: ActionPriority,
        expected_change: int,
        impact_matrix,
        roi_score: float,
        context
    ) -> CreditAction:
        """CreditAction 객체 생성"""
        self.action_counter += 1
        action_id = f"ACTION_{uuid.uuid4().hex[:8].upper()}"

        # 액션별 상세 정보 생성
        action_details = self._get_action_details(action_type, context)

        return CreditAction(
            action_id=action_id,
            action_type=action_type,
            category=action_details["category"],
            priority=priority,
            title=action_details["title"],
            description=action_details["description"],
            rationale=action_details["rationale"],
            credit_score_impact=impact_matrix.base_impact,
            expected_score_change=expected_change,
            impact_timeline=f"{impact_matrix.timeline_months}개월",
            effort_required=impact_matrix.effort_level,
            cost_required=action_details.get("cost"),
            roi_score=roi_score,
            action_steps=action_details["steps"],
            prerequisites=action_details.get("prerequisites", []),
            measurable_goals=action_details["goals"],
            success_criteria=action_details["success_criteria"],
            scenario_params=action_details.get("scenario_params")
        )

    def _get_action_details(self, action_type: ActionType, context) -> Dict:
        """액션별 상세 정보 조회"""
        # 액션 타입별 템플릿 정의
        templates = {
            ActionType.RESOLVE_OVERDUE: {
                "category": ActionCategory.PAYMENT_BEHAVIOR,
                "title": "연체금 즉시 해결",
                "description": "현재 연체 중인 대출 또는 카드 대금을 즉시 상환하여 신용점수 하락을 막습니다.",
                "rationale": "연체는 신용점수에 가장 큰 악영향을 미치는 요소로, 즉시 해결이 필요합니다.",
                "steps": [
                    "1. 연체 내역 전체 확인",
                    "2. 금융기관별 연체금액 파악",
                    "3. 우선순위 설정 (연체 기간 긴 것부터)",
                    "4. 즉시 상환 실행",
                    "5. 자동이체 설정으로 재발 방지"
                ],
                "goals": [
                    "연체금 전액 상환",
                    "연체 이력 0건 달성"
                ],
                "success_criteria": "모든 연체금 상환 완료 및 정상 납부 3개월 지속"
            },
            ActionType.PAY_OFF_DEBT: {
                "category": ActionCategory.DEBT_MANAGEMENT,
                "title": "고금리 대출 우선 상환",
                "description": "금리가 높은 대출부터 우선적으로 상환하여 이자 부담을 줄이고 신용점수를 개선합니다.",
                "rationale": "부채 감소는 신용점수 향상에 직접적인 영향을 미칩니다.",
                "steps": [
                    "1. 모든 대출의 금리 확인",
                    "2. 고금리 대출 식별 (8% 이상)",
                    "3. 상환 우선순위 결정",
                    "4. 월 여유 자금으로 추가 상환",
                    "5. 조기상환수수료 확인 후 실행"
                ],
                "goals": [
                    "총 부채 20% 감소",
                    "평균 금리 2%p 하락"
                ],
                "success_criteria": "6개월 내 고금리 대출 1건 이상 완전 상환",
                "scenario_params": {
                    "action_type": "pay_off_debt",
                    "debt_reduction_ratio": 0.2
                }
            },
            ActionType.REDUCE_CREDIT_USAGE: {
                "category": ActionCategory.PAYMENT_BEHAVIOR,
                "title": "신용카드 사용률 30% 이하로 감소",
                "description": "신용카드 한도 대비 사용액을 30% 이하로 줄여 신용점수를 개선합니다.",
                "rationale": "카드 사용률이 30% 이하일 때 신용점수가 가장 좋게 평가됩니다.",
                "steps": [
                    "1. 현재 카드별 사용률 확인",
                    "2. 사용률 50% 이상 카드 식별",
                    "3. 일시불 전환 또는 추가 납부",
                    "4. 월 카드 사용 한도 설정",
                    "5. 체크카드 병행 사용"
                ],
                "goals": [
                    "전체 카드 사용률 30% 이하",
                    "카드별 잔액 50만원 이하 유지"
                ],
                "success_criteria": "3개월 연속 카드 사용률 30% 이하 유지"
            },
            ActionType.CONSOLIDATE_LOANS: {
                "category": ActionCategory.DEBT_MANAGEMENT,
                "title": "대출 통합/대환으로 금리 절감",
                "description": "여러 개의 고금리 대출을 하나의 저금리 대출로 통합하여 이자 부담을 줄입니다.",
                "rationale": "대출 건수 감소와 금리 절감으로 신용점수 개선 및 재무 건전성 향상",
                "steps": [
                    "1. 현재 대출 조건 정리",
                    "2. 대환대출 상품 비교",
                    "3. 금리 절감 효과 계산",
                    "4. 대환대출 신청",
                    "5. 기존 대출 상환"
                ],
                "goals": [
                    "평균 금리 3%p 이상 하락",
                    "월 상환액 20% 절감"
                ],
                "success_criteria": "대환대출 실행 및 3개월 정상 납부"
            },
            ActionType.REDUCE_LOAN_COUNT: {
                "category": ActionCategory.DEBT_MANAGEMENT,
                "title": "대출 건수 2건 이하로 감소",
                "description": "소액 대출부터 상환하여 대출 건수를 줄입니다.",
                "rationale": "대출 건수가 많으면 신용평가에서 부정적으로 평가됩니다.",
                "steps": [
                    "1. 대출 건수 및 잔액 확인",
                    "2. 소액 대출 식별",
                    "3. 상환 우선순위 결정",
                    "4. 소액 대출 완전 상환",
                    "5. 신규 대출 최소화"
                ],
                "goals": [
                    "대출 건수 2건 이하",
                    "소액 대출 전액 상환"
                ],
                "success_criteria": "6개월 내 대출 건수 50% 감소"
            },
            ActionType.IMPROVE_PAYMENT_HISTORY: {
                "category": ActionCategory.PAYMENT_BEHAVIOR,
                "title": "연체 없는 완벽한 납부 이력 구축",
                "description": "모든 대출과 카드 대금을 연체 없이 납부하여 신용 이력을 개선합니다.",
                "rationale": "상환 이력은 신용평가에서 가장 중요한 요소입니다 (35% 비중).",
                "steps": [
                    "1. 모든 납부일 캘린더 등록",
                    "2. 자동이체 설정",
                    "3. 납부 3일 전 알림 설정",
                    "4. 비상금 준비",
                    "5. 매월 납부 이력 확인"
                ],
                "goals": [
                    "12개월 연속 연체 0건",
                    "모든 대출/카드 정상 납부"
                ],
                "success_criteria": "1년간 연체 없이 완벽한 납부 이력"
            },
            ActionType.REDUCE_SPENDING: {
                "category": ActionCategory.SPENDING_CONTROL,
                "title": "지출 절약으로 여유 자금 확보",
                "description": "불필요한 지출을 줄여 대출 상환 및 저축에 사용할 여유 자금을 만듭니다.",
                "rationale": "지출 절약은 부채 상환과 비상금 마련의 기반이 됩니다.",
                "steps": [
                    "1. 월 지출 내역 분석",
                    "2. 절약 가능 항목 식별",
                    "3. 월 절약 목표 설정",
                    "4. 절약 실행",
                    "5. 절약금액 대출 상환에 사용"
                ],
                "goals": [
                    "월 지출 20% 절감",
                    "절약금 30만원 이상 확보"
                ],
                "success_criteria": "3개월 연속 목표 절약액 달성"
            },
            ActionType.INCREASE_INCOME: {
                "category": ActionCategory.INCOME_IMPROVEMENT,
                "title": "소득 증대로 상환 능력 향상",
                "description": "추가 수입원을 마련하여 대출 상환 능력을 높입니다.",
                "rationale": "소득 증가는 부채비율 개선과 신용점수 향상에 도움이 됩니다.",
                "steps": [
                    "1. 현재 소득 분석",
                    "2. 추가 수입 방법 탐색 (부업, 투잡 등)",
                    "3. 실행 가능한 방법 선택",
                    "4. 추가 소득 창출 시작",
                    "5. 추가 소득의 70%를 부채 상환에 사용"
                ],
                "goals": [
                    "월 추가 소득 50만원 이상",
                    "부채비율 10%p 감소"
                ],
                "success_criteria": "6개월 연속 추가 소득 발생 및 상환에 활용"
            },
            ActionType.BUILD_SAVINGS: {
                "category": ActionCategory.CREDIT_BUILDING,
                "title": "비상금 마련 (월급 3개월분)",
                "description": "예상치 못한 지출에 대비한 비상금을 마련하여 연체를 예방합니다.",
                "rationale": "비상금은 연체 예방과 재무 안정성의 핵심입니다.",
                "steps": [
                    "1. 월 필수 지출액 계산",
                    "2. 목표 비상금 설정 (3개월분)",
                    "3. 월 저축액 결정",
                    "4. 자동이체로 강제 저축",
                    "5. 비상금 전용 계좌 분리"
                ],
                "goals": [
                    "월급 3개월분 비상금 확보",
                    "월 50만원 이상 저축"
                ],
                "success_criteria": "12개월 내 목표 비상금 달성"
            },
            ActionType.DIVERSIFY_CREDIT: {
                "category": ActionCategory.CREDIT_BUILDING,
                "title": "신용 포트폴리오 다양화",
                "description": "다양한 신용 상품을 건전하게 사용하여 신용 이력을 다각화합니다.",
                "rationale": "신용 유형의 다양성은 신용평가에서 긍정적으로 평가됩니다.",
                "steps": [
                    "1. 현재 신용 포트폴리오 분석",
                    "2. 부족한 신용 유형 식별",
                    "3. 소액 신용 상품 추가 (체크카드, 소액 할부 등)",
                    "4. 정상 납부 이력 구축",
                    "5. 과도한 신용 확대 주의"
                ],
                "goals": [
                    "3가지 이상 신용 유형 보유",
                    "모든 상품 정상 납부"
                ],
                "success_criteria": "12개월간 다양한 신용 상품 정상 사용"
            }
        }

        return templates.get(action_type, {})

    def _prioritize_actions(self, actions: List[CreditAction]) -> List[CreditAction]:
        """액션 우선순위 정렬 (긴급성 > ROI > 실행 용이성)"""
        priority_order = {
            ActionPriority.CRITICAL: 1,
            ActionPriority.HIGH: 2,
            ActionPriority.MEDIUM: 3,
            ActionPriority.LOW: 4
        }

        return sorted(
            actions,
            key=lambda a: (
                priority_order[a.priority],  # 우선순위
                -a.roi_score,                 # ROI (높을수록 우선)
                a.effort_required            # 노력 (낮을수록 우선)
            )
        )

    def _create_action_roadmap(self, actions: List[CreditAction]) -> Dict[str, List[str]]:
        """단계별 액션 로드맵 생성"""
        roadmap = {
            "short_term": [],
            "mid_term": [],
            "long_term": []
        }

        for action in actions:
            timeline_months = int(action.impact_timeline.replace("개월", ""))

            if timeline_months <= 2:
                roadmap["short_term"].append(f"{action.title} ({action.expected_score_change:+d}점 예상)")
            elif timeline_months <= 6:
                roadmap["mid_term"].append(f"{action.title} ({action.expected_score_change:+d}점 예상)")
            else:
                roadmap["long_term"].append(f"{action.title} ({action.expected_score_change:+d}점 예상)")

        return roadmap

    def _calculate_total_improvement(self, actions: List[CreditAction]) -> int:
        """전체 액션 실행 시 예상 점수 향상 계산"""
        # 상위 3개 액션의 효과를 합산 (비선형 감소 적용)
        top_actions = actions[:3]
        total = 0
        for i, action in enumerate(top_actions):
            # 후속 액션은 효과가 점진적으로 감소 (80%, 60%, 40%)
            multiplier = 1.0 - (i * 0.2)
            total += int(action.expected_score_change * multiplier)

        return total

    def _calculate_timeline(self, actions: List[CreditAction]) -> str:
        """목표 달성 예상 기간 계산"""
        if not actions:
            return "알 수 없음"

        # 가장 긴 timeline을 기준으로
        max_months = max(
            int(action.impact_timeline.replace("개월", ""))
            for action in actions
        )

        if max_months <= 3:
            return "1-3개월"
        elif max_months <= 6:
            return "3-6개월"
        else:
            return "6-12개월"

    def _generate_guidance(
        self,
        actions: List[CreditAction],
        current_score: int,
        activity_pattern: Optional[Dict] = None
    ) -> tuple[List[str], List[str]]:
        """주의사항 및 팁 생성 (활동 패턴 기반 개인화 적용)"""
        warnings = [
            "액션 실행 후 효과가 나타나기까지 1-3개월이 소요될 수 있습니다.",
            "여러 액션을 동시에 실행하면 효과가 더 클 수 있지만, 실행 가능한 범위 내에서 진행하세요.",
            "신용점수는 단기간에 급격히 상승하지 않으므로, 꾸준한 실천이 중요합니다."
        ]

        # 긴급 액션이 있으면 경고 추가
        critical_actions = [a for a in actions if a.priority == ActionPriority.CRITICAL]
        if critical_actions:
            warnings.insert(0, f"⚠️ {len(critical_actions)}개의 긴급 액션이 있습니다. 즉시 실행하세요!")

        tips = [
            "신용점수 조회 앱을 사용하여 월 1회 점수 변화를 모니터링하세요.",
            "액션 실행 전 시나리오 시뮬레이터로 예상 효과를 확인해보세요.",
            "우선순위가 높은 액션부터 순차적으로 실행하는 것이 효과적입니다."
        ]

        if current_score < 650:
            tips.append("현재 신용점수가 낮으므로, 긴급/높음 우선순위 액션에 집중하세요.")

        # 활동 패턴 기반 개인화 팁 추가
        if activity_pattern:
            tips.extend(self._generate_personalized_tips(activity_pattern))

        return warnings, tips

    def _generate_personalized_tips(self, activity_pattern: Dict) -> List[str]:
        """활동 패턴 기반 개인화 팁 생성"""
        personalized_tips = []

        # 평균 완료 소요일 기반 팁
        avg_days = activity_pattern.get("avg_completion_days", 0)
        if avg_days > 30:
            personalized_tips.append(
                f"📊 평균 완료 소요일이 {avg_days:.0f}일입니다. 작은 단위로 액션을 나눠 실행하면 더 빠르게 진행할 수 있습니다."
            )
        elif avg_days > 0:
            personalized_tips.append(
                f"✨ 평균 {avg_days:.0f}일 만에 액션을 완료하고 있습니다. 좋은 실행력입니다!"
            )

        # 선호 유형 기반 팁
        preferred_types = activity_pattern.get("preferred_action_types", [])
        if preferred_types:
            personalized_tips.append(
                f"💪 '{preferred_types[0]}' 유형 액션을 잘 수행하고 있습니다. 이 강점을 활용하세요!"
            )

        # 지연 유형 기반 팁
        delayed_types = activity_pattern.get("delayed_action_types", [])
        if delayed_types:
            personalized_tips.append(
                f"⏰ '{delayed_types[0]}' 유형 액션에서 지연이 있습니다. 작은 목표부터 시작해보세요."
            )

        # 완료율 기반 팁
        completion_rate = activity_pattern.get("completion_rate", 0)
        if completion_rate >= 0.7:
            personalized_tips.append(
                "🏆 높은 완료율을 유지하고 있습니다! 꾸준히 진행하세요."
            )
        elif completion_rate >= 0.3:
            personalized_tips.append(
                "📈 진행률을 높이기 위해 주간 목표를 설정해보세요."
            )

        return personalized_tips


# 싱글톤 인스턴스
_recommender_instance: Optional[ActionRecommender] = None


def get_action_recommender() -> ActionRecommender:
    """ActionRecommender 싱글톤 인스턴스 반환"""
    global _recommender_instance
    if _recommender_instance is None:
        _recommender_instance = ActionRecommender()
    return _recommender_instance
