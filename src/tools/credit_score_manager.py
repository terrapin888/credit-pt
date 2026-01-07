"""신용점수 관리 MCP Tool (Phase 2: JWT 인증 통합)"""
from mcp import types
from ..models.credit_score import CreditScoreRequest, CreditScoreInput
from ..services.credit_score_service import CreditScoreService
from ..utils.auth_helpers import get_user_id_from_auth, AuthenticationError, create_auth_error_response


async def credit_score_manager(arguments: dict) -> list[types.TextContent]:
    """
    신용점수 관리 Tool 핸들러 (Phase 2: JWT 인증 통합)

    주요 기능:
    1. 신용점수 조회 (API 우선, 사용자 입력 fallback)
    2. 사용자 입력 신용점수 저장
    3. 데이터 신뢰도 평가

    Args:
        arguments: Tool 호출 인자
            - token: JWT 인증 토큰 (권장) 또는
            - user_id: 사용자 ID (하위 호환성)
            - action: get_score | save_user_input
            - force_user_input: 사용자 입력 강제 사용 (선택)
            - credit_score, credit_grade, source_agency, check_date: 사용자 입력시 필요

    Returns:
        TextContent 리스트
    """
    # Phase 2: JWT 인증 처리
    try:
        user_id = await get_user_id_from_auth(arguments)
    except AuthenticationError as e:
        return create_auth_error_response(e)

    service = CreditScoreService()
    action = arguments.get("action")

    try:
        if action == "get_score":
            # 신용점수 조회
            request = CreditScoreRequest(
                user_id=user_id,
                force_user_input=arguments.get("force_user_input", False)
            )

            result = await service.get_credit_score(request)

            # CreditScoreInfo 또는 CreditScoreUpdateRequest 반환
            if hasattr(result, 'credit_score'):
                # CreditScoreInfo 객체
                return [types.TextContent(
                    type="text",
                    text=f"""# 신용점수 조회 결과

## 📊 신용점수 정보
- **점수**: {result.credit_score.score}점
- **등급**: {result.credit_score.grade}
- **데이터 출처**: {result.credit_score.source.value}
- **확인일**: {result.credit_score.check_date.strftime('%Y년 %m월 %d일')}

## 🔍 데이터 신뢰도
- **신뢰도 등급**: {result.reliability.level.value}
- **신뢰도 점수**: {result.reliability.score}/100
- **설명**: {result.reliability.description}

## 📅 업데이트 상태
- **경과일수**: {result.days_since_check}일
- **업데이트 필요**: {"예" if result.update_required else "아니오"}
{f"- **안내**: {result.update_message}" if result.update_message else ""}

---
**다음 단계**: 이 신용점수 정보를 바탕으로 종합 신용 분석을 진행할 수 있습니다.
"""
                )]
            else:
                # CreditScoreUpdateRequest 객체 (사용자 입력 요청)
                return [types.TextContent(
                    type="text",
                    text=f"""# 신용점수 입력 요청

{result.message}

## 📝 입력 필요 정보
{chr(10).join(f"- **{key}**: {value}" for key, value in result.input_fields.items())}

## ℹ️ 안내사항
{result.validation_note}

---
**입력 방법**: `save_user_input` 액션으로 신용점수 정보를 저장해주세요.
"""
                )]

        elif action == "save_user_input":
            # 사용자 입력 신용점수 저장
            from datetime import datetime
            from pydantic import ValidationError

            try:
                # 입력 전처리 (대소문자 정규화, 공백 제거)
                source_agency = arguments["source_agency"].strip().upper()
                credit_grade = arguments["credit_grade"].strip()

                user_input = CreditScoreInput(
                    user_id=user_id,
                    score=arguments["credit_score"],
                    grade=credit_grade,
                    source_agency=source_agency,
                    check_date=datetime.fromisoformat(arguments["check_date"]),
                    credit_history_age=arguments.get("credit_history_age"),
                    monthly_income=arguments.get("monthly_income")
                )

                result = await service.save_user_input(user_input)
            except ValidationError as e:
                # Pydantic 검증 오류를 사용자 친화적 메시지로 변환
                error_messages = []
                for error in e.errors():
                    field = error['loc'][0] if error['loc'] else 'unknown'
                    msg = error['msg']
                    error_messages.append(f"- **{field}**: {msg}")

                return [types.TextContent(
                    type="text",
                    text=f"""# ❌ 입력 검증 오류

다음 항목을 확인해주세요:

{chr(10).join(error_messages)}

## 💡 입력 가이드
- **신용점수**: 300~850 범위의 숫자 (예: 650)
- **신용등급**: 1~10 사이 숫자 (예: 6 또는 6등급)
- **조회처**: NICE 또는 KCB (대소문자 구분 없음)
- **확인일자**: YYYY-MM-DD 형식 (예: 2025-11-01)

다시 시도해주세요.
"""
                )]

            return [types.TextContent(
                type="text",
                text=f"""# ✅ 신용점수 저장 완료

## 📊 저장된 정보
- **점수**: {result.credit_score.score}점
- **등급**: {result.credit_score.grade}
- **조회처**: {user_input.source_agency}
- **확인일**: {result.credit_score.check_date.strftime('%Y년 %m월 %d일')}

## 🔍 데이터 신뢰도
- **신뢰도 등급**: {result.reliability.level.value}
- **신뢰도 점수**: {result.reliability.score}/100
- **설명**: {result.reliability.description}

---
**다음 단계**: 저장된 신용점수로 종합 신용 분석을 진행할 수 있습니다.
"""
            )]

        else:
            return [types.TextContent(
                type="text",
                text=f"❌ 알 수 없는 액션: {action}\n지원 액션: get_score, save_user_input"
            )]

    except Exception as e:
        return [types.TextContent(
            type="text",
            text=f"❌ 오류 발생: {str(e)}\n\n상세 정보를 확인하고 다시 시도해주세요."
        )]
