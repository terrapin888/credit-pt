"""마이데이터 OAuth 2.0 인증 클라이언트"""
import os
import httpx
from typing import Optional, Dict
from datetime import datetime, timedelta


class MyDataOAuthClient:
    """마이데이터 테스트베드 OAuth 2.0 인증 클라이언트"""

    def __init__(self):
        self.base_url = os.getenv("MYDATA_API_URL", "https://developers.mydatakorea.org")
        self.client_id = os.getenv("MYDATA_CLIENT_ID")
        self.client_secret = os.getenv("MYDATA_CLIENT_SECRET")
        self.redirect_uri = os.getenv("MYDATA_REDIRECT_URI", "http://localhost:8000/callback")

        # 토큰 저장소 (실제로는 DB나 Redis 사용 권장)
        self._access_token: Optional[str] = None
        self._refresh_token: Optional[str] = None
        self._token_expires_at: Optional[datetime] = None

    async def get_authorization_url(
        self,
        org_code: str,
        scope: str = "inquiry.account inquiry.card inquiry.loan inquiry.credit_score",
        state: Optional[str] = None,
        app_scheme: str = "creditpt"
    ) -> str:
        """
        인가코드 발급 URL 생성 (마이데이터 표준 API 규격)

        Args:
            org_code: 정보제공자 기관코드
            scope: 요청할 권한 범위 (공백으로 구분)
            state: CSRF 방지용 랜덤 문자열
            app_scheme: 마이데이터 서비스 앱 URL 스킴

        Returns:
            인가 URL
        """
        if not self.client_id:
            raise ValueError("MYDATA_CLIENT_ID가 설정되지 않았습니다")

        if not state:
            import secrets
            state = secrets.token_urlsafe(16)

        params = {
            "org_code": org_code,
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": self.redirect_uri,
            "scope": scope,
            "state": state,
            "app_scheme": app_scheme
        }

        # URL 파라미터 생성
        query_string = "&".join([f"{k}={v}" for k, v in params.items()])
        return f"{self.base_url}/oauth/2.0/authorize?{query_string}"

    async def get_access_token(
        self,
        authorization_code: str,
        org_code: str,
        user_ci: Optional[str] = None
    ) -> Dict[str, any]:
        """
        인가코드로 접근토큰 발급 (마이데이터 표준 API 규격)

        Args:
            authorization_code: 인가코드
            org_code: 정보제공자 기관코드
            user_ci: 사용자 연계정보 (선택)

        Returns:
            토큰 정보 (access_token, refresh_token, expires_in)
        """
        if not self.client_id or not self.client_secret:
            raise ValueError("MYDATA_CLIENT_ID 또는 MYDATA_CLIENT_SECRET이 설정되지 않았습니다")

        url = f"{self.base_url}/oauth/2.0/token"

        # 거래 고유 ID 생성
        import uuid
        tran_id = str(uuid.uuid4())

        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "x-api-tran-id": tran_id
        }

        if user_ci:
            headers["x-user-ci"] = user_ci

        data = {
            "org_code": org_code,
            "grant_type": "authorization_code",
            "code": authorization_code,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "redirect_uri": self.redirect_uri
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(url, data=data, headers=headers)
            response.raise_for_status()

            token_data = response.json()

            # 토큰 저장
            self._access_token = token_data.get("access_token")
            self._refresh_token = token_data.get("refresh_token")

            # 만료 시간 계산 (기본 3600초)
            expires_in = token_data.get("expires_in", 3600)
            self._token_expires_at = datetime.now() + timedelta(seconds=expires_in)

            return token_data

    async def refresh_access_token(
        self,
        org_code: str,
        is_refresh_token_reissue: str = "Y"
    ) -> Dict[str, any]:
        """
        리프레시 토큰으로 접근토큰 갱신 (마이데이터 표준 API 규격)

        Args:
            org_code: 정보제공자 기관코드
            is_refresh_token_reissue: 리프레시 토큰 재발급 여부 (Y/N)

        Returns:
            새로운 토큰 정보
        """
        if not self._refresh_token:
            raise ValueError("리프레시 토큰이 없습니다. 먼저 인증을 진행해주세요.")

        url = f"{self.base_url}/oauth/2.0/token"

        # 거래 고유 ID 생성
        import uuid
        tran_id = str(uuid.uuid4())

        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "x-api-tran-id": tran_id
        }

        data = {
            "org_code": org_code,
            "grant_type": "refresh_token",
            "refresh_token": self._refresh_token,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "is_refresh_token_reissue": is_refresh_token_reissue
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(url, data=data, headers=headers)
            response.raise_for_status()

            token_data = response.json()

            # 토큰 업데이트
            self._access_token = token_data.get("access_token")
            if "refresh_token" in token_data:
                self._refresh_token = token_data["refresh_token"]

            expires_in = token_data.get("expires_in", 3600)
            self._token_expires_at = datetime.now() + timedelta(seconds=expires_in)

            return token_data

    async def get_valid_access_token(self) -> str:
        """
        유효한 접근토큰 반환 (필요시 자동 갱신)

        Returns:
            유효한 접근토큰
        """
        # 토큰이 없는 경우
        if not self._access_token:
            raise ValueError("접근토큰이 없습니다. 먼저 인증을 진행해주세요.")

        # 토큰 만료 확인 (만료 5분 전에 갱신)
        if self._token_expires_at and datetime.now() >= self._token_expires_at - timedelta(minutes=5):
            await self.refresh_access_token()

        return self._access_token

    def set_tokens(self, access_token: str, refresh_token: Optional[str] = None, expires_in: int = 3600):
        """
        외부에서 발급받은 토큰 설정 (테스트용)

        Args:
            access_token: 접근토큰
            refresh_token: 리프레시 토큰
            expires_in: 만료 시간(초)
        """
        self._access_token = access_token
        self._refresh_token = refresh_token
        self._token_expires_at = datetime.now() + timedelta(seconds=expires_in)

    async def revoke_token(
        self,
        org_code: str,
        revoke_type: str = "withdrawal"
    ):
        """
        토큰 폐기 (마이데이터 표준 API 규격)

        Args:
            org_code: 정보제공자 기관코드
            revoke_type: 폐기 사유 (withdrawal: 탈퇴, consent_revoke: 동의철회 등)
        """
        if not self._access_token:
            return

        url = f"{self.base_url}/oauth/2.0/revoke"

        # 거래 고유 ID 생성
        import uuid
        tran_id = str(uuid.uuid4())

        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "x-api-tran-id": tran_id
        }

        data = {
            "org_code": org_code,
            "token": self._access_token,
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "revoke_type": revoke_type
        }

        async with httpx.AsyncClient() as client:
            await client.post(url, data=data, headers=headers)

        # 토큰 초기화
        self._access_token = None
        self._refresh_token = None
        self._token_expires_at = None
