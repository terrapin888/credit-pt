"""신용 회복 계획 수립 MCP Tool (신용회복과정 계획 및 관리)"""
from datetime import datetime
from mcp import types
from ..services.action_recommender_rag import get_action_recommender as get_action_recommender_rag
from ..services.user_data_db_service import UserDataDBService
from ..utils.auth_helpers import get_user_id_from_auth, AuthenticationError, create_auth_error_response


async def credit_recovery_planner(arguments: dict) -> list[types.TextContent]:
    """
    신용 회복 계획 수립 Tool 핸들러 (신용회복과정 계획 및 관리)

    주요 기능:
    1. 저장된 신용 분석 결과 기반 실행 계획 수립
    2. 단기/중기/장기 로드맵 제공
    3. 우선순위별 액션 추천
    4. 구체적 실행 단계 및 체크리스트
    5. RAG 기반 전략 검색 및 추천 (선택)

    ** 사전 요구사항: run_credit_analysis가 먼저 실행되어야 함 **

    Args:
        arguments: Tool 호출 인자
            - token: JWT 인증 토큰 (권장) 또는
            - user_id: 사용자 ID (하위 호환성)
            - target_score: 목표 신용점수 (선택, 기본값: 현재 + 50점)

    Returns:
        TextContent 리스트
    """
    # JWT 인증 처리
    try:
        user_id = await get_user_id_from_auth(arguments)
    except AuthenticationError as e:
        return create_auth_error_response(e)

    # 파라미터 추출
    target_score = arguments.get("target_score")

    try:
        # 1. DB에서 저장된 분석 결과 조회
        db_service = UserDataDBService()
        credit_analysis = db_service.get_credit_analysis(user_id)

        if not credit_analysis:
            return [types.TextContent(
                type="text",
                text=f"""# ⚠️ 분석 결과 없음

사용자 ID `{user_id}`에 대한 저장된 신용 분석 결과가 없습니다.

## 해결 방법

**먼저 종합 신용 분석을 실행하세요:**
```
Tool: run_credit_analysis
Input: {{
  "user_id": "{user_id}"
}}
```

분석 완료 후 다시 이 Tool을 실행해주세요.
"""
            )]

        # 2. RAG 기반 추천
        credit_analysis_dict = credit_analysis.model_dump() if hasattr(credit_analysis, 'model_dump') else credit_analysis.dict()
        recommendation = await _get_rag_recommendation(
            db_service, user_id, credit_analysis_dict, target_score
        )

        # 3. 액션 플랜 자동 등록 (action_progress_tracker 연동)
        auto_register = arguments.get("auto_register", True)
        if auto_register:
            _register_rag_action_plan(db_service, user_id, recommendation)

        # 4. 결과 포맷팅
        result_text = _format_rag_recommendation(recommendation, user_id, auto_register)

        return [types.TextContent(type="text", text=result_text)]

    except ValueError as e:
        return [types.TextContent(
            type="text",
            text=f"""# ❌ 추천 불가

{str(e)}

신용 분석 결과를 확인하고 다시 시도해주세요.
`run_credit_analysis` Tool을 먼저 실행하세요.
"""
        )]

    except Exception as e:
        return [types.TextContent(
            type="text",
            text=f"""# ❌ 오류 발생

{str(e)}

상세 정보를 확인하고 다시 시도해주세요.

**디버깅 정보**:
- user_id: {user_id}
- target_score: {target_score}
"""
        )]


def _register_rag_action_plan(db_service: UserDataDBService, user_id: str, recommendation: dict) -> None:
    """RAG 추천 액션 플랜을 action_progress_tracker에 자동 등록"""
    actions = []
    action_plan = recommendation.get('action_plan', {}) or {}
    expected_outcomes = recommendation.get('expected_outcomes', {}) or {}

    action_id = 1
    for period, period_name in [
        ('immediate', '즉시'),
        ('short_term', '단기'),
        ('mid_term', '중기'),
        ('long_term', '장기')
    ]:
        period_actions = action_plan.get(period, []) or []
        for action in period_actions:
            desc = action.get('description', '') or ''
            actions.append({
                "id": f"RAG_{action_id:03d}",
                "title": action.get('title', '') or '',
                "category": action.get('category', '') or '',
                "priority": period_name,
                "estimated_time": period_name,
                "expected_benefit": action.get('expected_effect', '') or '',
                "description": desc[:200]
            })
            action_id += 1

    plan_data = {
        "actions": actions,
        "completed_action_ids": [],
        "total_actions": len(actions),
        "completed_count": 0,
        "current_milestone": 0,
        "started_at": datetime.now().isoformat(),
        "target_score": expected_outcomes.get('target_score'),
        "current_score": expected_outcomes.get('current_score'),
        "source": "RAG"
    }
    db_service.save_action_plan(user_id, plan_data)


async def _get_rag_recommendation(
    db_service: UserDataDBService,
    user_id: str,
    credit_analysis: dict,
    target_score: int = None
):
    """RAG 기반 추천 생성 (ML best 시나리오 반영)"""
    # RAG 추천기 가져오기
    rag_recommender = get_action_recommender_rag()

    # 필요한 데이터 추출
    credit_score = credit_analysis.get('current_credit_score', 600)
    debt_ratio = credit_analysis.get('debt_ratio', 50.0)

    # ML best 시나리오 추출
    ml_best_scenario = _extract_ml_best_scenario(credit_analysis)

    # 마이데이터에서 상세 정보 추출
    saved_data = db_service.get_saved_user_data(user_id)
    mydata_summary = saved_data.model_dump() if saved_data and hasattr(saved_data, 'model_dump') else (saved_data.dict() if saved_data else None)

    total_debt = 0
    monthly_income = 2000000  # 기본값
    has_overdue = False
    overdue_months = 0

    if mydata_summary:
        # 대출 정보
        loans = mydata_summary.get('loans', [])
        total_debt = sum(loan.get('balance', 0) for loan in loans)

        # 연체 정보 확인
        for loan in loans:
            if loan.get('overdue_amount', 0) > 0:
                has_overdue = True
                # 연체 개월 수 추정 (overdue_amount를 월 상환액으로 나눔)
                monthly_payment = loan.get('monthly_payment', 100000)
                if monthly_payment > 0:
                    overdue_months = max(overdue_months, loan.get('overdue_amount', 0) // monthly_payment)

        # 카드 정보에서도 연체 확인
        cards = mydata_summary.get('cards', [])
        for card in cards:
            if card.get('overdue_amount', 0) > 0:
                has_overdue = True

    # 목표 점수 설정
    if not target_score:
        target_score = min(credit_score + 50, 850)

    # RAG 추천 실행 (ML best 시나리오 전달)
    recommendation = rag_recommender.get_personalized_actions(
        credit_score=credit_score,
        debt_ratio=debt_ratio,
        monthly_income=monthly_income,
        total_debt=total_debt,
        has_overdue=has_overdue,
        overdue_months=overdue_months,
        target_score=target_score,
        ml_best_scenario=ml_best_scenario
    )

    return recommendation


def _extract_ml_best_scenario(credit_analysis: dict) -> dict:
    """ML 분석 결과에서 best 시나리오 추출"""
    scenario_comparison = credit_analysis.get('scenario_comparison')
    if not scenario_comparison:
        return None

    # recommended_scenario는 시나리오 이름 (문자열)
    recommended_scenario_name = scenario_comparison.get('recommended_scenario')
    if not recommended_scenario_name:
        return None

    # scenarios 리스트에서 해당 시나리오 찾기
    scenarios = scenario_comparison.get('scenarios', [])
    best_scenario = None
    for scenario in scenarios:
        if scenario.get('scenario_name') == recommended_scenario_name:
            best_scenario = scenario
            break

    if not best_scenario:
        return None

    # 시나리오 이름 매핑 (한글 시나리오 이름 → 영문 키)
    scenario_name_map = {
        "연체 해결": "clear_overdue",
        "카드 사용률 개선": "reduce_card_usage",
        "대출 상환 우선": "reduce_debt_ratio",
        "복합 전략 (추천)": "combined",
        "현상 유지": "maintain"
    }

    scenario_name = scenario_name_map.get(recommended_scenario_name, 'combined')

    return {
        "name": scenario_name,
        "description": best_scenario.get('description', recommended_scenario_name),
        "improvement": best_scenario.get('expected_score_change', 0),
        "predicted_score": best_scenario.get('expected_score_after', 0)
    }


def _format_rag_recommendation(recommendation: dict, user_id: str, auto_registered: bool = True) -> str:
    """RAG 추천 결과 포맷팅"""
    analysis = recommendation.get('analysis', {})
    strategies = recommendation.get('recommended_strategies', [])
    action_plan = recommendation.get('action_plan', {})
    expected_outcomes = recommendation.get('expected_outcomes', {})

    # 위험도 아이콘
    risk_icons = {
        "critical": "🔴",
        "high": "🟠",
        "medium": "🟡",
        "low": "🟢"
    }
    risk_icon = risk_icons.get(analysis.get('risk_level', 'medium'), "⚪")

    result = f"""# 💡 신용 개선 액션 추천 (RAG 기반)

## 📊 현재 상황 분석

{risk_icon} **위험도**: {analysis.get('risk_level', 'medium').upper()}

"""

    if analysis.get('urgent_actions_needed'):
        result += "⚠️ **긴급 조치 필요**: 즉시 실행이 필요한 액션이 있습니다.\n\n"

    if analysis.get('eligible_for_public_support'):
        result += "✅ **공공지원 자격**: 공공 기관 지원 프로그램 신청 가능\n\n"

    priority_areas = analysis.get('priority_areas', [])
    if priority_areas:
        result += f"""**우선순위 영역**:
"""
        for area in priority_areas:
            result += f"- {area}\n"

    result += f"""
## 🎯 예상 효과

- **현재 점수**: {expected_outcomes.get('current_score', 'N/A')}점
- **예상 점수**: {expected_outcomes.get('expected_score', 'N/A')}점 (+{expected_outcomes.get('score_increase', 0)}점)
"""

    if expected_outcomes.get('target_score'):
        target_text = "✅ 달성 가능" if expected_outcomes.get('target_achieved') else "❌ 추가 노력 필요"
        result += f"- **목표 점수**: {expected_outcomes['target_score']}점 - {target_text}\n"

    result += f"""- **예상 기간**: {expected_outcomes.get('estimated_timeline', '6-12개월')}
- **총 액션 수**: {expected_outcomes.get('total_actions', 0)}개

---

## 📋 추천 전략 (상위 {len(strategies) if strategies else 0}개)

"""

    # 추천 전략 목록
    if strategies:
        for i, strategy in enumerate(strategies, 1):
            priority_icon = "🔴" if i <= 2 else "🟠" if i <= 4 else "🟡"
            similarity_pct = int(strategy.get('similarity_score', 0) * 100)
            strategy_content = strategy.get('strategy', '')[:500] if strategy.get('strategy') else ''

            result += f"""
### {priority_icon} 전략 {i}: {strategy.get('title', '전략')}

**카테고리**: {strategy.get('category', '-')} | **관련도**: {similarity_pct}%

**적용 상황**: {strategy.get('situation', '-')}

**전략 내용**:
{strategy_content}...

**성공 기준**: {strategy.get('success_criteria', '-')}

**선행 조건**: {strategy.get('prerequisites', '-')}

---
"""

    # 실행 로드맵
    result += """
## 🗺️ 실행 로드맵

"""

    immediate_actions = action_plan.get('immediate', []) or []
    short_term_actions = action_plan.get('short_term', []) or []
    mid_term_actions = action_plan.get('mid_term', []) or []
    long_term_actions = action_plan.get('long_term', []) or []

    if immediate_actions:
        result += "### ⚡ 즉시 실행 (1주일 이내)\n\n"
        for action in immediate_actions:
            desc = action.get('description', '')[:200] if action.get('description') else ''
            result += f"- **{action.get('title', '-')}** ({action.get('category', '-')})\n"
            result += f"  - {desc}...\n"

    if short_term_actions:
        result += "\n### 📍 단기 액션 (1-3개월)\n\n"
        for action in short_term_actions:
            result += f"- **{action.get('title', '-')}** ({action.get('category', '-')})\n"

    if mid_term_actions:
        result += "\n### 📍 중기 액션 (3-6개월)\n\n"
        for action in mid_term_actions:
            result += f"- **{action.get('title', '-')}** ({action.get('category', '-')})\n"

    if long_term_actions:
        result += "\n### 📍 장기 액션 (6-12개월)\n\n"
        for action in long_term_actions:
            result += f"- **{action.get('title', '-')}** ({action.get('category', '-')})\n"

    # 자동 등록 안내
    if auto_registered:
        total_actions = sum(len(action_plan.get(period, []) or []) for period in ['immediate', 'short_term', 'mid_term', 'long_term'])
        result += f"""
---

## ✅ 액션 플랜 자동 등록 완료

추천된 {total_actions}개의 액션이 **action_progress_tracker**에 자동 등록되었습니다!

### 진행 상황 확인
Tool: action_progress_tracker
Input: {{ "action": "view" }}

### 액션 완료 표시
Tool: action_progress_tracker
Input: {{ "action": "complete", "action_id": "RAG_001" }}

"""

    # 다음 단계
    result += f"""
---

## 🚀 다음 단계

1. **우선순위 확인**: 위험도가 높은 영역부터 실행 계획을 세우세요.
2. **즉시 액션 실행**: 1주일 이내 실행 가능한 액션부터 시작하세요.
3. **진행 모니터링**: 월 1회 신용점수 변화를 확인하세요.
4. **재분석**: 3개월 후 다시 분석하여 진행 상황을 평가하세요.

**추천 Tool**:
- `credit_score_manager`: 신용점수 조회 및 관리
- `run_credit_analysis`: 종합 신용 분석 및 시나리오 비교

**💡 Tip**: RAG 시스템은 20개의 검증된 신용 회복 전략을 기반으로 개인 맞춤 추천을 제공합니다.
"""

    return result
