"""Rate Limiting 설정 (P1.4)

기능:
- slowapi 기반 rate limiting 설정
- IP 화이트리스트 관리
- 엔드포인트별 rate limit 설정
"""

import os
from typing import List, Dict


# ============================================================================
# 기본 Rate Limit 설정
# ============================================================================

# 기본 제한: 1분에 60회 요청
DEFAULT_RATE_LIMIT = os.getenv("RATE_LIMIT_DEFAULT", "60/minute")

# 인증 엔드포인트: 1분에 5회 (무차별 대입 공격 방지)
AUTH_RATE_LIMIT = os.getenv("RATE_LIMIT_AUTH", "5/minute")

# 일반 Tool 엔드포인트: 1분에 30회
TOOL_RATE_LIMIT = os.getenv("RATE_LIMIT_TOOL", "30/minute")

# Health check: 제한 없음 (모니터링용)
HEALTH_RATE_LIMIT = os.getenv("RATE_LIMIT_HEALTH", "300/minute")


# ============================================================================
# IP 화이트리스트 설정
# ============================================================================

def get_ip_whitelist() -> List[str]:
    """환경변수에서 IP 화이트리스트 로드

    환경변수 형식:
        RATE_LIMIT_WHITELIST="127.0.0.1,localhost,::1,192.168.1.100"

    Returns:
        List[str]: 화이트리스트 IP 목록
    """
    whitelist_str = os.getenv("RATE_LIMIT_WHITELIST", "127.0.0.1,localhost,::1")
    return [ip.strip() for ip in whitelist_str.split(",") if ip.strip()]


# 화이트리스트 IP (rate limiting 제외)
IP_WHITELIST = get_ip_whitelist()


# ============================================================================
# Rate Limit 활성화 여부
# ============================================================================

# Rate limiting 활성화 여부 (개발 환경에서는 비활성화 가능)
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true"


# ============================================================================
# 엔드포인트별 Rate Limit 매핑
# ============================================================================

ENDPOINT_RATE_LIMITS: Dict[str, str] = {
    # 인증 관련 (엄격)
    "/mcp/request:auth_register": AUTH_RATE_LIMIT,
    "/mcp/request:auth_login": AUTH_RATE_LIMIT,

    # Health check (느슨함)
    "/health": HEALTH_RATE_LIMIT,
    "/": HEALTH_RATE_LIMIT,

    # 기타 MCP 엔드포인트
    "/mcp/request": TOOL_RATE_LIMIT,
    "/sse": "10/minute",  # SSE 연결 제한
}


# ============================================================================
# 저장소 설정 (Rate limit 상태 저장)
# ============================================================================

# 메모리 기반 저장소 (단일 서버 환경)
# 프로덕션에서는 Redis 사용 권장
RATE_LIMIT_STORAGE = os.getenv("RATE_LIMIT_STORAGE", "memory")

# Redis 연결 정보 (RATE_LIMIT_STORAGE="redis"일 때)
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")


# ============================================================================
# 에러 응답 설정
# ============================================================================

RATE_LIMIT_ERROR_MESSAGE = {
    "error": "Too Many Requests",
    "message": "Rate limit exceeded. Please try again later.",
    "status_code": 429
}


# ============================================================================
# 로깅 설정
# ============================================================================

# Rate limit 초과 시 로그 남기기
RATE_LIMIT_LOG_VIOLATIONS = os.getenv("RATE_LIMIT_LOG_VIOLATIONS", "true").lower() == "true"


# ============================================================================
# 설정 출력 (디버깅용)
# ============================================================================

def print_rate_limit_config():
    """현재 Rate Limiting 설정 출력"""
    print("=" * 60)
    print("Rate Limiting Configuration")
    print("=" * 60)
    print(f"Enabled: {RATE_LIMIT_ENABLED}")
    print(f"Storage: {RATE_LIMIT_STORAGE}")
    print(f"Default Limit: {DEFAULT_RATE_LIMIT}")
    print(f"Auth Limit: {AUTH_RATE_LIMIT}")
    print(f"Tool Limit: {TOOL_RATE_LIMIT}")
    print(f"Health Limit: {HEALTH_RATE_LIMIT}")
    print(f"IP Whitelist: {', '.join(IP_WHITELIST)}")
    print(f"Log Violations: {RATE_LIMIT_LOG_VIOLATIONS}")
    print("=" * 60)


if __name__ == "__main__":
    print_rate_limit_config()
