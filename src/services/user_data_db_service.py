import sys
"""사용자 데이터 DB 서비스 (이중화 모드: SQLite + PostgreSQL)"""
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List
from .database_backend import DatabaseBackend
from .sqlite_backend import SQLiteBackend
from .postgres_backend import PostgreSQLBackend
from ..models.credit_score import CreditScore
from ..models.user_data import SavedUserData, LoanInfo, CardInfo, AccountInfo, SpendingPattern
from ..models.credit_analysis import CreditAnalysisWithScenarios


class UserDataDBService:
    """사용자 데이터 영속성 관리 서비스 (이중화 모드)

    환경 변수 USE_POSTGRES에 따라 SQLite 또는 PostgreSQL 사용
    - USE_POSTGRES=false (기본값): SQLite 사용
    - USE_POSTGRES=true: PostgreSQL 사용
    """

    def __init__(self, db_path: Optional[Path] = None):
        # 환경 변수에서 데이터베이스 모드 확인
        use_postgres = os.getenv("USE_POSTGRES", "false").lower() == "true"

        if use_postgres:
            # PostgreSQL 모드
            try:
                self.backend: DatabaseBackend = PostgreSQLBackend()
            except Exception:
                self.backend = SQLiteBackend(db_path)
        else:
            # SQLite 모드 (기본값)
            self.backend = SQLiteBackend(db_path)

    # ========== 신용점수 관련 ==========

    def save_credit_score(self, user_id: str, credit_score: CreditScore) -> None:
        """신용점수 저장 (백엔드에 위임)"""
        return self.backend.save_credit_score(user_id, credit_score)

    def get_credit_score(self, user_id: str) -> Optional[CreditScore]:
        """신용점수 조회 (백엔드에 위임)"""
        return self.backend.get_credit_score(user_id)

    # ========== 대출 정보 관련 ==========

    def save_loans(self, user_id: str, loans: List[LoanInfo]) -> None:
        """대출 정보 저장 (백엔드에 위임)"""
        return self.backend.save_loans(user_id, loans)

    def get_loans(self, user_id: str) -> Optional[List[LoanInfo]]:
        """대출 정보 조회 (백엔드에 위임)"""
        return self.backend.get_loans(user_id)

    # ========== 카드 정보 관련 ==========

    def save_cards(self, user_id: str, cards: List[CardInfo]) -> None:
        """카드 정보 저장 (백엔드에 위임)"""
        return self.backend.save_cards(user_id, cards)

    def get_cards(self, user_id: str) -> Optional[List[CardInfo]]:
        """카드 정보 조회 (백엔드에 위임)"""
        return self.backend.get_cards(user_id)

    # ========== 계좌 정보 관련 ==========

    def save_accounts(self, user_id: str, accounts: List[AccountInfo]) -> None:
        """계좌 정보 저장 (백엔드에 위임)"""
        return self.backend.save_accounts(user_id, accounts)

    def get_accounts(self, user_id: str) -> Optional[List[AccountInfo]]:
        """계좌 정보 조회 (백엔드에 위임)"""
        return self.backend.get_accounts(user_id)

    # ========== 지출 패턴 관련 ==========

    def save_spending_pattern(self, user_id: str, pattern: SpendingPattern) -> None:
        """지출 패턴 저장 (백엔드에 위임)"""
        return self.backend.save_spending_pattern(user_id, pattern)

    def get_spending_pattern(self, user_id: str) -> Optional[SpendingPattern]:
        """지출 패턴 조회 (백엔드에 위임)"""
        return self.backend.get_spending_pattern(user_id)

    # ========== 신용 분석 결과 관련 ==========

    def save_credit_analysis(self, user_id: str, analysis: CreditAnalysisWithScenarios) -> None:
        """신용 분석 결과 저장 (백엔드에 위임)"""
        return self.backend.save_credit_analysis(user_id, analysis)

    def get_credit_analysis(self, user_id: str) -> Optional[CreditAnalysisWithScenarios]:
        """신용 분석 결과 조회 (백엔드에 위임)"""
        return self.backend.get_credit_analysis(user_id)

    # ========== 액션 플랜 진행 관리 ==========

    def save_action_plan(self, user_id: str, plan_data: Dict) -> None:
        """액션 플랜 저장 (백엔드에 위임)"""
        return self.backend.save_action_plan(user_id, plan_data)

    def get_action_plan(self, user_id: str) -> Optional[Dict]:
        """액션 플랜 조회 (백엔드에 위임)"""
        return self.backend.get_action_plan(user_id)

    def save_action_completion(self, user_id: str, completion_data: Dict) -> None:
        """액션 완료 이력 저장 (백엔드에 위임)"""
        return self.backend.save_action_completion(user_id, completion_data)

    def get_action_completions(self, user_id: str) -> List[Dict]:
        """액션 완료 이력 조회 (백엔드에 위임)"""
        return self.backend.get_action_completions(user_id)

    def save_activity_pattern(self, user_id: str, pattern_data: Dict) -> None:
        """활동 패턴 저장 (백엔드에 위임)"""
        return self.backend.save_activity_pattern(user_id, pattern_data)

    def get_activity_pattern(self, user_id: str) -> Optional[Dict]:
        """활동 패턴 조회 (백엔드에 위임)"""
        return self.backend.get_activity_pattern(user_id)

    # ========== 전체 사용자 데이터 조회 ==========

    def get_saved_user_data(self, user_id: str) -> Optional[SavedUserData]:
        """저장된 사용자 데이터 전체 조회"""
        loans = self.get_loans(user_id)
        cards = self.get_cards(user_id)
        accounts = self.get_accounts(user_id)
        spending_pattern = self.get_spending_pattern(user_id)

        # 하나라도 데이터가 있으면 반환
        if not any([loans, cards, accounts, spending_pattern]):
            return None

        return SavedUserData(
            user_id=user_id,
            saved_at=datetime.now(),
            loans=loans,
            cards=cards,
            accounts=accounts,
            spending_pattern=spending_pattern
        )

    # ========== 통계 및 관리 ==========

    def delete_user_data(self, user_id: str) -> None:
        """사용자 데이터 전체 삭제 (백엔드에 위임)"""
        return self.backend.delete_user_data(user_id)

    def get_all_user_ids(self) -> List[str]:
        """모든 사용자 ID 조회 (백엔드에 위임)"""
        return self.backend.get_all_user_ids()

    def get_statistics(self) -> Dict:
        """DB 통계 정보 (백엔드에 위임)"""
        return self.backend.get_statistics()
