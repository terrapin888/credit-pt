"""PostgreSQL 백엔드 구현 (asyncpg 기반)"""
import asyncpg
import json
import os
from datetime import datetime
from typing import Optional, Dict, List
from .database_backend import DatabaseBackend
from ..models.credit_score import CreditScore, DataSource
from ..models.user_data import LoanInfo, CardInfo, AccountInfo, SpendingPattern


class PostgreSQLBackend(DatabaseBackend):
    """PostgreSQL 데이터베이스 백엔드 (동기 래퍼)"""

    def __init__(self):
        # 환경 변수에서 PostgreSQL 연결 정보 읽기
        self.host = os.getenv("POSTGRES_HOST", "localhost")
        self.port = int(os.getenv("POSTGRES_PORT", "5432"))
        self.user = os.getenv("POSTGRES_USER", "credit_pt")
        self.password = os.getenv("POSTGRES_PASSWORD", "credit_pt_password")
        self.database = os.getenv("POSTGRES_DB", "credit_pt_db")

        # DB 초기화 (동기적으로 실행)
        self.initialize()

    def _get_dsn(self) -> str:
        """PostgreSQL DSN 생성"""
        return f"postgresql://{self.user}:{self.password}@{self.host}:{self.port}/{self.database}"

    async def _get_connection(self) -> asyncpg.Connection:
        """비동기 DB 연결 가져오기"""
        return await asyncpg.connect(
            host=self.host,
            port=self.port,
            user=self.user,
            password=self.password,
            database=self.database
        )

    def _run_async(self, coro):
        """비동기 코루틴을 동기적으로 실행"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

        return loop.run_until_complete(coro)

    async def _initialize_async(self) -> None:
        """비동기 DB 스키마 초기화"""
        conn = await self._get_connection()

        try:
            # 신용점수 테이블
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS credit_scores (
                    user_id TEXT PRIMARY KEY,
                    score INTEGER NOT NULL,
                    grade TEXT,
                    source TEXT NOT NULL,
                    check_date TIMESTAMP NOT NULL,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)

            # 대출 정보 테이블
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS user_loans (
                    id SERIAL PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    loan_id TEXT NOT NULL,
                    institution TEXT NOT NULL,
                    loan_type TEXT NOT NULL,
                    principal BIGINT NOT NULL,
                    balance BIGINT NOT NULL,
                    interest_rate REAL NOT NULL,
                    monthly_payment BIGINT NOT NULL,
                    start_date TIMESTAMP NOT NULL,
                    end_date TIMESTAMP NOT NULL,
                    overdue_count INTEGER DEFAULT 0,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)

            # 카드 정보 테이블
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS user_cards (
                    id SERIAL PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    card_id TEXT NOT NULL,
                    card_name TEXT NOT NULL,
                    institution TEXT NOT NULL,
                    card_type TEXT NOT NULL,
                    credit_limit BIGINT NOT NULL,
                    current_usage BIGINT NOT NULL,
                    usage_rate REAL NOT NULL,
                    overdue_count INTEGER DEFAULT 0,
                    last_payment_date TIMESTAMP,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)

            # 계좌 정보 테이블
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS user_accounts (
                    id SERIAL PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    account_id TEXT NOT NULL,
                    institution TEXT NOT NULL,
                    org_code TEXT NOT NULL,
                    account_type TEXT NOT NULL,
                    balance BIGINT NOT NULL,
                    account_number TEXT NOT NULL,
                    opened_date TIMESTAMP NOT NULL,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)

            # 지출 패턴 테이블 (JSONB 저장)
            await conn.execute("""
                CREATE TABLE IF NOT EXISTS user_spending_patterns (
                    user_id TEXT PRIMARY KEY,
                    analysis_period TEXT NOT NULL,
                    total_spending BIGINT NOT NULL,
                    average_monthly_spending BIGINT NOT NULL,
                    spending_by_category JSONB NOT NULL,
                    risky_spendings JSONB,
                    saving_opportunities JSONB,
                    created_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)

            # 인덱스 생성
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_user_loans_user_id ON user_loans(user_id)")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_user_cards_user_id ON user_cards(user_id)")
            await conn.execute("CREATE INDEX IF NOT EXISTS idx_user_accounts_user_id ON user_accounts(user_id)")

        finally:
            await conn.close()

    def initialize(self) -> None:
        """DB 스키마 초기화 (동기 래퍼)"""
        self._run_async(self._initialize_async())

    # ========== 신용점수 관련 ==========

    async def _save_credit_score_async(self, user_id: str, credit_score: CreditScore) -> None:
        """비동기 신용점수 저장"""
        conn = await self._get_connection()

        try:
            now = datetime.now()

            await conn.execute("""
                INSERT INTO credit_scores
                (user_id, score, grade, source, check_date, created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                ON CONFLICT (user_id) DO UPDATE SET
                    score = EXCLUDED.score,
                    grade = EXCLUDED.grade,
                    source = EXCLUDED.source,
                    check_date = EXCLUDED.check_date,
                    updated_at = EXCLUDED.updated_at
            """, user_id, credit_score.score, credit_score.grade,
                 credit_score.source.value, credit_score.check_date, now, now)

        finally:
            await conn.close()

    def save_credit_score(self, user_id: str, credit_score: CreditScore) -> None:
        """신용점수 저장"""
        self._run_async(self._save_credit_score_async(user_id, credit_score))

    async def _get_credit_score_async(self, user_id: str) -> Optional[CreditScore]:
        """비동기 신용점수 조회"""
        conn = await self._get_connection()

        try:
            row = await conn.fetchrow("""
                SELECT score, grade, source, check_date
                FROM credit_scores
                WHERE user_id = $1
            """, user_id)

            if not row:
                return None

            return CreditScore(
                score=row["score"],
                grade=row["grade"],
                source=DataSource(row["source"]),
                check_date=row["check_date"]
            )

        finally:
            await conn.close()

    def get_credit_score(self, user_id: str) -> Optional[CreditScore]:
        """신용점수 조회"""
        return self._run_async(self._get_credit_score_async(user_id))

    # ========== 대출 정보 관련 ==========

    async def _save_loans_async(self, user_id: str, loans: List[LoanInfo]) -> None:
        """비동기 대출 정보 저장"""
        conn = await self._get_connection()

        try:
            # 트랜잭션 시작
            async with conn.transaction():
                # 기존 데이터 삭제
                await conn.execute("DELETE FROM user_loans WHERE user_id = $1", user_id)

                # 새 데이터 저장
                now = datetime.now()
                for loan in loans:
                    await conn.execute("""
                        INSERT INTO user_loans
                        (user_id, loan_id, institution, loan_type, principal, balance,
                         interest_rate, monthly_payment, start_date, end_date, overdue_count,
                         created_at, updated_at)
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
                    """, user_id, loan.loan_id, loan.institution, loan.loan_type,
                         loan.principal, loan.balance, loan.interest_rate,
                         loan.monthly_payment, loan.start_date, loan.end_date,
                         loan.overdue_count, now, now)

        finally:
            await conn.close()

    def save_loans(self, user_id: str, loans: List[LoanInfo]) -> None:
        """대출 정보 저장"""
        self._run_async(self._save_loans_async(user_id, loans))

    async def _get_loans_async(self, user_id: str) -> Optional[List[LoanInfo]]:
        """비동기 대출 정보 조회"""
        conn = await self._get_connection()

        try:
            rows = await conn.fetch("""
                SELECT loan_id, institution, loan_type, principal, balance,
                       interest_rate, monthly_payment, start_date, end_date, overdue_count
                FROM user_loans
                WHERE user_id = $1
            """, user_id)

            if not rows:
                return None

            return [
                LoanInfo(
                    loan_id=row["loan_id"],
                    institution=row["institution"],
                    loan_type=row["loan_type"],
                    principal=row["principal"],
                    balance=row["balance"],
                    interest_rate=row["interest_rate"],
                    monthly_payment=row["monthly_payment"],
                    start_date=row["start_date"],
                    end_date=row["end_date"],
                    overdue_count=row["overdue_count"]
                )
                for row in rows
            ]

        finally:
            await conn.close()

    def get_loans(self, user_id: str) -> Optional[List[LoanInfo]]:
        """대출 정보 조회"""
        return self._run_async(self._get_loans_async(user_id))

    # ========== 카드 정보 관련 ==========

    async def _save_cards_async(self, user_id: str, cards: List[CardInfo]) -> None:
        """비동기 카드 정보 저장"""
        conn = await self._get_connection()

        try:
            async with conn.transaction():
                # 기존 데이터 삭제
                await conn.execute("DELETE FROM user_cards WHERE user_id = $1", user_id)

                # 새 데이터 저장
                now = datetime.now()
                for card in cards:
                    await conn.execute("""
                        INSERT INTO user_cards
                        (user_id, card_id, card_name, institution, card_type,
                         credit_limit, current_usage, usage_rate, overdue_count,
                         last_payment_date, created_at, updated_at)
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                    """, user_id, card.card_id, card.card_name, card.institution,
                         card.card_type, card.credit_limit, card.current_usage,
                         card.usage_rate, card.overdue_count, card.last_payment_date,
                         now, now)

        finally:
            await conn.close()

    def save_cards(self, user_id: str, cards: List[CardInfo]) -> None:
        """카드 정보 저장"""
        self._run_async(self._save_cards_async(user_id, cards))

    async def _get_cards_async(self, user_id: str) -> Optional[List[CardInfo]]:
        """비동기 카드 정보 조회"""
        conn = await self._get_connection()

        try:
            rows = await conn.fetch("""
                SELECT card_id, card_name, institution, card_type, credit_limit,
                       current_usage, usage_rate, overdue_count, last_payment_date
                FROM user_cards
                WHERE user_id = $1
            """, user_id)

            if not rows:
                return None

            return [
                CardInfo(
                    card_id=row["card_id"],
                    card_name=row["card_name"],
                    institution=row["institution"],
                    card_type=row["card_type"],
                    credit_limit=row["credit_limit"],
                    current_usage=row["current_usage"],
                    usage_rate=row["usage_rate"],
                    overdue_count=row["overdue_count"],
                    last_payment_date=row["last_payment_date"]
                )
                for row in rows
            ]

        finally:
            await conn.close()

    def get_cards(self, user_id: str) -> Optional[List[CardInfo]]:
        """카드 정보 조회"""
        return self._run_async(self._get_cards_async(user_id))

    # ========== 계좌 정보 관련 ==========

    async def _save_accounts_async(self, user_id: str, accounts: List[AccountInfo]) -> None:
        """비동기 계좌 정보 저장"""
        conn = await self._get_connection()

        try:
            async with conn.transaction():
                # 기존 데이터 삭제
                await conn.execute("DELETE FROM user_accounts WHERE user_id = $1", user_id)

                # 새 데이터 저장
                now = datetime.now()
                for account in accounts:
                    await conn.execute("""
                        INSERT INTO user_accounts
                        (user_id, account_id, institution, org_code, account_type,
                         balance, account_number, opened_date, created_at, updated_at)
                        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
                    """, user_id, account.account_id, account.institution, account.org_code,
                         account.account_type, account.balance, account.account_number,
                         account.opened_date, now, now)

        finally:
            await conn.close()

    def save_accounts(self, user_id: str, accounts: List[AccountInfo]) -> None:
        """계좌 정보 저장"""
        self._run_async(self._save_accounts_async(user_id, accounts))

    async def _get_accounts_async(self, user_id: str) -> Optional[List[AccountInfo]]:
        """비동기 계좌 정보 조회"""
        conn = await self._get_connection()

        try:
            rows = await conn.fetch("""
                SELECT account_id, institution, org_code, account_type,
                       balance, account_number, opened_date
                FROM user_accounts
                WHERE user_id = $1
            """, user_id)

            if not rows:
                return None

            return [
                AccountInfo(
                    account_id=row["account_id"],
                    institution=row["institution"],
                    org_code=row["org_code"],
                    account_type=row["account_type"],
                    balance=row["balance"],
                    account_number=row["account_number"],
                    opened_date=row["opened_date"]
                )
                for row in rows
            ]

        finally:
            await conn.close()

    def get_accounts(self, user_id: str) -> Optional[List[AccountInfo]]:
        """계좌 정보 조회"""
        return self._run_async(self._get_accounts_async(user_id))

    # ========== 지출 패턴 관련 ==========

    async def _save_spending_pattern_async(self, user_id: str, pattern: SpendingPattern) -> None:
        """비동기 지출 패턴 저장"""
        conn = await self._get_connection()

        try:
            now = datetime.now()

            await conn.execute("""
                INSERT INTO user_spending_patterns
                (user_id, analysis_period, total_spending, average_monthly_spending,
                 spending_by_category, risky_spendings, saving_opportunities,
                 created_at, updated_at)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                ON CONFLICT (user_id) DO UPDATE SET
                    analysis_period = EXCLUDED.analysis_period,
                    total_spending = EXCLUDED.total_spending,
                    average_monthly_spending = EXCLUDED.average_monthly_spending,
                    spending_by_category = EXCLUDED.spending_by_category,
                    risky_spendings = EXCLUDED.risky_spendings,
                    saving_opportunities = EXCLUDED.saving_opportunities,
                    updated_at = EXCLUDED.updated_at
            """, user_id, pattern.analysis_period, pattern.total_spending,
                 pattern.average_monthly_spending,
                 json.dumps(pattern.spending_by_category, ensure_ascii=False),
                 json.dumps(pattern.risky_spendings, ensure_ascii=False),
                 json.dumps(pattern.saving_opportunities, ensure_ascii=False),
                 now, now)

        finally:
            await conn.close()

    def save_spending_pattern(self, user_id: str, pattern: SpendingPattern) -> None:
        """지출 패턴 저장"""
        self._run_async(self._save_spending_pattern_async(user_id, pattern))

    async def _get_spending_pattern_async(self, user_id: str) -> Optional[SpendingPattern]:
        """비동기 지출 패턴 조회"""
        conn = await self._get_connection()

        try:
            row = await conn.fetchrow("""
                SELECT analysis_period, total_spending, average_monthly_spending,
                       spending_by_category, risky_spendings, saving_opportunities
                FROM user_spending_patterns
                WHERE user_id = $1
            """, user_id)

            if not row:
                return None

            return SpendingPattern(
                user_id=user_id,
                analysis_period=row["analysis_period"],
                total_spending=row["total_spending"],
                average_monthly_spending=row["average_monthly_spending"],
                spending_by_category=json.loads(row["spending_by_category"]),
                risky_spendings=json.loads(row["risky_spendings"]) if row["risky_spendings"] else [],
                saving_opportunities=json.loads(row["saving_opportunities"]) if row["saving_opportunities"] else []
            )

        finally:
            await conn.close()

    def get_spending_pattern(self, user_id: str) -> Optional[SpendingPattern]:
        """지출 패턴 조회"""
        return self._run_async(self._get_spending_pattern_async(user_id))

    # ========== 통계 및 관리 ==========

    async def _delete_user_data_async(self, user_id: str) -> None:
        """비동기 사용자 데이터 전체 삭제"""
        conn = await self._get_connection()

        try:
            async with conn.transaction():
                await conn.execute("DELETE FROM credit_scores WHERE user_id = $1", user_id)
                await conn.execute("DELETE FROM user_loans WHERE user_id = $1", user_id)
                await conn.execute("DELETE FROM user_cards WHERE user_id = $1", user_id)
                await conn.execute("DELETE FROM user_accounts WHERE user_id = $1", user_id)
                await conn.execute("DELETE FROM user_spending_patterns WHERE user_id = $1", user_id)

        finally:
            await conn.close()

    def delete_user_data(self, user_id: str) -> None:
        """사용자 데이터 전체 삭제"""
        self._run_async(self._delete_user_data_async(user_id))

    async def _get_all_user_ids_async(self) -> List[str]:
        """비동기 모든 사용자 ID 조회"""
        conn = await self._get_connection()

        try:
            rows = await conn.fetch("""
                SELECT DISTINCT user_id FROM (
                    SELECT user_id FROM credit_scores
                    UNION
                    SELECT user_id FROM user_loans
                    UNION
                    SELECT user_id FROM user_cards
                    UNION
                    SELECT user_id FROM user_accounts
                    UNION
                    SELECT user_id FROM user_spending_patterns
                ) AS all_users
            """)

            return [row["user_id"] for row in rows]

        finally:
            await conn.close()

    def get_all_user_ids(self) -> List[str]:
        """모든 사용자 ID 조회"""
        return self._run_async(self._get_all_user_ids_async())

    async def _get_statistics_async(self) -> Dict:
        """비동기 DB 통계 정보"""
        conn = await self._get_connection()

        try:
            stats = {}

            row = await conn.fetchrow("SELECT COUNT(DISTINCT user_id) as cnt FROM credit_scores")
            stats["total_users_with_credit_score"] = row["cnt"]

            row = await conn.fetchrow("SELECT COUNT(DISTINCT user_id) as cnt FROM user_loans")
            stats["total_users_with_loans"] = row["cnt"]

            row = await conn.fetchrow("SELECT COUNT(*) as cnt FROM user_loans")
            stats["total_loans"] = row["cnt"]

            row = await conn.fetchrow("SELECT COUNT(*) as cnt FROM user_cards")
            stats["total_cards"] = row["cnt"]

            row = await conn.fetchrow("SELECT COUNT(*) as cnt FROM user_accounts")
            stats["total_accounts"] = row["cnt"]

            return stats

        finally:
            await conn.close()

    def get_statistics(self) -> Dict:
        """DB 통계 정보"""
        return self._run_async(self._get_statistics_async())
