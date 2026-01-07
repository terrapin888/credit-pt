"""인증 헬퍼 함수 (Phase 2 - Tool 리팩토링용)

기능:
- Tool에서 JWT 인증과 하위 호환성을 쉽게 처리
- 토큰 우선, user_id fallback 로직
- 일관된 에러 메시지 제공
"""

from typing import Optional
from mcp import types
from ..services.auth_service import get_user_id_from_token


class AuthenticationError(Exception):
    """인증 실패 예외"""
    pass


async def get_user_id_from_auth(arguments: dict) -> str:
    """Tool arguments에서 user_id 추출 (JWT 우선, user_id fallback)

    우선순위:
    1. token이 있으면 JWT 검증 후 user_id 추출
    2. token이 없으면 user_id 직접 사용 (하위 호환성)

    Args:
        arguments: Tool 호출 인자
            - token: JWT 토큰 (선택)
            - user_id: 사용자 ID (선택, token 없을 때만)

    Returns:
        str: user_id

    Raises:
        AuthenticationError: 인증 정보가 없거나 유효하지 않은 경우
    """
    token = arguments.get("token")
    user_id = arguments.get("user_id")

    # 1순위: JWT 토큰 검증
    if token:
        extracted_user_id = get_user_id_from_token(token)

        if extracted_user_id is None:
            raise AuthenticationError(
                "Invalid or expired token. Please login again to get a new token."
            )

        return extracted_user_id

    # 2순위: user_id 직접 사용 (하위 호환성)
    if user_id:
        return user_id

    # 둘 다 없으면 에러
    raise AuthenticationError(
        "Authentication required. Please provide either 'token' (JWT) or 'user_id'."
    )


def create_auth_error_response(error: AuthenticationError) -> list[types.TextContent]:
    """인증 에러 응답 생성

    Args:
        error: AuthenticationError 예외

    Returns:
        list[types.TextContent]: MCP 응답 형식
    """
    return [types.TextContent(
        type="text",
        text=f"""# 🔒 인증 필요

{str(error)}

## 인증 방법

**방법 1: JWT 토큰 사용 (권장)**
1. 먼저 로그인하세요:
```
Tool: auth_login
Input: {{
  "username": "your_username",
  "password": "your_password"
}}
```

2. 받은 JWT 토큰을 사용하세요:
```
Tool: [원하는 Tool]
Input: {{
  "token": "eyJhbGc...",
  ...기타 파라미터
}}
```

**방법 2: user_id 직접 사용 (테스트용)**
```
Tool: [원하는 Tool]
Input: {{
  "user_id": "your_user_id",
  ...기타 파라미터
}}
```

⚠️ **주의**: 프로덕션 환경에서는 반드시 JWT 토큰을 사용하세요.
"""
    )]


def is_token_provided(arguments: dict) -> bool:
    """토큰이 제공되었는지 확인

    Args:
        arguments: Tool 호출 인자

    Returns:
        bool: 토큰 존재 여부
    """
    return "token" in arguments and arguments["token"] is not None


def get_auth_method(arguments: dict) -> str:
    """현재 사용 중인 인증 방법 확인

    Args:
        arguments: Tool 호출 인자

    Returns:
        str: "token", "user_id", 또는 "none"
    """
    if "token" in arguments and arguments["token"]:
        return "token"
    elif "user_id" in arguments and arguments["user_id"]:
        return "user_id"
    else:
        return "none"


# ============================================================================
# Tool 래퍼 데코레이터 (선택사항)
# ============================================================================

def require_auth(func):
    """Tool 함수에 인증 요구사항을 추가하는 데코레이터

    사용 예시:
    ```python
    @require_auth
    async def my_tool(arguments: dict) -> list[types.TextContent]:
        user_id = arguments["_user_id"]  # 자동으로 추출되어 추가됨
        ...
    ```
    """
    async def wrapper(arguments: dict) -> list[types.TextContent]:
        try:
            # 인증 처리
            user_id = await get_user_id_from_auth(arguments)

            # 추출된 user_id를 arguments에 추가
            arguments["_user_id"] = user_id

            # 원래 함수 호출
            return await func(arguments)

        except AuthenticationError as e:
            # 인증 에러 응답 반환
            return create_auth_error_response(e)

    return wrapper


# ============================================================================
# 유틸리티 함수
# ============================================================================

def extract_token_info(token: str) -> Optional[dict]:
    """JWT 토큰에서 정보 추출 (검증 없이)

    디버깅 또는 로깅용으로만 사용

    Args:
        token: JWT 토큰

    Returns:
        Optional[dict]: 토큰 페이로드 (실패 시 None)
    """
    from ..services.auth_service import decode_access_token
    return decode_access_token(token)


def mask_token(token: str, visible_chars: int = 10) -> str:
    """토큰을 마스킹하여 로그에 안전하게 출력

    Args:
        token: JWT 토큰
        visible_chars: 보이는 문자 수

    Returns:
        str: 마스킹된 토큰 (예: "eyJhbGci...***")
    """
    if not token:
        return "None"

    if len(token) <= visible_chars:
        return "***"

    return f"{token[:visible_chars]}...***"
