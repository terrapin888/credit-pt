"""사용자 등록 Tool (P1.1)

기능:
- 새 사용자 계정 생성
- 비밀번호 bcrypt 해싱
- JWT 토큰 발급
"""

import uuid
from mcp import types
from ..services.auth_service import hash_password, create_access_token
from ..services.user_data_db_service import UserDataDBService


async def auth_register(arguments: dict) -> list[types.TextContent]:
    """사용자 등록

    Args:
        arguments: {
            "username": str,  # 사용자명 (로그인 ID)
            "password": str,  # 평문 비밀번호
            "email": str (optional)  # 이메일
        }

    Returns:
        list[types.TextContent]: 등록 결과 및 JWT 토큰
    """
    username = arguments.get("username")
    password = arguments.get("password")
    email = arguments.get("email")

    # 입력 검증
    if not username or not password:
        return [types.TextContent(
            type="text",
            text="❌ 사용자명과 비밀번호는 필수입니다."
        )]

    if len(username) < 3:
        return [types.TextContent(
            type="text",
            text="❌ 사용자명은 최소 3자 이상이어야 합니다."
        )]

    if len(password) < 6:
        return [types.TextContent(
            type="text",
            text="❌ 비밀번호는 최소 6자 이상이어야 합니다."
        )]

    # 사용자 ID 생성 (UUID)
    user_id = str(uuid.uuid4())

    # 비밀번호 해싱
    password_hash = hash_password(password)

    # DB에 저장
    db_service = UserDataDBService()

    try:
        success = await db_service.backend.create_user(
            user_id=user_id,
            username=username,
            password_hash=password_hash,
            email=email
        )

        if not success:
            return [types.TextContent(
                type="text",
                text=f"❌ 사용자 등록 실패: 사용자명 '{username}'이 이미 존재합니다."
            )]

        # JWT 토큰 발급
        access_token = create_access_token({"sub": user_id})

        result = f"""✅ 사용자 등록 성공!

👤 사용자 정보:
- User ID: {user_id}
- Username: {username}
- Email: {email if email else "N/A"}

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
"""

        return [types.TextContent(
            type="text",
            text=result
        )]

    except Exception as e:
        return [types.TextContent(
            type="text",
            text=f"❌ 사용자 등록 중 오류 발생: {str(e)}"
        )]
