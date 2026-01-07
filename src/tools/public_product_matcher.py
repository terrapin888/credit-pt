"""금융상품 매칭 MCP Tool"""
from mcp import types
from ..models.financial_product import ProductMatchRequest
from ..services.public_data_service import PublicDataService
from ..utils.auth_helpers import get_user_id_from_auth, AuthenticationError, create_auth_error_response


async def public_product_matcher(arguments: dict) -> list[types.TextContent]:
    """
    금융상품 매칭 Tool 핸들러

    주요 기능:
    1. 현재 신용상태 기반 적합 상품 검색
    2. 승인 가능성 평가 (데이터 신뢰도 고려)
    3. 즉시/개선후/장기 카테고리별 추천
    4. 신청 전략 제시

    Args:
        arguments: Tool 호출 인자
            - token: JWT 인증 토큰 (권장) 또는
            - user_id: 사용자 ID (하위 호환성)
            - current_credit_score: 현재 신용점수
            - debt_ratio: 부채비율
            - data_source: 데이터 출처
            - monthly_income: 월 소득 (선택)
            - target_purpose: 목적

    Returns:
        types.TextContent 리스트
    """
    service = PublicDataService()

    try:
        # 매칭 요청 생성
        request = ProductMatchRequest(
            user_id=arguments["user_id"],
            current_credit_score=arguments["current_credit_score"],
            debt_ratio=arguments["debt_ratio"],
            data_source=arguments["data_source"],
            monthly_income=arguments.get("monthly_income"),
            target_purpose=arguments.get("target_purpose", "대출 통합 및 금리 절약")
        )

        # 상품 매칭 실행
        result = await service.match_products(request)

        # 결과 포맷팅
        result_text = f"""# 🏦 금융상품 매칭 결과

## 📋 매칭 조건
- **신용점수**: {request.current_credit_score}점
- **부채비율**: {request.debt_ratio:.1f}%
- **데이터 출처**: {request.data_source}
- **목적**: {request.target_purpose}
- **총 매칭 상품 수**: {result.total_matches}개

---

"""

        # 즉시 신청 가능한 상품
        if result.immediate_options:
            result_text += f"## ✅ 즉시 신청 가능 ({len(result.immediate_options)}개)\n"
            result_text += "*현재 신용상태로 바로 신청 가능한 상품*\n\n"

            for i, match in enumerate(result.immediate_options, 1):
                product = match.product
                result_text += f"""
### {i}. {product.product_name}
**기관**: {product.institution} | **유형**: {product.product_type.value}

**승인 가능성**: {match.approval_probability} (매칭 점수: {match.match_score}/100)

**상품 조건**:
- 신용점수: {product.min_credit_score}~{product.max_credit_score}점
- 금리: {product.interest_rate_min}~{product.interest_rate_max}%
- 최대한도: {product.max_amount:,}원

**예상 혜택**:
{match.expected_benefit}
{f"💰 월 절약액: {match.monthly_saving:,}원" if match.monthly_saving else ""}

**추천 이유**:
{match.match_reason}

**가입 조건**:
{chr(10).join(f"- {cond}" for cond in product.eligibility)}

**신청 방법**:
- URL: {product.application_url or 'N/A'}
- 문의: {product.contact or 'N/A'}

{f"📌 **신뢰도 안내**: {match.reliability_note}" if match.reliability_note else ""}

---
"""

        # 개선 후 가능한 상품
        if result.after_improvement:
            result_text += f"\n## 🔄 개선 후 가능 ({len(result.after_improvement)}개)\n"
            result_text += "*신용 개선 후 신청 가능한 더 나은 조건 상품*\n\n"

            for i, match in enumerate(result.after_improvement, 1):
                product = match.product
                result_text += f"""
### {i}. {product.product_name}
**기관**: {product.institution} | **유형**: {product.product_type.value}

**승인 가능성**: {match.approval_probability} (매칭 점수: {match.match_score}/100)

**상품 조건**:
- 신용점수: {product.min_credit_score}~{product.max_credit_score}점
- 금리: {product.interest_rate_min}~{product.interest_rate_max}%

**예상 혜택**:
{match.expected_benefit}

**추천 이유**:
{match.match_reason}

**필요한 개선사항**:
{chr(10).join(f"✓ {imp}" for imp in match.required_improvements) if match.required_improvements else "N/A"}

**신청 전략**:
{match.application_strategy}

---
"""

        # 장기 목표 상품
        if result.long_term_goals:
            result_text += f"\n## 🎯 장기 목표 ({len(result.long_term_goals)}개)\n"
            result_text += "*장기 신용 개선 후 목표할 수 있는 우수 조건 상품*\n\n"

            for i, match in enumerate(result.long_term_goals, 1):
                product = match.product
                result_text += f"""
### {i}. {product.product_name}
**기관**: {product.institution} | **유형**: {product.product_type.value}

**상품 조건**:
- 신용점수: {product.min_credit_score}~{product.max_credit_score}점
- 금리: {product.interest_rate_min}~{product.interest_rate_max}%
- 최대한도: {product.max_amount:,}원

**예상 혜택**:
{match.expected_benefit}

**추천 이유**:
{match.match_reason}

---
"""

        # 전체 신청 전략
        result_text += f"""
## 📝 전체 신청 전략
{result.application_strategy}

## 💡 데이터 개선시 혜택
{result.data_improvement_benefit}
"""

        # 주의사항
        if result.warnings:
            result_text += "\n## ⚠️ 주의사항\n"
            for warning in result.warnings:
                result_text += f"- {warning}\n"

        # 추천사항
        if result.recommendations:
            result_text += "\n## ✨ 추천사항\n"
            for recommendation in result.recommendations:
                result_text += f"- {recommendation}\n"

        result_text += """
---
**다음 단계**:
1. 즉시 신청 가능한 상품 검토 및 선택
2. 필요시 추가 서류 준비
3. 승인 확률 높은 순서로 신청
4. 개선 계획 병행 추진
"""

        return [types.TextContent(type="text", text=result_text)]

    except Exception as e:
        return [types.TextContent(
            type="text",
            text=f"""# ❌ 매칭 오류

{str(e)}

입력 정보를 확인하고 다시 시도해주세요.

**필수 정보**:
- user_id
- current_credit_score (300-850)
- debt_ratio (0-100)
- data_source
"""
        )]
