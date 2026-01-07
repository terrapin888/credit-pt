"""사용자 로그인 Tool (P1.1)

기능:
- 사용자 인증 (username + password)
- JWT 토큰 발급
- 마지막 로그인 시간 업데이트
"""

from mcp import types
from ..services.auth_service import verify_password, create_access_token
from ..services.user_data_db_service import UserDataDBService


async def auth_login(arguments: dict) -> list[types.TextContent]:
    """사용자 로그인

    Args:
        arguments: {
            "username": str,  # 사용자명
            "password": str   # 평문 비밀번호
        }

    Returns:
        list[types.TextContent]: 로그인 결과 및 JWT 토큰
    """
    username = arguments.get("username")
    password = arguments.get("password")

    # 입력 검증
    if not username or not password:
        return [types.TextContent(
            type="text",
            text="❌ 사용자명과 비밀번호는 필수입니다."
        )]

    # DB 서비스 초기화
    db_service = UserDataDBService()

    try:
        # 사용자 조회
        user_record = await db_service.backend.get_user_by_username(username)

        if not user_record:
            return [types.TextContent(
                type="text",
                text="❌ 로그인 실패: 사용자명 또는 비밀번호가 올바르지 않습니다."
            )]

        # 비밀번호 검증
        if not verify_password(password, user_record["password_hash"]):
            return [types.TextContent(
                type="text",
                text="❌ 로그인 실패: 사용자명 또는 비밀번호가 올바르지 않습니다."
            )]

        # JWT 토큰 발급
        user_id = user_record["user_id"]
        access_token = create_access_token({"sub": user_id})

        # 마지막 로그인 시간 업데이트
        await db_service.backend.update_last_login(user_id)

        result = f"""✅ 로그인 성공!

👤 사용자 정보:
- User ID: {user_id}
- Username: {username}
- Email: {user_record.get('email', 'N/A')}
- 마지막 로그인: {user_record.get('last_login_at', '첫 로그인')}

🔐 JWT Access Token:
{access_token}

⚠️ 이 토큰을 안전하게 보관하세요. 모든 API 요청 시 이 토큰을 사용해야 합니다.

📌 사용 방법:
다른 Tool 호출 시 `token` 파라미터에 위 토큰을 전달하세요.

예시:
{{
  "name": "credit_score_manager",
  "arguments": {{
    "token": "{access_token[:50]}...",
    "action": "get_score"
  }}
}}

⏰ 토큰 유효 기간: 1시간
"""

        return [types.TextContent(
            type="text",
            text=result
        )]

    except Exception as e:
        return [types.TextContent(
            type="text",
            text=f"❌ 로그인 중 오류 발생: {str(e)}"
        )]
