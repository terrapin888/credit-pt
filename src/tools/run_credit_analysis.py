"""신용 분석 전문 MCP Tool (Tool 2b - Phase 2: JWT 인증 통합)"""
from mcp import types
from ..services.analysis_engine import CreditAnalysisEngine
from ..services.user_data_db_service import UserDataDBService
from ..services.credit_score_service import CreditScoreService
from ..services.mydata_service import MyDataService
from ..models.credit_analysis import StoredDataAnalysisRequest
from ..models.user_data import MyDataConsent, SpendingPattern
from ..utils.reliability_formatter import (
    format_reliability_section,
    format_reliability_warning,
    format_data_sources_summary
)
from ..utils.auth_helpers import get_user_id_from_auth, AuthenticationError, create_auth_error_response


async def run_credit_analysis(arguments: dict) -> list[types.TextContent]:
    """
    저장된 데이터 기반 종합 신용 분석 Tool 핸들러

    주요 기능:
    1. DB에 저장된 마이데이터 불러오기
    2. 신용점수 조회 (API or 저장값)
    3. 종합 신용 분석 (위험요소, 개선포인트)
    4. 상세한 권장사항 제공

    ** 사전 요구사항: 마이데이터가 DB에 저장되어 있어야 함 **
    -> get_mydata_summary Tool로 먼저 데이터 수집 필요

    Args:
        arguments: Tool 호출 인자
            - token: JWT 인증 토큰 (권장) 또는
            - user_id: 사용자 ID (하위 호환성)
            - analysis_scope: 분석 범위 (선택, 기본값: ["loan_status", "card_usage", "payment_history"])

    Returns:
        types.TextContent 리스트
    """
        # Phase 2: JWT 인증 처리

    try:

        user_id = await get_user_id_from_auth(arguments)

    except AuthenticationError as e:

        return create_auth_error_response(e)


    analysis_scope = arguments.get("analysis_scope", [
        "loan_status",
        "card_usage",
        "payment_history"
    ])

    db_service = UserDataDBService()
    engine = CreditAnalysisEngine()
    credit_service = CreditScoreService()
    mydata_service = MyDataService()

    # 동의 정보 파싱 (지출 패턴 분석용)
    transaction_info_consent = arguments.get("transaction_info_consent", False)

    try:
        # 1. DB에서 저장된 데이터 조회
        saved_data = db_service.get_saved_user_data(user_id)
        credit_score_data = db_service.get_credit_score(user_id)

        # 2. 필수 데이터 체크
        missing_data = []
        available_data = []

        # 신용점수 체크
        if credit_score_data:
            available_data.append(f"✅ 신용점수: {credit_score_data.score}점 ({credit_score_data.grade})")

            # 신용거래기간 체크
            if credit_score_data.credit_history_age:
                years = credit_score_data.credit_history_age // 12
                months = credit_score_data.credit_history_age % 12
                available_data.append(f"✅ 신용거래기간: {years}년 {months}개월")
            else:
                missing_data.append("❌ 신용거래기간 (credit_history_age)")

            # 월 소득 체크
            if credit_score_data.monthly_income:
                available_data.append(f"✅ 월 소득: {credit_score_data.monthly_income:,}원")
            else:
                missing_data.append("❌ 월 소득 (monthly_income)")
        else:
            missing_data.append("❌ 신용점수 (credit_score)")
            missing_data.append("❌ 신용거래기간 (credit_history_age)")
            missing_data.append("❌ 월 소득 (monthly_income)")

        # 대출 정보 체크
        if saved_data and saved_data.loans:
            available_data.append(f"✅ 대출 정보: {len(saved_data.loans)}건")
        else:
            missing_data.append("❌ 대출 정보 (loans)")

        # 카드 정보 체크
        if saved_data and saved_data.cards:
            available_data.append(f"✅ 카드 정보: {len(saved_data.cards)}건")
        else:
            missing_data.append("❌ 카드 정보 (cards)")

        # 필수 데이터가 부족하면 안내 메시지 반환
        if missing_data:
            available_str = "\n".join(available_data) if available_data else "없음"
            missing_str = "\n".join(missing_data)

            return [types.TextContent(
                type="text",
                text=f"""# ⚠️ ML 분석에 필요한 데이터가 부족합니다

## 현재 보유 데이터
{available_str}

## 누락된 데이터
{missing_str}

---

## 📝 데이터 입력 방법

**1. 신용점수 + 신용거래기간 + 월 소득 입력**
```
Tool: credit_score_manager
Input: {{
  "user_id": "{user_id}",
  "action": "save_user_input",
  "credit_score": 650,
  "credit_grade": "6등급",
  "source_agency": "NICE",
  "check_date": "2025-11-28",
  "credit_history_age": 24,
  "monthly_income": 3500000
}}
```

**2. 대출 정보 입력**
```
Tool: get_mydata_summary
Input: {{
  "user_id": "{user_id}",
  "action": "save_loan_data",
  "user_data": {{
    "loans": [{{
      "institution": "신한은행",
      "loan_type": "신용대출",
      "principal": 30000000,
      "balance": 30000000,
      "interest_rate": 5.5,
      "monthly_payment": 1350000,
      "overdue_count": 0
    }}]
  }}
}}
```

**3. 카드 정보 입력**
```
Tool: get_mydata_summary
Input: {{
  "user_id": "{user_id}",
  "action": "save_card_data",
  "user_data": {{
    "cards": [{{
      "institution": "삼성카드",
      "credit_limit": 5000000,
      "current_usage": 2500000,
      "overdue_count": 0
    }}]
  }}
}}
```

모든 데이터 입력 후 다시 분석을 실행해주세요.
"""
            )]

        # 3. 신용점수 조회 (이미 위에서 체크했으므로 바로 사용)
        from ..models.credit_score import CreditScoreRequest
        credit_score_request = CreditScoreRequest(user_id=user_id)
        credit_score_info = await credit_service.get_credit_score(credit_score_request)

        # 3. 분석 요청 생성
        request = StoredDataAnalysisRequest(
            user_id=user_id,
            credit_score=credit_score_info.credit_score,  # CreditScoreInfo에서 CreditScore 추출
            saved_data=saved_data,
            analysis_scope=analysis_scope
        )

        # 4. 종합 신용 분석 실행
        analysis = await engine.analyze_from_stored_data(request)

        # 4-1. 분석 결과 DB 저장 (credit_recovery_planner에서 재사용)
        db_service.save_credit_analysis(user_id, analysis)

        # 5. 지출 패턴 분석 (거래내역 동의 시)
        spending_pattern = None
        if transaction_info_consent:
            try:
                consent = MyDataConsent(
                    user_id=user_id,
                    transaction_info_consent=True
                )
                result = await mydata_service.analyze_spending_pattern(user_id, consent, months=3)
                if isinstance(result, SpendingPattern):
                    spending_pattern = result
            except Exception:
                pass

        # 6. 결과 포맷팅
        result_text = f"""# 🎯 종합 신용 분석 결과

사용자 ID: {user_id}

## 1. 신용점수 정보
- **신용점수**: {analysis.credit_score_info.credit_score.score}점
- **신용등급**: {analysis.credit_score_info.credit_score.grade}
- **데이터 출처**: {analysis.credit_score_info.credit_score.source.value}
- **신뢰도**: {analysis.credit_score_info.reliability.description}
- **조회일**: {analysis.credit_score_info.credit_score.check_date.strftime('%Y-%m-%d')}

## 2. 부채 현황
- 총 부채액: {analysis.debt_info.total_debt:,}원
- 월 상환액: {analysis.debt_info.monthly_payment:,}원
- 부채비율: {analysis.debt_info.debt_ratio:.1f}%

### 대출 상세
"""

        # 대출 정보
        if analysis.debt_info.loan_details:
            for i, loan in enumerate(analysis.debt_info.loan_details, 1):
                result_text += f"""
**대출 {i}**
- 기관: {loan['institution']}
- 종류: {loan['type']}
- 잔액: {loan['balance']:,}원
- 금리: {loan['rate']}%
- 월 상환액: {loan['monthly_payment']:,}원
- 연체 횟수: {loan['overdue_count']}회
"""
        else:
            result_text += "\n대출이 없습니다.\n"

        # 카드 정보
        result_text += "\n### 신용카드 상세\n"
        if analysis.debt_info.card_details:
            for i, card in enumerate(analysis.debt_info.card_details, 1):
                result_text += f"""
**카드 {i}**
- 기관: {card['institution']}
- 카드명: {card['name']}
- 한도: {card['limit']:,}원
- 사용액: {card['usage']:,}원
- 사용률: {card['usage_rate']:.1f}%
- 연체 횟수: {card['overdue_count']}회
"""
        else:
            result_text += "\n신용카드가 없습니다.\n"

        # 신용 개선 가능성 점수
        result_text += f"""
## 3. 신용 개선 가능성 점수
- 종합 점수: {analysis.credit_improvement.overall_score}/100
- DSR 점수: {analysis.credit_improvement.dsr_score}/100 (가중치 40%)
- 카드 사용률 점수: {analysis.credit_improvement.card_usage_score}/100 (가중치 30%)
- 연체 이력 점수: {analysis.credit_improvement.overdue_score}/100 (가중치 30%)

> 💡 신용 개선 가능성 점수는 사용자가 직접 개선할 수 있는 요소를 평가합니다.

## 4. 위험 요소 ({len(analysis.risk_factors)}개)
"""

        # 위험 요소
        if analysis.risk_factors:
            for i, risk in enumerate(analysis.risk_factors, 1):
                severity_icon = "🔴" if risk.severity == "높음" else "🟡" if risk.severity == "보통" else "🟢"
                result_text += f"""
### {severity_icon} 위험 {i}: {risk.category}
- 심각도: {risk.severity}
- 설명: {risk.description}
- 영향: {risk.impact}
- 권장사항: {risk.recommendation}
"""
        else:
            result_text += "\n특별한 위험 요소가 발견되지 않았습니다.\n"

        # 개선 포인트
        result_text += f"\n## 5. 개선 포인트 ({len(analysis.improvement_points)}개)\n"
        if analysis.improvement_points:
            for point in analysis.improvement_points:
                result_text += f"""
### 우선순위 {point.priority}: {point.area}
- 현재 상태: {point.current_status}
- 목표 상태: {point.target_status}
- 예상 효과: {point.expected_impact}
- 실행 계획:
{chr(10).join(f"  {i}. {action}" for i, action in enumerate(point.action_plan, 1))}
- 예상 기간: {point.estimated_period}
"""
        else:
            result_text += "\n현재 상태가 양호합니다. 유지 관리에 집중하세요.\n"

        # 종합 평가
        result_text += f"""
## 6. 종합 평가
{analysis.overall_assessment}
"""

        # 신뢰도 섹션 (공통 포맷터 사용)
        result_text += f"\n{format_reliability_section(analysis.credit_score_info)}\n"

        # 데이터 출처 요약
        loan_count = len(analysis.debt_info.loan_details) if analysis.debt_info.loan_details else 0
        card_count = len(analysis.debt_info.card_details) if analysis.debt_info.card_details else 0
        result_text += format_data_sources_summary(
            analysis.credit_score_info,
            loan_count=loan_count,
            card_count=card_count
        )

        # 신뢰도 경고 (필요 시)
        warning = format_reliability_warning(analysis.credit_score_info)
        if warning:
            result_text += warning

        result_text += f"\n## 7. 추가 분석 안내\n{analysis.data_reliability_note}\n"

        # 지출 패턴 분석 (섹션 7.5)
        if spending_pattern:
            result_text += f"""
## 💰 지출 패턴 분석
- **분석 기간**: {spending_pattern.analysis_period}
- **총 지출액**: {spending_pattern.total_spending:,}원
- **월 평균 지출**: {spending_pattern.average_monthly_spending:,}원

### 카테고리별 지출
"""
            for category, amount in sorted(
                spending_pattern.spending_by_category.items(),
                key=lambda x: x[1],
                reverse=True
            ):
                percentage = (amount / spending_pattern.total_spending) * 100 if spending_pattern.total_spending > 0 else 0
                result_text += f"- **{category}**: {amount:,}원 ({percentage:.1f}%)\n"

            # 위험 지출 항목
            if spending_pattern.risky_spendings:
                result_text += f"\n### 🔴 위험 지출 항목 ({len(spending_pattern.risky_spendings)}개)\n"
                result_text += "*신용점수에 악영향을 주는 지출*\n"
                for risky in spending_pattern.risky_spendings:
                    result_text += f"- **{risky.get('category', '기타')}**: {risky.get('amount', 0):,}원 - {risky.get('impact', '')}\n"

            # 절약 기회
            if spending_pattern.saving_opportunities:
                result_text += f"\n### 💡 절약 기회 ({len(spending_pattern.saving_opportunities)}개)\n"
                for opportunity in spending_pattern.saving_opportunities:
                    result_text += f"- **{opportunity.get('category', '기타')}**: {opportunity.get('saving_potential', 0):,}원 절약 가능 - {opportunity.get('action', '')}\n"

        # 예상 개선 효과
        if analysis.expected_improvement:
            improvement = analysis.expected_improvement
            result_text += f"""
## 8. 예상 개선 효과
- 현재 점수: {improvement['current_score']}점 ({improvement['current_grade']})
- 목표 점수: {improvement['expected_score']}점 ({improvement['expected_grade']})
- 향상 범위: {improvement['improvement_range']}
- 달성 기간: {improvement['achievement_period']}
- 조건: {improvement['conditions']}
"""

        # 시나리오 비교 (v0.5.0 신규)
        if hasattr(analysis, 'scenario_comparison') and analysis.scenario_comparison:
            sc = analysis.scenario_comparison
            result_text += f"""
---
## 🎯 9. 시나리오 비교 분석

당신의 상황에 맞는 **{len(sc.scenarios)}가지 개선 시나리오**를 자동으로 분석했습니다.

"""
            for i, scenario in enumerate(sc.scenarios, 1):
                # 추천 시나리오 표시
                recommend_badge = " ⭐ **추천**" if scenario.scenario_name == sc.recommended_scenario else ""

                result_text += f"""### 시나리오 {i}: {scenario.scenario_name}{recommend_badge}
> {scenario.description}

| 항목 | 내용 |
|------|------|
| 예상 점수 변화 | **+{scenario.expected_score_change}점** → {scenario.expected_score_after}점 |
| 예상 비용 | {scenario.estimated_cost:,}원 |
| 난이도 | {scenario.difficulty} |
| 효과 발현 | {scenario.time_to_effect} |

**실행 단계:**
"""
                for step in scenario.action_steps:
                    result_text += f"- {step}\n"

                if scenario.interest_saved:
                    result_text += f"\n💰 연간 이자 절감: {scenario.interest_saved:,}원\n"

                result_text += "\n"

            # 추천 및 최적 경로
            result_text += f"""### 📍 추천 시나리오
**{sc.recommended_scenario}** - {sc.recommended_reason}

### 🛤️ 최적 실행 순서
"""
            for path in sc.optimal_path:
                result_text += f"- {path}\n"

        result_text += f"""
---
## 📌 추천 다음 단계

**1. 위 시나리오 중 선택하여 실행**
→ 추천 시나리오부터 시작하세요

**2. 금융상품 매칭** (즉시 실행 가능)
```
Tool: public_product_matcher
Input: {{
  "user_id": "{user_id}",
  "current_credit_score": {analysis.credit_score_info.credit_score.score},
  "debt_ratio": {analysis.debt_info.debt_ratio:.1f}
}}
```
→ 현재 신용 상태에 맞는 금융상품 추천

**3. 신용 회복 계획 수립** (선택사항)
```
Tool: credit_recovery_planner
```
→ 단기/중기/장기 실행 로드맵 제공
"""

        return [types.TextContent(type="text", text=result_text)]

    except Exception as e:
        import traceback

        return [types.TextContent(
            type="text",
            text=f"""# ❌ 분석 실패

오류: {str(e)}

상세 오류:
```
{traceback.format_exc()}
```

## 확인사항
1. 마이데이터가 DB에 저장되어 있는지 확인
2. 신용점수 정보가 있는지 확인

다시 시도하거나 관리자에게 문의하세요.
"""
        )]
