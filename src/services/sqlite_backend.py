"""SQLite 백엔드 구현"""
import sqlite3
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List
from .database_backend import DatabaseBackend
from ..models.credit_score import CreditScore, DataSource
from ..models.user_data import LoanInfo, CardInfo, AccountInfo, SpendingPattern
from ..models.credit_analysis import CreditAnalysisWithScenarios


class SQLiteBackend(DatabaseBackend):
    """SQLite 데이터베이스 백엔드"""

    def __init__(self, db_path: Optional[Path] = None):
        if db_path is None:
            # 기본 DB 경로 - /tmp 사용 (Docker 컨테이너 내부에서 쓰기 가능)
            import os
            if os.path.exists("/app/data") and os.access("/app/data", os.W_OK):
                # /app/data가 있고 쓰기 가능하면 사용 (볼륨 마운트된 경우)
                self.db_path = Path("/app/data/user_data.db")
            else:
                # 없으면 /tmp 사용 (컨테이너 내부 임시 저장)
                self.db_path = Path("/tmp/user_data.db")
        else:
            # db_path가 문자열로 전달될 수도 있으므로 Path 객체로 변환
            self.db_path = Path(db_path) if not isinstance(db_path, Path) else db_path

        # 데이터 디렉토리 생성 (존재하지 않으면)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # DB 초기화
        self.initialize()

    def _get_connection(self) -> sqlite3.Connection:
        """DB 연결 가져오기"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def initialize(self) -> None:
        """DB 스키마 초기화"""
        conn = self._get_connection()
        cursor = conn.cursor()

        # 신용점수 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS credit_scores (
                user_id TEXT PRIMARY KEY,
                score INTEGER NOT NULL,
                grade TEXT,
                source TEXT NOT NULL,
                check_date TEXT NOT NULL,
                credit_history_age INTEGER,
                monthly_income INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # 기존 테이블에 새 컬럼 추가 (마이그레이션)
        try:
            cursor.execute("ALTER TABLE credit_scores ADD COLUMN credit_history_age INTEGER")
        except sqlite3.OperationalError:
            pass  # 이미 존재하면 무시
        try:
            cursor.execute("ALTER TABLE credit_scores ADD COLUMN monthly_income INTEGER")
        except sqlite3.OperationalError:
            pass  # 이미 존재하면 무시

        # 신용점수 이력 테이블 (Phase 3: P2.2)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS credit_score_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                score INTEGER NOT NULL,
                grade TEXT,
                source TEXT NOT NULL,
                check_date TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)

        # 대출 정보 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_loans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                loan_id TEXT NOT NULL,
                institution TEXT NOT NULL,
                loan_type TEXT NOT NULL,
                principal INTEGER NOT NULL,
                balance INTEGER NOT NULL,
                interest_rate REAL NOT NULL,
                monthly_payment INTEGER NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                overdue_count INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # 카드 정보 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                card_id TEXT NOT NULL,
                card_name TEXT NOT NULL,
                institution TEXT NOT NULL,
                card_type TEXT NOT NULL,
                credit_limit INTEGER NOT NULL,
                current_usage INTEGER NOT NULL,
                usage_rate REAL NOT NULL,
                overdue_count INTEGER DEFAULT 0,
                last_payment_date TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # 계좌 정보 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                account_id TEXT NOT NULL,
                institution TEXT NOT NULL,
                org_code TEXT NOT NULL,
                account_type TEXT NOT NULL,
                balance INTEGER NOT NULL,
                account_number TEXT NOT NULL,
                opened_date TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # 지출 패턴 테이블 (JSON 저장)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_spending_patterns (
                user_id TEXT PRIMARY KEY,
                analysis_period TEXT NOT NULL,
                total_spending INTEGER NOT NULL,
                average_monthly_spending INTEGER NOT NULL,
                spending_by_category TEXT NOT NULL,
                risky_spendings TEXT,
                saving_opportunities TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # 사용자 인증 테이블 (P1.1 + P1.2 암호화)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                email_encrypted TEXT,
                encryption_key_version INTEGER DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_login_at TEXT
            )
        """)

        # 신용 분석 결과 테이블 (JSON 저장)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS credit_analysis_results (
                user_id TEXT PRIMARY KEY,
                analysis_data TEXT NOT NULL,
                analysis_date TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # 액션 플랜 테이블 (JSON 저장)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS action_plans (
                user_id TEXT PRIMARY KEY,
                plan_data TEXT NOT NULL,
                total_actions INTEGER NOT NULL,
                completed_count INTEGER DEFAULT 0,
                current_milestone INTEGER DEFAULT 0,
                started_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # 액션 완료 이력 테이블
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS action_completions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                action_id TEXT NOT NULL,
                action_type TEXT NOT NULL,
                action_title TEXT NOT NULL,
                expected_days INTEGER,
                actual_days INTEGER,
                started_at TEXT NOT NULL,
                completed_at TEXT NOT NULL,
                difficulty_feedback TEXT
            )
        """)

        # 활동 패턴 테이블 (JSON 저장)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS activity_patterns (
                user_id TEXT PRIMARY KEY,
                pattern_data TEXT NOT NULL,
                last_analyzed TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        # 인덱스 생성
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_loans_user_id ON user_loans(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_cards_user_id ON user_cards(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_accounts_user_id ON user_accounts(user_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_action_completions_user_id ON action_completions(user_id)")

        conn.commit()
        conn.close()

    # ========== 신용점수 관련 ==========

    def save_credit_score(self, user_id: str, credit_score: CreditScore) -> None:
        """신용점수 저장 (Phase 3: 이력도 함께 저장)"""
        conn = self._get_connection()
        cursor = conn.cursor()

        now = datetime.now().isoformat()

        # 최신 점수 저장
        cursor.execute("""
            INSERT OR REPLACE INTO credit_scores
            (user_id, score, grade, source, check_date, credit_history_age, monthly_income, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            credit_score.score,
            credit_score.grade,
            credit_score.source.value,
            credit_score.check_date.isoformat(),
            credit_score.credit_history_age,
            credit_score.monthly_income,
            now,
            now
        ))

        # Phase 3: 이력에도 저장 (P2.2 - 신용점수 예측용)
        cursor.execute("""
            INSERT INTO credit_score_history
            (user_id, score, grade, source, check_date, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            credit_score.score,
            credit_score.grade,
            credit_score.source.value,
            credit_score.check_date.isoformat(),
            now
        ))

        conn.commit()
        conn.close()

    def get_credit_score(self, user_id: str) -> Optional[CreditScore]:
        """신용점수 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT score, grade, source, check_date, credit_history_age, monthly_income
            FROM credit_scores
            WHERE user_id = ?
        """, (user_id,))

        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        return CreditScore(
            score=row["score"],
            grade=row["grade"],
            source=DataSource(row["source"]),
            check_date=datetime.fromisoformat(row["check_date"]),
            credit_history_age=row["credit_history_age"],
            monthly_income=row["monthly_income"]
        )

    def get_credit_score_history(self, user_id: str) -> List[Dict]:
        """신용점수 이력 조회 (Phase 3: P2.2)

        Returns:
            List[Dict]: [{'score': int, 'date': datetime}, ...]
                        시간 순으로 정렬됨 (오래된 것부터)
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT score, check_date
            FROM credit_score_history
            WHERE user_id = ?
            ORDER BY check_date ASC
        """, (user_id,))

        rows = cursor.fetchall()
        conn.close()

        return [
            {
                'score': row['score'],
                'date': datetime.fromisoformat(row['check_date'])
            }
            for row in rows
        ]

    # ========== 대출 정보 관련 ==========

    def save_loans(self, user_id: str, loans: List[LoanInfo]) -> None:
        """대출 정보 저장 (기존 데이터 삭제 후 재저장)"""
        conn = self._get_connection()
        cursor = conn.cursor()

        # 기존 데이터 삭제
        cursor.execute("DELETE FROM user_loans WHERE user_id = ?", (user_id,))

        # 새 데이터 저장
        now = datetime.now().isoformat()
        for loan in loans:
            cursor.execute("""
                INSERT INTO user_loans
                (user_id, loan_id, institution, loan_type, principal, balance,
                 interest_rate, monthly_payment, start_date, end_date, overdue_count,
                 created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                user_id,
                loan.loan_id,
                loan.institution,
                loan.loan_type,
                loan.principal,
                loan.balance,
                loan.interest_rate,
                loan.monthly_payment,
                loan.start_date.isoformat(),
                loan.end_date.isoformat(),
                loan.overdue_count,
                now,
                now
            ))

        conn.commit()
        conn.close()

    def get_loans(self, user_id: str) -> Optional[List[LoanInfo]]:
        """대출 정보 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT loan_id, institution, loan_type, principal, balance,
                   interest_rate, monthly_payment, start_date, end_date, overdue_count
            FROM user_loans
            WHERE user_id = ?
        """, (user_id,))

        rows = cursor.fetchall()
        conn.close()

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
                start_date=datetime.fromisoformat(row["start_date"]),
                end_date=datetime.fromisoformat(row["end_date"]),
                overdue_count=row["overdue_count"]
            )
            for row in rows
        ]

    # ========== 카드 정보 관련 ==========

    def save_cards(self, user_id: str, cards: List[CardInfo]) -> None:
        """카드 정보 저장"""
        conn = self._get_connection()
        cursor = conn.cursor()

        # 기존 데이터 삭제
        cursor.execute("DELETE FROM user_cards WHERE user_id = ?", (user_id,))

        # 새 데이터 저장
        now = datetime.now().isoformat()
        for card in cards:
            cursor.execute("""
                INSERT INTO user_cards
                (user_id, card_id, card_name, institution, card_type,
                 credit_limit, current_usage, usage_rate, overdue_count,
                 last_payment_date, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                user_id,
                card.card_id,
                card.card_name,
                card.institution,
                card.card_type,
                card.credit_limit,
                card.current_usage,
                card.usage_rate,
                card.overdue_count,
                card.last_payment_date.isoformat() if card.last_payment_date else None,
                now,
                now
            ))

        conn.commit()
        conn.close()

    def get_cards(self, user_id: str) -> Optional[List[CardInfo]]:
        """카드 정보 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT card_id, card_name, institution, card_type, credit_limit,
                   current_usage, usage_rate, overdue_count, last_payment_date
            FROM user_cards
            WHERE user_id = ?
        """, (user_id,))

        rows = cursor.fetchall()
        conn.close()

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
                last_payment_date=datetime.fromisoformat(row["last_payment_date"]) if row["last_payment_date"] else None
            )
            for row in rows
        ]

    # ========== 계좌 정보 관련 ==========

    def save_accounts(self, user_id: str, accounts: List[AccountInfo]) -> None:
        """계좌 정보 저장"""
        conn = self._get_connection()
        cursor = conn.cursor()

        # 기존 데이터 삭제
        cursor.execute("DELETE FROM user_accounts WHERE user_id = ?", (user_id,))

        # 새 데이터 저장
        now = datetime.now().isoformat()
        for account in accounts:
            cursor.execute("""
                INSERT INTO user_accounts
                (user_id, account_id, institution, org_code, account_type,
                 balance, account_number, opened_date, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                user_id,
                account.account_id,
                account.institution,
                account.org_code,
                account.account_type,
                account.balance,
                account.account_number,
                account.opened_date.isoformat(),
                now,
                now
            ))

        conn.commit()
        conn.close()

    def get_accounts(self, user_id: str) -> Optional[List[AccountInfo]]:
        """계좌 정보 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT account_id, institution, org_code, account_type,
                   balance, account_number, opened_date
            FROM user_accounts
            WHERE user_id = ?
        """, (user_id,))

        rows = cursor.fetchall()
        conn.close()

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
                opened_date=datetime.fromisoformat(row["opened_date"])
            )
            for row in rows
        ]

    # ========== 지출 패턴 관련 ==========

    def save_spending_pattern(self, user_id: str, pattern: SpendingPattern) -> None:
        """지출 패턴 저장"""
        conn = self._get_connection()
        cursor = conn.cursor()

        now = datetime.now().isoformat()

        cursor.execute("""
            INSERT OR REPLACE INTO user_spending_patterns
            (user_id, analysis_period, total_spending, average_monthly_spending,
             spending_by_category, risky_spendings, saving_opportunities,
             created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            pattern.analysis_period,
            pattern.total_spending,
            pattern.average_monthly_spending,
            json.dumps(pattern.spending_by_category, ensure_ascii=False),
            json.dumps(pattern.risky_spendings, ensure_ascii=False),
            json.dumps(pattern.saving_opportunities, ensure_ascii=False),
            now,
            now
        ))

        conn.commit()
        conn.close()

    def get_spending_pattern(self, user_id: str) -> Optional[SpendingPattern]:
        """지출 패턴 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT analysis_period, total_spending, average_monthly_spending,
                   spending_by_category, risky_spendings, saving_opportunities
            FROM user_spending_patterns
            WHERE user_id = ?
        """, (user_id,))

        row = cursor.fetchone()
        conn.close()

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

    # ========== 신용 분석 결과 관련 ==========

    def save_credit_analysis(self, user_id: str, analysis: CreditAnalysisWithScenarios) -> None:
        """신용 분석 결과 저장 (JSON 직렬화)"""
        conn = self._get_connection()
        cursor = conn.cursor()

        now = datetime.now().isoformat()

        # Pydantic 모델을 JSON으로 직렬화
        analysis_json = analysis.model_dump_json()

        cursor.execute("""
            INSERT OR REPLACE INTO credit_analysis_results
            (user_id, analysis_data, analysis_date, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            user_id,
            analysis_json,
            analysis.analysis_date.isoformat(),
            now,
            now
        ))

        conn.commit()
        conn.close()

    def get_credit_analysis(self, user_id: str) -> Optional[CreditAnalysisWithScenarios]:
        """신용 분석 결과 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT analysis_data
            FROM credit_analysis_results
            WHERE user_id = ?
        """, (user_id,))

        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        # JSON에서 Pydantic 모델로 역직렬화
        return CreditAnalysisWithScenarios.model_validate_json(row["analysis_data"])

    # ========== 액션 플랜 진행 관리 ==========

    def save_action_plan(self, user_id: str, plan_data: Dict) -> None:
        """액션 플랜 저장"""
        conn = self._get_connection()
        cursor = conn.cursor()

        now = datetime.now().isoformat()

        cursor.execute("""
            INSERT OR REPLACE INTO action_plans
            (user_id, plan_data, total_actions, completed_count, current_milestone, started_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            json.dumps(plan_data, ensure_ascii=False),
            plan_data.get("total_actions", 0),
            plan_data.get("completed_count", 0),
            plan_data.get("current_milestone", 0),
            plan_data.get("started_at", now),
            now
        ))

        conn.commit()
        conn.close()

    def get_action_plan(self, user_id: str) -> Optional[Dict]:
        """액션 플랜 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT plan_data, total_actions, completed_count, current_milestone, started_at, updated_at
            FROM action_plans
            WHERE user_id = ?
        """, (user_id,))

        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        plan_data = json.loads(row["plan_data"])
        plan_data["total_actions"] = row["total_actions"]
        plan_data["completed_count"] = row["completed_count"]
        plan_data["current_milestone"] = row["current_milestone"]
        plan_data["started_at"] = row["started_at"]
        plan_data["updated_at"] = row["updated_at"]

        return plan_data

    def save_action_completion(self, user_id: str, completion_data: Dict) -> None:
        """액션 완료 이력 저장"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO action_completions
            (user_id, action_id, action_type, action_title, expected_days, actual_days,
             started_at, completed_at, difficulty_feedback)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id,
            completion_data["action_id"],
            completion_data.get("action_type", ""),
            completion_data.get("action_title", ""),
            completion_data.get("expected_days"),
            completion_data.get("actual_days"),
            completion_data["started_at"],
            completion_data["completed_at"],
            completion_data.get("difficulty_feedback")
        ))

        conn.commit()
        conn.close()

    def get_action_completions(self, user_id: str) -> List[Dict]:
        """액션 완료 이력 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT action_id, action_type, action_title, expected_days, actual_days,
                   started_at, completed_at, difficulty_feedback
            FROM action_completions
            WHERE user_id = ?
            ORDER BY completed_at DESC
        """, (user_id,))

        rows = cursor.fetchall()
        conn.close()

        return [
            {
                "action_id": row["action_id"],
                "action_type": row["action_type"],
                "action_title": row["action_title"],
                "expected_days": row["expected_days"],
                "actual_days": row["actual_days"],
                "started_at": row["started_at"],
                "completed_at": row["completed_at"],
                "difficulty_feedback": row["difficulty_feedback"]
            }
            for row in rows
        ]

    def save_activity_pattern(self, user_id: str, pattern_data: Dict) -> None:
        """활동 패턴 저장"""
        conn = self._get_connection()
        cursor = conn.cursor()

        now = datetime.now().isoformat()

        cursor.execute("""
            INSERT OR REPLACE INTO activity_patterns
            (user_id, pattern_data, last_analyzed, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
        """, (
            user_id,
            json.dumps(pattern_data, ensure_ascii=False),
            now,
            now,
            now
        ))

        conn.commit()
        conn.close()

    def get_activity_pattern(self, user_id: str) -> Optional[Dict]:
        """활동 패턴 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT pattern_data, last_analyzed
            FROM activity_patterns
            WHERE user_id = ?
        """, (user_id,))

        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        pattern_data = json.loads(row["pattern_data"])
        pattern_data["last_analyzed"] = row["last_analyzed"]

        return pattern_data

    # ========== 통계 및 관리 ==========

    def delete_user_data(self, user_id: str) -> None:
        """사용자 데이터 전체 삭제"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("DELETE FROM credit_scores WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM user_loans WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM user_cards WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM user_accounts WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM user_spending_patterns WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM credit_analysis_results WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM action_plans WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM action_completions WHERE user_id = ?", (user_id,))
        cursor.execute("DELETE FROM activity_patterns WHERE user_id = ?", (user_id,))

        conn.commit()
        conn.close()

    def get_all_user_ids(self) -> List[str]:
        """모든 사용자 ID 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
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
            )
        """)

        rows = cursor.fetchall()
        conn.close()

        return [row["user_id"] for row in rows]

    def get_statistics(self) -> Dict:
        """DB 통계 정보"""
        conn = self._get_connection()
        cursor = conn.cursor()

        stats = {}

        cursor.execute("SELECT COUNT(DISTINCT user_id) FROM credit_scores")
        stats["total_users_with_credit_score"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(DISTINCT user_id) FROM user_loans")
        stats["total_users_with_loans"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM user_loans")
        stats["total_loans"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM user_cards")
        stats["total_cards"] = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM user_accounts")
        stats["total_accounts"] = cursor.fetchone()[0]

        conn.close()

        return stats

    # ========== 사용자 인증 관련 (P1.1) ==========

    async def create_user(self, user_id: str, username: str, password_hash: str, email: Optional[str] = None) -> bool:
        """사용자 생성 (이메일 암호화 포함 - P1.2)

        Args:
            user_id: 사용자 ID (UUID 등)
            username: 사용자명 (로그인용)
            password_hash: bcrypt 해시된 비밀번호
            email: 이메일 (선택, 암호화됨)

        Returns:
            bool: 생성 성공 여부
        """
        try:
            # 이메일 암호화 (P1.2)
            email_encrypted = None
            key_version = 1

            if email:
                from ..utils.encryption import encrypt_field
                email_encrypted, key_version = encrypt_field(email)

            conn = self._get_connection()
            cursor = conn.cursor()

            now = datetime.now().isoformat()

            cursor.execute("""
                INSERT INTO users
                (user_id, username, password_hash, email_encrypted, encryption_key_version, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (user_id, username, password_hash, email_encrypted, key_version, now, now))

            conn.commit()
            conn.close()
            return True

        except sqlite3.IntegrityError:
            # 중복된 username
            return False

    async def get_user_by_username(self, username: str) -> Optional[Dict]:
        """username으로 사용자 조회 (이메일 복호화 포함 - P1.2)

        Args:
            username: 사용자명

        Returns:
            Optional[Dict]: 사용자 정보 (없으면 None, 이메일은 복호화됨)
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT user_id, username, password_hash, email_encrypted, encryption_key_version, created_at, last_login_at
            FROM users
            WHERE username = ?
        """, (username,))

        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        # 이메일 복호화 (P1.2)
        email = None
        if row["email_encrypted"]:
            from ..utils.encryption import decrypt_field
            email = decrypt_field(row["email_encrypted"], row["encryption_key_version"])

        return {
            "user_id": row["user_id"],
            "username": row["username"],
            "password_hash": row["password_hash"],
            "email": email,
            "created_at": row["created_at"],
            "last_login_at": row["last_login_at"]
        }

    async def get_user_by_id(self, user_id: str) -> Optional[Dict]:
        """user_id로 사용자 조회 (이메일 복호화 포함 - P1.2)

        Args:
            user_id: 사용자 ID

        Returns:
            Optional[Dict]: 사용자 정보 (없으면 None, 이메일은 복호화됨)
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT user_id, username, password_hash, email_encrypted, encryption_key_version, created_at, last_login_at
            FROM users
            WHERE user_id = ?
        """, (user_id,))

        row = cursor.fetchone()
        conn.close()

        if not row:
            return None

        # 이메일 복호화 (P1.2)
        email = None
        if row["email_encrypted"]:
            from ..utils.encryption import decrypt_field
            email = decrypt_field(row["email_encrypted"], row["encryption_key_version"])

        return {
            "user_id": row["user_id"],
            "username": row["username"],
            "password_hash": row["password_hash"],
            "email": email,
            "created_at": row["created_at"],
            "last_login_at": row["last_login_at"]
        }

    async def update_last_login(self, user_id: str) -> None:
        """마지막 로그인 시간 업데이트

        Args:
            user_id: 사용자 ID
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        now = datetime.now().isoformat()

        cursor.execute("""
            UPDATE users
            SET last_login_at = ?, updated_at = ?
            WHERE user_id = ?
        """, (now, now, user_id))

        conn.commit()
        conn.close()
