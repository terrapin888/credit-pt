"""
환경 변수 설정 및 검증
v0.5.0: Mock 데이터 제거, 실제 데이터 우선 정책
"""
import os
import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class Config:
    """Credit.PT MCP 환경 설정"""

    # Database
    USE_POSTGRES: bool = os.getenv("USE_POSTGRES", "false").lower() == "true"
    DB_PATH: str = os.getenv("DB_PATH", "./data/credit_pt.db")

    # PostgreSQL (USE_POSTGRES=true 일 때)
    POSTGRES_USER: str = os.getenv("POSTGRES_USER", "credit_pt")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD", "")
    POSTGRES_DB: str = os.getenv("POSTGRES_DB", "credit_pt_db")
    POSTGRES_HOST: str = os.getenv("POSTGRES_HOST", "localhost")
    POSTGRES_PORT: int = int(os.getenv("POSTGRES_PORT", "5432"))

    # 신용평가 API (선택사항)
    NICE_API_KEY: Optional[str] = os.getenv("NICE_API_KEY") or None
    NICE_API_URL: str = os.getenv("NICE_API_URL", "https://api.nice.co.kr")
    KCB_API_KEY: Optional[str] = os.getenv("KCB_API_KEY") or None
    KCB_API_URL: str = os.getenv("KCB_API_URL", "https://api.kcb.co.kr")

    # 마이데이터 API (선택사항)
    MYDATA_API_URL: str = os.getenv("MYDATA_API_URL", "https://developers.mydatakorea.org")
    MYDATA_CLIENT_ID: Optional[str] = os.getenv("MYDATA_CLIENT_ID") or None
    MYDATA_CLIENT_SECRET: Optional[str] = os.getenv("MYDATA_CLIENT_SECRET") or None
    MYDATA_REDIRECT_URI: str = os.getenv("MYDATA_REDIRECT_URI", "http://localhost:8000/callback")

    # 공공데이터 API (선택사항)
    PUBLIC_DATA_API_KEY: Optional[str] = os.getenv("PUBLIC_DATA_API_KEY") or None
    PUBLIC_DATA_API_URL: str = os.getenv("PUBLIC_DATA_API_URL", "https://api.odcloud.kr")

    # MCP 서버
    MCP_SERVER_HOST: str = os.getenv("MCP_SERVER_HOST", "localhost")
    MCP_SERVER_PORT: int = int(os.getenv("MCP_SERVER_PORT", "8000"))

    # 로깅
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "./logs/credit_pt.log")

    # 개발 모드
    DEV_MODE: bool = os.getenv("DEV_MODE", "false").lower() == "true"

    # Docker 컨테이너 모드 (자동 감지)
    CONTAINER_MODE: bool = os.getenv("CONTAINER_MODE", "false").lower() == "true"

    @classmethod
    def validate(cls) -> dict:
        """
        환경 변수 검증 및 상태 반환

        Returns:
            dict: 검증 결과 및 경고 메시지
        """
        warnings = []
        status = {
            "database": "configured",
            "apis": {},
            "warnings": warnings
        }

        # Database 검증
        if cls.USE_POSTGRES:
            if not cls.POSTGRES_PASSWORD:
                warnings.append("PostgreSQL 사용 중이지만 POSTGRES_PASSWORD가 설정되지 않았습니다.")
            status["database"] = f"PostgreSQL ({cls.POSTGRES_HOST}:{cls.POSTGRES_PORT})"
        else:
            # SQLite 디렉토리 확인
            db_dir = Path(cls.DB_PATH).parent
            if not db_dir.exists():
                db_dir.mkdir(parents=True, exist_ok=True)
                logger.info(f"SQLite 디렉토리 생성: {db_dir}")
            status["database"] = f"SQLite ({cls.DB_PATH})"

        # API 키 검증 (선택사항이므로 warning만)
        if not cls.NICE_API_KEY and not cls.KCB_API_KEY:
            warnings.append("신용평가 API 키가 설정되지 않았습니다. 사용자 입력 모드로 작동합니다.")
            status["apis"]["credit_score"] = "user_input_fallback"
        else:
            available_apis = []
            if cls.NICE_API_KEY:
                available_apis.append("NICE")
            if cls.KCB_API_KEY:
                available_apis.append("KCB")
            status["apis"]["credit_score"] = f"API ({', '.join(available_apis)})"

        if not cls.MYDATA_CLIENT_ID or not cls.MYDATA_CLIENT_SECRET:
            warnings.append("마이데이터 API 자격증명이 설정되지 않았습니다. 사용자 입력 모드로 작동합니다.")
            status["apis"]["mydata"] = "user_input_fallback"
        else:
            status["apis"]["mydata"] = "API (MyData)"

        if not cls.PUBLIC_DATA_API_KEY:
            warnings.append("공공데이터 API 키가 설정되지 않았습니다. 로컬 DB로 작동합니다.")
            status["apis"]["public_data"] = "local_db"
        else:
            status["apis"]["public_data"] = "API (공공데이터포털)"

        # 로그 디렉토리 확인
        log_dir = Path(cls.LOG_FILE).parent
        if not log_dir.exists():
            log_dir.mkdir(parents=True, exist_ok=True)
            logger.info(f"로그 디렉토리 생성: {log_dir}")

        return status

    @classmethod
    def print_status(cls):
        """환경 설정 상태 출력"""
        status = cls.validate()

        print("\n" + "=" * 60)
        print("Credit.PT MCP v0.5.0 환경 설정 상태")
        print("=" * 60)
        print(f"\n[DB] 데이터베이스: {status['database']}")
        print(f"[API] 신용평가 API: {status['apis'].get('credit_score', 'N/A')}")
        print(f"[API] 마이데이터 API: {status['apis'].get('mydata', 'N/A')}")
        print(f"[API] 공공데이터 API: {status['apis'].get('public_data', 'N/A')}")

        if status['warnings']:
            print(f"\n[WARNING] 경고 ({len(status['warnings'])}개):")
            for i, warning in enumerate(status['warnings'], 1):
                print(f"   {i}. {warning}")
        else:
            print("\n[OK] 모든 환경 변수가 정상적으로 설정되었습니다.")

        print("\n" + "=" * 60 + "\n")


# 싱글톤 인스턴스
config = Config()


if __name__ == "__main__":
    # 환경 설정 테스트
    Config.print_status()
