import sys
"""신용점수 관리 서비스"""
import os
from datetime import datetime
from typing import Optional
from ..models.credit_score import (
    CreditScore,
    CreditScoreInfo,
    CreditScoreInput,
    CreditScoreRequest,
    CreditScoreUpdateRequest,
    DataSource,
)
from .user_data_db_service import UserDataDBService


class CreditScoreService:
    """신용점수 조회 및 관리 서비스 (API → DB → 사용자 입력)"""

    def __init__(self):
        self.nice_api_key = os.getenv("NICE_API_KEY")
        # DB 서비스 초기화
        self.db_service = UserDataDBService()

    async def get_credit_score(
        self, request: CreditScoreRequest
    ) -> CreditScoreInfo | CreditScoreUpdateRequest:
        """
        신용점수 조회 (Simplified Fallback: API → 저장값 → 입력요청)

        Fallback 체인:
        1. NICE API 조회 시도 (API 키가 있을 때만)
        2. 저장된 사용자 입력 확인
        3. 사용자 입력 요청

        Args:
            request: 신용점수 조회 요청

        Returns:
            CreditScoreInfo 또는 사용자 입력 요청
        """
        # 사용자 입력 강제 사용
        if request.force_user_input:
            return self._request_user_input()

        # 1단계: NICE API 시도 (API 키가 있을 때만)
        if self.nice_api_key:
            try:
                score = await self._fetch_from_nice_api(request.user_id)
                if score:
                    return CreditScoreInfo.create(score)
            except Exception:
                pass

        # 2단계: 기존 사용자 입력값 조회
        user_input_score = self._get_user_input_score(request.user_id)
        if user_input_score:
            return CreditScoreInfo.create(user_input_score)

        # 3단계: 사용자에게 입력 요청
        return self._request_user_input()

    async def save_user_input(
        self, user_input: CreditScoreInput
    ) -> CreditScoreInfo:
        """
        사용자 입력 신용점수 저장 (DB)

        Args:
            user_input: 사용자 입력 신용점수

        Returns:
            CreditScoreInfo
        """
        credit_score = user_input.to_credit_score()

        # DB에 저장
        self.db_service.save_credit_score(user_input.user_id, credit_score)

        return CreditScoreInfo.create(credit_score)

    async def _fetch_from_nice_api(self, user_id: str) -> Optional[CreditScore]:
        """NICE API로 신용점수 조회 (마이데이터 테스트베드 연동)"""
        try:
            from ..clients.mydata_api_client import MyDataAPIClient
            from ..clients.mydata_oauth_client import MyDataOAuthClient

            # OAuth 클라이언트 및 API 클라이언트 초기화
            oauth_client = MyDataOAuthClient()
            api_client = MyDataAPIClient(oauth_client)

            # 신용점수 조회 (NICE: org_code = "0000")
            response = await api_client.get_credit_score(user_id, org_code="0000")

            # CreditScore 객체로 변환
            return CreditScore(
                score=response["credit_score"],
                grade=response["credit_grade"],
                source=DataSource.NICE_API,
                check_date=datetime.strptime(response["score_date"], "%Y%m%d")
            )
        except ValueError:
            # 사용자를 찾을 수 없는 경우
            return None
        except Exception:
            return None

    def _get_user_input_score(self, user_id: str) -> Optional[CreditScore]:
        """저장된 사용자 입력 신용점수 조회 (DB)"""
        return self.db_service.get_credit_score(user_id)

    def _request_user_input(self) -> CreditScoreUpdateRequest:
        """사용자에게 신용점수 입력 요청 (개선된 가이드)"""
        return CreditScoreUpdateRequest(
            action="request_user_input",
            message=(
                "신용점수 API가 현재 이용불가합니다. 본인의 신용점수를 입력해주세요.\n\n"
                "💳 **신용점수 무료 조회 방법**\n"
                "- NICE 신용평가: https://www.credit.co.kr (앱: NICE지키미)\n"
                "- KCB 신용평가: https://www.koreacb.com (앱: 올크레딧)\n\n"
                "📱 앱 설치 → 본인인증 → 신용점수 조회 (무료)"
            ),
            input_fields={
                "credit_score": "신용점수 (300-850) 예: 650",
                "credit_grade": "신용등급 (1-10등급) 예: 6등급",
                "source": "조회처 (NICE 또는 KCB) 예: NICE",
                "check_date": "확인일자 (YYYY-MM-DD) 예: 2025-11-01"
            },
            validation_note=(
                "💡 **입력 팁**\n"
                "- 최근 3개월 이내 조회한 점수가 가장 정확한 분석을 제공합니다\n"
                "- NICE와 KCB의 점수는 약간 다를 수 있으며, 둘 중 하나만 입력하면 됩니다\n"
                "- 입력한 정보는 로컬 DB에 안전하게 저장되며, 외부로 전송되지 않습니다\n\n"
                "❌ **입력 오류 시 확인사항**\n"
                "- 신용점수는 300~850 범위의 숫자만 입력\n"
                "- 등급은 '6등급' 형식으로 입력 (숫자+등급)\n"
                "- 날짜는 YYYY-MM-DD 형식 (예: 2025-11-01)\n"
                "- 조회처는 NICE 또는 KCB만 입력 가능"
            )
        )

    def assess_data_reliability(self, credit_score: CreditScore) -> dict:
        """데이터 신뢰도 평가"""
        reliability_info = {
            DataSource.NICE_API: {
                "level": "매우높음",
                "score": 95,
                "icon": "🟢",
                "description": "NICE 실시간 연동 데이터"
            },
            DataSource.USER_INPUT_RECENT: {
                "level": "높음",
                "score": 80,
                "icon": "🟡",
                "description": "사용자 입력 (최근 3개월 이내)"
            },
            DataSource.USER_INPUT_OLD: {
                "level": "보통",
                "score": 60,
                "icon": "🟠",
                "description": "사용자 입력 (3개월 이상 경과)"
            },
            DataSource.ESTIMATED: {
                "level": "낮음",
                "score": 40,
                "icon": "🔴",
                "description": "추정 데이터"
            }
        }

        return reliability_info.get(
            credit_score.source,
            reliability_info[DataSource.ESTIMATED]
        )

    def generate_reliability_note(self, credit_score_info: CreditScoreInfo) -> str:
        """데이터 신뢰도 안내 메시지 생성"""
        reliability = credit_score_info.reliability

        if credit_score_info.credit_score.source == DataSource.NICE_API:
            return (
                f"{reliability.description}\n"
                "실시간 API 연동으로 가장 정확한 분석 결과를 제공합니다."
            )

        elif credit_score_info.credit_score.source == DataSource.USER_INPUT_RECENT:
            return (
                f"{reliability.description}\n"
                "사용자 입력 기반으로 높은 정확도의 분석을 제공합니다. "
                "API 연동시 더욱 정확한 분석이 가능합니다."
            )

        elif credit_score_info.credit_score.source == DataSource.USER_INPUT_OLD:
            return (
                f"{reliability.description}\n"
                "⚠️ 입력하신 신용점수가 {credit_score_info.days_since_check}일 경과했습니다. "
                "최신 신용점수를 입력하시면 더 정확한 분석이 가능합니다."
            )

        else:
            return (
                f"{reliability.description}\n"
                "⚠️ 추정 데이터 기반으로 정확도가 낮을 수 있습니다. "
                "정확한 분석을 위해 신용점수를 입력해주세요."
            )
