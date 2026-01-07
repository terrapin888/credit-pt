"""Rate Limiting 미들웨어 (P1.4)

기능:
- slowapi 기반 rate limiting
- IP 화이트리스트 체크
- 엔드포인트별 개별 제한
- 429 에러 응답
"""

import os
import builtins

# ============================================================================
# Windows 인코딩 문제 해결 (P1.4 - Bugfix)
# ============================================================================
# Starlette Config가 .env 파일을 읽을 때 cp949 인코딩 에러 방지
# Python의 기본 open() 함수를 UTF-8 기본값으로 monkeypatch
_original_open = builtins.open

def utf8_open(file, mode='r', *args, **kwargs):
    """UTF-8을 기본 인코딩으로 사용하는 open() 함수

    Windows에서 Starlette Config가 .env 파일을 읽을 때
    cp949 대신 UTF-8을 사용하도록 강제
    """
    if 'b' not in mode and 'encoding' not in kwargs:
        kwargs['encoding'] = 'utf-8'
    return _original_open(file, mode, *args, **kwargs)

# open() 함수를 monkeypatch (slowapi import 전에 실행 필요)
builtins.open = utf8_open

from typing import Callable
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from ..config import rate_limit_config


# ============================================================================
# Rate Limiter 초기화
# ============================================================================

def get_client_identifier(request: Request) -> str:
    """클라이언트 식별자 반환 (IP 주소 기반)

    Args:
        request: FastAPI Request 객체

    Returns:
        str: 클라이언트 IP 주소
    """
    # X-Forwarded-For 헤더 확인 (프록시/로드밸런서 뒤)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()

    # X-Real-IP 헤더 확인
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip

    # 직접 연결
    return get_remote_address(request)


def is_whitelisted_ip(request: Request) -> bool:
    """IP가 화이트리스트에 있는지 확인

    Args:
        request: FastAPI Request 객체

    Returns:
        bool: True if whitelisted, False otherwise
    """
    client_ip = get_client_identifier(request)

    # 화이트리스트 체크
    if client_ip in rate_limit_config.IP_WHITELIST:
        return True

    # localhost 변형 체크
    localhost_variations = ["127.0.0.1", "localhost", "::1", "0.0.0.0"]
    if client_ip in localhost_variations:
        return True

    return False


def custom_key_func(request: Request) -> str:
    """Rate limiting 키 함수 (화이트리스트 고려)

    Args:
        request: FastAPI Request 객체

    Returns:
        str: Rate limiting 키 (화이트리스트면 특수 키)
    """
    if is_whitelisted_ip(request):
        # 화이트리스트 IP는 제한 없음 (고유 키 사용)
        return f"whitelist:{get_client_identifier(request)}"

    # 일반 IP는 정상적으로 제한
    return get_client_identifier(request)


# Rate Limiter 인스턴스 생성
limiter = Limiter(
    key_func=custom_key_func,
    default_limits=[rate_limit_config.DEFAULT_RATE_LIMIT],
    enabled=rate_limit_config.RATE_LIMIT_ENABLED,
    storage_uri="memory://",  # 메모리 기반 저장소 (단일 서버)
    headers_enabled=False,  # Dict 반환 함수와 호환성 문제로 비활성화
    strategy="fixed-window"
)


# ============================================================================
# Rate Limit 초과 핸들러
# ============================================================================

async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded) -> JSONResponse:
    """Rate limit 초과 시 커스텀 응답

    Args:
        request: FastAPI Request 객체
        exc: Rate limit 초과 예외

    Returns:
        JSONResponse: 429 에러 응답
    """
    client_ip = get_client_identifier(request)
    endpoint = f"{request.method} {request.url.path}"

    return JSONResponse(
        status_code=429,
        content={
            "error": "Too Many Requests",
            "message": f"Rate limit exceeded for {endpoint}. Please try again later.",
            "retry_after": getattr(exc, "retry_after", 60)  # 재시도 가능 시간 (초)
        }
    )


# ============================================================================
# Rate Limit 적용 유틸리티
# ============================================================================

def get_rate_limit_for_endpoint(endpoint: str, tool_name: str = None) -> str:
    """엔드포인트에 맞는 rate limit 반환

    Args:
        endpoint: 엔드포인트 경로 (예: "/mcp/request")
        tool_name: Tool 이름 (예: "auth_login")

    Returns:
        str: Rate limit 문자열 (예: "5/minute")
    """
    # Tool 이름이 있으면 세부 매핑 확인
    if tool_name:
        full_endpoint = f"{endpoint}:{tool_name}"
        if full_endpoint in rate_limit_config.ENDPOINT_RATE_LIMITS:
            return rate_limit_config.ENDPOINT_RATE_LIMITS[full_endpoint]

    # 엔드포인트 매핑 확인
    if endpoint in rate_limit_config.ENDPOINT_RATE_LIMITS:
        return rate_limit_config.ENDPOINT_RATE_LIMITS[endpoint]

    # 기본 제한 반환
    return rate_limit_config.DEFAULT_RATE_LIMIT


# ============================================================================
# 미들웨어 초기화 함수
# ============================================================================

def setup_rate_limiting(app):
    """Rate limiting을 FastAPI 앱에 추가

    Args:
        app: FastAPI 애플리케이션 인스턴스
    """
    # Rate limiter를 앱 state에 저장
    app.state.limiter = limiter

    # 예외 핸들러 등록
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

    pass


# ============================================================================
# Decorator 예제
# ============================================================================

# 사용 예시 (server.py에서):
#
# from src.middleware.rate_limit import limiter, get_rate_limit_for_endpoint
#
# @app.post("/mcp/request")
# @limiter.limit(get_rate_limit_for_endpoint("/mcp/request"))
# async def handle_request(request: Request):
#     ...
