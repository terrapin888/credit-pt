"""JWT 인증 서비스 (P1.1)

기능:
- JWT 토큰 생성 (access token)
- JWT 토큰 검증 및 디코딩
- 비밀번호 해싱 (bcrypt)
- 토큰 기반 사용자 인증
"""

import os
from datetime import datetime, timedelta
from typing import Optional, Dict

from jose import JWTError, jwt
import bcrypt

# ============================================================================
# 설정
# ============================================================================

# JWT 시크릿 키 (환경변수에서 로드, 없으면 기본값)
SECRET_KEY = os.getenv("JWT_SECRET_KEY", "credit-pt-mcp-secret-key-change-in-production")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60  # 1시간

# ============================================================================
# 비밀번호 관련 함수
# ============================================================================

def hash_password(password: str) -> str:
    """비밀번호를 bcrypt로 해싱

    Args:
        password: 평문 비밀번호

    Returns:
        str: 해싱된 비밀번호 (문자열 형식)
    """
    # bcrypt는 bytes를 입력으로 받으므로 인코딩
    password_bytes = password.encode('utf-8')

    # salt 생성 및 해싱
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password_bytes, salt)

    # bytes를 문자열로 변환해서 반환
    return hashed.decode('utf-8')


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """비밀번호 검증

    Args:
        plain_password: 입력된 평문 비밀번호
        hashed_password: 저장된 해시 비밀번호

    Returns:
        bool: 일치 여부
    """
    # 문자열을 bytes로 변환
    password_bytes = plain_password.encode('utf-8')
    hashed_bytes = hashed_password.encode('utf-8')

    # bcrypt로 검증
    return bcrypt.checkpw(password_bytes, hashed_bytes)


# ============================================================================
# JWT 토큰 관련 함수
# ============================================================================

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """JWT Access Token 생성

    Args:
        data: 토큰에 포함할 데이터 (일반적으로 {"sub": user_id})
        expires_delta: 만료 시간 (지정하지 않으면 기본 60분)

    Returns:
        str: JWT 토큰 문자열
    """
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)

    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow()  # issued at
    })

    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> Optional[Dict]:
    """JWT Access Token 디코딩 및 검증

    Args:
        token: JWT 토큰 문자열

    Returns:
        Optional[Dict]: 디코딩된 페이로드 (검증 실패 시 None)
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload

    except JWTError:
        return None


def get_user_id_from_token(token: str) -> Optional[str]:
    """JWT 토큰에서 user_id 추출

    Args:
        token: JWT 토큰 문자열

    Returns:
        Optional[str]: user_id (검증 실패 시 None)
    """
    payload = decode_access_token(token)

    if payload is None:
        return None

    user_id: str = payload.get("sub")
    return user_id


# ============================================================================
# 사용자 인증 헬퍼
# ============================================================================

async def authenticate_user(username: str, password: str, db_service) -> Optional[str]:
    """사용자 인증 (username + password)

    Args:
        username: 사용자명
        password: 평문 비밀번호
        db_service: 데이터베이스 서비스 인스턴스

    Returns:
        Optional[str]: 인증 성공 시 user_id, 실패 시 None
    """
    # 데이터베이스에서 사용자 조회
    user_record = await db_service.get_user_by_username(username)

    if not user_record:
        return None

    # 비밀번호 검증
    if not verify_password(password, user_record["password_hash"]):
        return None

    return user_record["user_id"]


# ============================================================================
# 토큰 검증 데코레이터 (향후 FastAPI dependency로 사용 가능)
# ============================================================================

def verify_token_or_raise(token: str) -> str:
    """토큰 검증 및 user_id 반환 (실패 시 예외 발생)

    Args:
        token: JWT 토큰 문자열

    Returns:
        str: user_id

    Raises:
        ValueError: 토큰이 유효하지 않은 경우
    """
    user_id = get_user_id_from_token(token)

    if user_id is None:
        raise ValueError("Invalid or expired token")

    return user_id


# ============================================================================
# 테스트용 함수
# ============================================================================

if __name__ == "__main__":
    # 비밀번호 해싱 테스트
    password = "test1234"
    hashed = hash_password(password)
    print(f"Password: {password}")
    print(f"Hashed: {hashed}")
    print(f"Verify: {verify_password(password, hashed)}")
    print()

    # JWT 토큰 테스트
    token = create_access_token({"sub": "test_user"})
    print(f"Token: {token}")

    decoded = decode_access_token(token)
    print(f"Decoded: {decoded}")

    user_id = get_user_id_from_token(token)
    print(f"User ID: {user_id}")
