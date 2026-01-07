"""마이데이터 테스트베드 API 클라이언트"""
import os
import httpx
from typing import Optional, Dict, List
from datetime import datetime
from .mydata_oauth_client import MyDataOAuthClient


class MyDataAPIClient:
    """마이데이터 테스트베드 정보제공 API 클라이언트"""

    def __init__(self, oauth_client: Optional[MyDataOAuthClient] = None):
        self.base_url = os.getenv("MYDATA_API_URL", "https://developers.mydatakorea.org")
        self.oauth_client = oauth_client or MyDataOAuthClient()

    async def _make_request(
        self,
        method: str,
        endpoint: str,
        org_code: str,
        headers: Optional[Dict] = None,
        params: Optional[Dict] = None,
        json_data: Optional[Dict] = None
    ) -> Dict:
        """
        API 요청 실행 (마이데이터 표준 API 규격)

        Args:
            method: HTTP 메서드
            endpoint: API 엔드포인트
            org_code: 정보제공자 기관코드
            headers: 추가 헤더
            params: 쿼리 파라미터
            json_data: 요청 바디 (JSON)

        Returns:
            응답 데이터
        """
        # 접근토큰 가져오기
        access_token = await self.oauth_client.get_valid_access_token()

        # 거래 고유 ID 생성
        import uuid
        tran_id = str(uuid.uuid4())

        # 헤더 구성 (마이데이터 표준)
        request_headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "x-api-tran-id": tran_id,
            "x-api-type": "user-search"
        }
        if headers:
            request_headers.update(headers)

        # org_code를 파라미터에 추가
        if params is None:
            params = {}
        params["org_code"] = org_code

        url = f"{self.base_url}{endpoint}"

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.request(
                method=method,
                url=url,
                headers=request_headers,
                params=params,
                json=json_data
            )
            response.raise_for_status()
            return response.json()

    # ========== 신용점수 조회 ==========

    async def get_credit_score(self, user_id: str, org_code: str = "0000") -> Dict:
        """
        신용점수 조회

        Args:
            user_id: 사용자 ID
            org_code: 신용평가기관 코드 (0000: NICE, 0001: KCB)

        Returns:
            신용점수 정보
        """

        endpoint = "/v1/credit/score"
        params = {
            "user_id": user_id,
            "org_code": org_code
        }

        try:
            return await self._make_request("GET", endpoint, params=params)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise ValueError(f"사용자 {user_id}의 신용점수를 찾을 수 없습니다")
            raise

    # ========== 대출 정보 조회 ==========

    async def get_loan_list(self, user_id: str, org_code: Optional[str] = None) -> List[Dict]:
        """
        대출 목록 조회

        Args:
            user_id: 사용자 ID
            org_code: 금융기관 코드 (선택)

        Returns:
            대출 목록
        """

        endpoint = "/v1/loan/list"
        params = {"user_id": user_id}
        if org_code:
            params["org_code"] = org_code

        return await self._make_request("GET", endpoint, params=params)

    async def get_loan_detail(self, user_id: str, loan_id: str) -> Dict:
        """
        대출 상세 정보 조회

        Args:
            user_id: 사용자 ID
            loan_id: 대출 ID

        Returns:
            대출 상세 정보
        """

        endpoint = f"/v1/loan/detail/{loan_id}"
        params = {"user_id": user_id}

        return await self._make_request("GET", endpoint, params=params)

    # ========== 카드 정보 조회 (카드 업권) ==========

    async def get_card_list(
        self,
        org_code: str,
        search_timestamp: Optional[int] = None,
        next_page: Optional[str] = None,
        limit: int = 500
    ) -> Dict:
        """
        카드 목록 조회 (마이데이터 표준 API 규격)

        Args:
            org_code: 기관코드
            search_timestamp: 조회 타임스탬프 (YYYYMMDDHHMISS)
            next_page: 다음 페이지 기준개체
            limit: 최대조회갯수 (최대 500)

        Returns:
            카드 목록 응답
        """

        endpoint = "/v2/card/cards"
        params = {
            "limit": min(limit, 500)
        }
        if search_timestamp:
            params["search_timestamp"] = search_timestamp
        if next_page:
            params["next_page"] = next_page

        return await self._make_request("GET", endpoint, org_code, params=params)

    async def get_card_approvals_domestic(
        self,
        org_code: str,
        card_id: str,
        from_date: str,
        to_date: str,
        next_page: Optional[str] = None,
        limit: int = 500
    ) -> Dict:
        """
        카드 국내 승인내역 조회 (마이데이터 표준 API 규격)

        Args:
            org_code: 기관코드
            card_id: 카드 식별자
            from_date: 조회시작일자 (YYYYMMDD)
            to_date: 조회종료일자 (YYYYMMDD)
            next_page: 다음 페이지 기준개체
            limit: 최대조회갯수 (최대 500)

        Returns:
            승인내역 목록 응답
        """

        endpoint = f"/v2/card/cards/{card_id}/approval-domestic"
        params = {
            "from_date": from_date,
            "to_date": to_date,
            "limit": min(limit, 500)
        }
        if next_page:
            params["next_page"] = next_page

        return await self._make_request("GET", endpoint, org_code, params=params)

    async def get_card_approvals_overseas(
        self,
        org_code: str,
        card_id: str,
        from_date: str,
        to_date: str,
        next_page: Optional[str] = None,
        limit: int = 500
    ) -> Dict:
        """
        카드 해외 승인내역 조회 (마이데이터 표준 API 규격)

        Args:
            org_code: 기관코드
            card_id: 카드 식별자
            from_date: 조회시작일자 (YYYYMMDD)
            to_date: 조회종료일자 (YYYYMMDD)
            next_page: 다음 페이지 기준개체
            limit: 최대조회갯수 (최대 500)

        Returns:
            승인내역 목록 응답
        """

        endpoint = f"/v2/card/cards/{card_id}/approval-overseas"
        params = {
            "from_date": from_date,
            "to_date": to_date,
            "limit": min(limit, 500)
        }
        if next_page:
            params["next_page"] = next_page

        return await self._make_request("GET", endpoint, org_code, params=params)

    # ========== 계좌 정보 조회 (은행 업권) ==========

    async def get_account_list(
        self,
        org_code: str,
        search_timestamp: Optional[int] = None,
        next_page: Optional[str] = None,
        limit: int = 500
    ) -> Dict:
        """
        계좌 목록 조회 (마이데이터 표준 API 규격)

        Args:
            org_code: 기관코드
            search_timestamp: 조회 타임스탬프 (YYYYMMDDHHMISS)
            next_page: 다음 페이지 기준개체
            limit: 최대조회갯수 (최대 500)

        Returns:
            계좌 목록 응답
        """

        endpoint = "/v2/bank/accounts"
        params = {
            "limit": min(limit, 500)
        }
        if search_timestamp:
            params["search_timestamp"] = search_timestamp
        if next_page:
            params["next_page"] = next_page

        return await self._make_request("GET", endpoint, org_code, params=params)

    async def get_account_transactions(
        self,
        user_id: str,
        account_id: str,
        org_code: str,
        start_date: str,
        end_date: str
    ) -> List[Dict]:
        """
        계좌 거래내역 조회

        Args:
            user_id: 사용자 ID
            account_id: 계좌 ID
            org_code: 기관 코드
            start_date: 시작일 (YYYYMMDD)
            end_date: 종료일 (YYYYMMDD)

        Returns:
            거래내역 목록
        """

        endpoint = f"/v1/account/transactions/{account_id}"
        params = {
            "start_date": start_date,
            "end_date": end_date
        }

        return await self._make_request("GET", endpoint, org_code, params=params)

    # ========== Mock 데이터 메서드 (개발/테스트용) ==========

