"""
RAG 기반 액션 추천 시스템

Credit.PT v0.7.0 - RAG 통합
"""

import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

# 프로젝트 루트를 sys.path에 추가
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from rag.rag_manager import get_rag_manager

logger = logging.getLogger(__name__)


class ActionRecommenderRAG:
    """RAG 기반 신용 회복 액션 추천기"""

    def __init__(self):
        self.rag_manager = get_rag_manager()

        # ML 시나리오 → RAG 쿼리 매핑
        self.scenario_query_map = {
            "clear_overdue": "연체 해결 연체금 상환 전략",
            "reduce_card_usage": "카드 사용률 개선 신용카드 한도 관리",
            "reduce_debt_ratio": "대출 상환 부채 줄이기 고금리 대출 정리",
            "combined": "종합 신용 개선 복합 전략",
            "maintain": "신용 유지 관리 현재 상태"
        }

    def analyze_user_situation(
        self,
        credit_score: int,
        debt_ratio: float,
        monthly_income: int,
        total_debt: int,
        has_overdue: bool = False,
        overdue_months: int = 0
    ) -> Dict[str, Any]:
        """사용자의 신용 상황을 분석하여 위험도와 우선순위 영역을 평가합니다.

        Args:
            credit_score: 현재 신용점수 (300-850)
            debt_ratio: 부채비율 (%)
            monthly_income: 월 소득 (원)
            total_debt: 총 부채 (원)
            has_overdue: 연체 여부
            overdue_months: 연체 개월 수

        Returns:
            분석 결과 딕셔너리:
                - risk_level: 위험도 (low/medium/high/critical)
                - priority_areas: 우선순위 개선 영역 리스트
                - urgent_actions_needed: 긴급 조치 필요 여부
                - eligible_for_public_support: 공공지원 자격 여부
        """
        analysis = {
            "risk_level": "low",
            "priority_areas": [],
            "urgent_actions_needed": False,
            "eligible_for_public_support": False
        }

        # 위험도 평가
        if has_overdue and overdue_months >= 3:
            analysis["risk_level"] = "critical"
            analysis["urgent_actions_needed"] = True
        elif credit_score < 500 or debt_ratio > 70:
            analysis["risk_level"] = "high"
            analysis["urgent_actions_needed"] = True
        elif credit_score < 650 or debt_ratio > 50:
            analysis["risk_level"] = "medium"
        else:
            analysis["risk_level"] = "low"

        # 우선순위 영역 식별
        if has_overdue:
            analysis["priority_areas"].append("긴급_납부관리")

        if debt_ratio > 50:
            analysis["priority_areas"].append("부채관리")

        if credit_score < 650:
            analysis["priority_areas"].append("신용구축")

        if monthly_income < 2000000:
            analysis["priority_areas"].append("소득개선")

        # 공공지원 자격 여부
        if (has_overdue and overdue_months >= 3) or (total_debt > 0 and monthly_income < 3000000):
            analysis["eligible_for_public_support"] = True
            analysis["priority_areas"].append("공공지원_채무조정")

        return analysis

    def get_personalized_actions(
        self,
        credit_score: int,
        debt_ratio: float,
        monthly_income: int,
        total_debt: int,
        has_overdue: bool = False,
        overdue_months: int = 0,
        target_score: Optional[int] = None,
        ml_best_scenario: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        개인 맞춤 액션 플랜 생성 (ML 분석 결과 반영)

        Args:
            ml_best_scenario: ML 분석에서 나온 best 시나리오
                예: {"name": "clear_overdue", "improvement": 45, "description": "연체 해소"}

        Returns:
            {
                "analysis": {...},
                "recommended_strategies": [...],
                "action_plan": {...},
                "expected_outcomes": {...}
            }
        """
        # 사용자 상황 분석
        analysis = self.analyze_user_situation(
            credit_score, debt_ratio, monthly_income, total_debt,
            has_overdue, overdue_months
        )

        # ML best 시나리오 기반 쿼리 생성
        query = self._build_query_from_ml_scenario(ml_best_scenario, analysis)
        logger.info(f"RAG 검색 쿼리: {query}")

        # RAG 검색 (ML 시나리오 기반 쿼리 사용)
        strategies = self.rag_manager.search(
            query=query,
            n_results=10,
            credit_score=credit_score,
            debt_ratio=debt_ratio
        )

        # 유사도 순으로 정렬 (하드코딩 우선순위 제거)
        strategies = sorted(strategies, key=lambda x: x.get('similarity_score', 0), reverse=True)

        # 액션 플랜 생성
        action_plan = self._generate_action_plan(strategies, analysis)

        # 예상 결과 계산 (ML 결과 반영)
        expected_outcomes = self._calculate_expected_outcomes(
            action_plan, credit_score, target_score, ml_best_scenario
        )

        return {
            "analysis": analysis,
            "ml_scenario_used": ml_best_scenario.get("name") if ml_best_scenario else None,
            "search_query": query,
            "recommended_strategies": strategies[:5],  # 상위 5개
            "action_plan": action_plan,
            "expected_outcomes": expected_outcomes,
            "generated_at": datetime.now().isoformat()
        }

    def _build_query_from_ml_scenario(
        self,
        ml_best_scenario: Optional[Dict[str, Any]],
        analysis: Dict[str, Any]
    ) -> str:
        """ML best 시나리오 기반 RAG 쿼리 생성"""
        query_parts = []

        # ML best 시나리오가 있으면 해당 쿼리 사용
        if ml_best_scenario:
            scenario_name = ml_best_scenario.get("name", "")
            if scenario_name in self.scenario_query_map:
                query_parts.append(self.scenario_query_map[scenario_name])

            # 개선 점수가 있으면 추가 컨텍스트
            improvement = ml_best_scenario.get("improvement", 0)
            if improvement > 30:
                query_parts.append("신용점수 대폭 개선")
            elif improvement > 15:
                query_parts.append("신용점수 개선")

        # ML 시나리오가 없으면 상황 기반 쿼리 생성 (fallback)
        if not query_parts:
            if analysis.get("urgent_actions_needed"):
                query_parts.append("긴급 신용 회복")
            if "긴급_납부관리" in analysis.get("priority_areas", []):
                query_parts.append("연체 해소")
            if "부채관리" in analysis.get("priority_areas", []):
                query_parts.append("부채 관리")
            if "신용구축" in analysis.get("priority_areas", []):
                query_parts.append("신용 구축")

        # 쿼리가 없으면 기본 쿼리
        if not query_parts:
            return "신용 회복 전략"

        return " ".join(query_parts)

    def _generate_action_plan(
        self,
        strategies: List[Dict[str, Any]],
        analysis: Dict[str, Any]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """실행 가능한 액션 플랜 생성 (time_to_effect 기반 분류)"""

        action_plan = {
            "immediate": [],  # 즉시 (1주일 이내)
            "short_term": [],  # 단기 (1-3개월)
            "mid_term": [],  # 중기 (3-6개월)
            "long_term": []  # 장기 (6-12개월)
        }

        for i, strategy in enumerate(strategies[:8]):  # 상위 8개 전략
            action_item = {
                "id": f"action_{i+1:03d}",
                "strategy_id": strategy['id'],
                "title": strategy['title'],
                "category": strategy['category'],
                "description": self._extract_action_description(strategy['strategy']),
                "prerequisites": strategy.get('prerequisites', ''),
                "success_criteria": strategy.get('success_criteria', ''),
                "priority": "high" if i < 3 else "medium" if i < 6 else "low",
                "time_to_effect": strategy.get('time_to_effect', '')
            }

            # time_to_effect 기반 시간대별 분류
            time_effect = strategy.get('time_to_effect', '').lower()

            if '즉시' in time_effect or '1주' in time_effect or '일주일' in time_effect:
                action_plan["immediate"].append(action_item)
            elif '1개월' in time_effect or '2개월' in time_effect or '3개월' in time_effect or '단기' in time_effect:
                action_plan["short_term"].append(action_item)
            elif '6개월' in time_effect or '중기' in time_effect:
                action_plan["mid_term"].append(action_item)
            elif '12개월' in time_effect or '1년' in time_effect or '장기' in time_effect:
                action_plan["long_term"].append(action_item)
            else:
                # time_to_effect가 없거나 매칭 안되면 단기로 기본 분류
                action_plan["short_term"].append(action_item)

        return action_plan

    def _extract_action_description(self, strategy_text: str) -> str:
        """전략 텍스트에서 실행 단계 추출"""
        # 실행 단계 부분만 추출 (간단한 파싱)
        if "**실행 단계**:" in strategy_text:
            parts = strategy_text.split("**실행 단계**:")
            if len(parts) > 1:
                steps = parts[1].split("**")[0].strip()
                return steps[:500]  # 최대 500자

        return strategy_text[:300]  # 전략 전체에서 앞부분만

    def _calculate_expected_outcomes(
        self,
        action_plan: Dict[str, List[Dict[str, Any]]],
        current_score: int,
        target_score: Optional[int] = None,
        ml_best_scenario: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """예상 결과 계산 (ML 분석 결과 반영)"""

        total_actions = sum(len(actions) for actions in action_plan.values())

        # ML 시나리오의 개선 점수 사용 (있으면)
        if ml_best_scenario and ml_best_scenario.get("improvement"):
            expected_score_increase = ml_best_scenario["improvement"]
        else:
            # fallback: 액션 수 기반 추정
            expected_score_increase = 0
            if action_plan["immediate"]:
                expected_score_increase += 20
            expected_score_increase += len(action_plan["short_term"]) * 10
            expected_score_increase += len(action_plan["mid_term"]) * 5
            expected_score_increase += len(action_plan["long_term"]) * 3

        expected_score = min(current_score + expected_score_increase, 850)

        # 목표 점수와 비교
        target_achieved = False
        if target_score:
            target_achieved = expected_score >= target_score

        return {
            "total_actions": total_actions,
            "current_score": current_score,
            "expected_score": expected_score,
            "score_increase": expected_score_increase,
            "target_score": target_score,
            "target_achieved": target_achieved,
            "estimated_timeline": self._estimate_timeline(action_plan),
            "ml_based": ml_best_scenario is not None
        }

    def _estimate_timeline(self, action_plan: Dict[str, List[Dict[str, Any]]]) -> str:
        """타임라인 추정"""
        if action_plan["long_term"]:
            return "6-12개월"
        elif action_plan["mid_term"]:
            return "3-6개월"
        elif action_plan["short_term"]:
            return "1-3개월"
        else:
            return "1주일 이내"

    def search_strategies_by_keyword(
        self,
        keyword: str,
        n_results: int = 5
    ) -> List[Dict[str, Any]]:
        """키워드로 신용 회복 전략을 검색합니다.

        Args:
            keyword: 검색 키워드 (예: "연체", "대출", "카드")
            n_results: 반환할 결과 수 (기본값: 5)

        Returns:
            검색된 전략 리스트 (유사도 순 정렬)
        """
        return self.rag_manager.search(query=keyword, n_results=n_results)

    def get_strategy_details(self, strategy_id: str) -> Optional[Dict[str, Any]]:
        """특정 전략의 상세 정보를 조회합니다.

        Args:
            strategy_id: 전략 ID (예: "strategy_001")

        Returns:
            전략 상세 정보 딕셔너리 또는 None
        """
        return self.rag_manager.get_strategy_by_id(strategy_id)

    def get_related_strategies(
        self,
        strategy_id: str,
        n_results: int = 3
    ) -> List[Dict[str, Any]]:
        """특정 전략과 연관된 다른 전략들을 조회합니다.

        Args:
            strategy_id: 기준 전략 ID
            n_results: 반환할 연관 전략 수 (기본값: 3)

        Returns:
            연관 전략 리스트
        """
        return self.rag_manager.get_related_strategies(strategy_id, n_results)


# 싱글톤 인스턴스
_action_recommender_instance = None


def get_action_recommender() -> ActionRecommenderRAG:
    """Action Recommender 싱글톤 인스턴스 반환"""
    global _action_recommender_instance

    if _action_recommender_instance is None:
        _action_recommender_instance = ActionRecommenderRAG()

    return _action_recommender_instance
