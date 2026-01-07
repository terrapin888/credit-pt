"""데이터베이스 백엔드 추상화 레이어"""
from abc import ABC, abstractmethod
from typing import Optional, List, Dict
from datetime import datetime
from ..models.credit_score import CreditScore
from ..models.user_data import LoanInfo, CardInfo, AccountInfo, SpendingPattern
from ..models.credit_analysis import CreditAnalysisWithScenarios


class DatabaseBackend(ABC):
    """데이터베이스 백엔드 인터페이스"""

    @abstractmethod
    def initialize(self) -> None:
        """데이터베이스 초기화 (스키마 생성)"""
        pass

    # ========== 신용점수 관련 ==========

    @abstractmethod
    def save_credit_score(self, user_id: str, credit_score: CreditScore) -> None:
        """신용점수 저장"""
        pass

    @abstractmethod
    def get_credit_score(self, user_id: str) -> Optional[CreditScore]:
        """신용점수 조회"""
        pass

    @abstractmethod
    def get_credit_score_history(self, user_id: str) -> List[Dict]:
        """신용점수 이력 조회 (Phase 3: P2.2)

        Returns:
            List[Dict]: [{'score': int, 'date': datetime}, ...]
                        시간 순으로 정렬됨 (오래된 것부터)
        """
        pass

    # ========== 대출 정보 관련 ==========

    @abstractmethod
    def save_loans(self, user_id: str, loans: List[LoanInfo]) -> None:
        """대출 정보 저장"""
        pass

    @abstractmethod
    def get_loans(self, user_id: str) -> Optional[List[LoanInfo]]:
        """대출 정보 조회"""
        pass

    # ========== 카드 정보 관련 ==========

    @abstractmethod
    def save_cards(self, user_id: str, cards: List[CardInfo]) -> None:
        """카드 정보 저장"""
        pass

    @abstractmethod
    def get_cards(self, user_id: str) -> Optional[List[CardInfo]]:
        """카드 정보 조회"""
        pass

    # ========== 계좌 정보 관련 ==========

    @abstractmethod
    def save_accounts(self, user_id: str, accounts: List[AccountInfo]) -> None:
        """계좌 정보 저장"""
        pass

    @abstractmethod
    def get_accounts(self, user_id: str) -> Optional[List[AccountInfo]]:
        """계좌 정보 조회"""
        pass

    # ========== 지출 패턴 관련 ==========

    @abstractmethod
    def save_spending_pattern(self, user_id: str, pattern: SpendingPattern) -> None:
        """지출 패턴 저장"""
        pass

    @abstractmethod
    def get_spending_pattern(self, user_id: str) -> Optional[SpendingPattern]:
        """지출 패턴 조회"""
        pass

    # ========== 신용 분석 결과 관련 ==========

    @abstractmethod
    def save_credit_analysis(self, user_id: str, analysis: CreditAnalysisWithScenarios) -> None:
        """신용 분석 결과 저장"""
        pass

    @abstractmethod
    def get_credit_analysis(self, user_id: str) -> Optional[CreditAnalysisWithScenarios]:
        """신용 분석 결과 조회"""
        pass

    # ========== 액션 플랜 진행 관리 ==========

    @abstractmethod
    def save_action_plan(self, user_id: str, plan_data: Dict) -> None:
        """액션 플랜 저장"""
        pass

    @abstractmethod
    def get_action_plan(self, user_id: str) -> Optional[Dict]:
        """액션 플랜 조회"""
        pass

    @abstractmethod
    def save_action_completion(self, user_id: str, completion_data: Dict) -> None:
        """액션 완료 이력 저장"""
        pass

    @abstractmethod
    def get_action_completions(self, user_id: str) -> List[Dict]:
        """액션 완료 이력 조회"""
        pass

    @abstractmethod
    def save_activity_pattern(self, user_id: str, pattern_data: Dict) -> None:
        """활동 패턴 저장"""
        pass

    @abstractmethod
    def get_activity_pattern(self, user_id: str) -> Optional[Dict]:
        """활동 패턴 조회"""
        pass

    # ========== 통계 및 관리 ==========

    @abstractmethod
    def delete_user_data(self, user_id: str) -> None:
        """사용자 데이터 전체 삭제"""
        pass

    @abstractmethod
    def get_all_user_ids(self) -> List[str]:
        """모든 사용자 ID 조회"""
        pass

    @abstractmethod
    def get_statistics(self) -> Dict:
        """DB 통계 정보"""
        pass

    # ========== 사용자 인증 관련 (P1.1) ==========

    @abstractmethod
    async def create_user(self, user_id: str, username: str, password_hash: str, email: Optional[str] = None) -> bool:
        """사용자 생성"""
        pass

    @abstractmethod
    async def get_user_by_username(self, username: str) -> Optional[Dict]:
        """username으로 사용자 조회"""
        pass

    @abstractmethod
    async def get_user_by_id(self, user_id: str) -> Optional[Dict]:
        """user_id로 사용자 조회"""
        pass

    @abstractmethod
    async def update_last_login(self, user_id: str) -> None:
        """마지막 로그인 시간 업데이트"""
        pass
