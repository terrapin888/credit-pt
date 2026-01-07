"""공공데이터 SQLite DB 연동 서비스"""
import sqlite3
from pathlib import Path
from typing import List, Optional, Dict
from ..models.financial_product import (
    FinancialProduct,
    ProductType,
    ProductCategory,
    ProductMatch,
    ProductMatchRequest,
    ProductMatchResult,
)


class PublicDataDBService:
    """공공데이터 SQLite DB 조회 서비스"""

    def __init__(self, db_path: Optional[Path] = None):
        if db_path is None:
            # 기본 DB 경로
            self.db_path = Path(__file__).parent.parent.parent / "data" / "public_financial_products.db"
        else:
            self.db_path = db_path

    def _get_connection(self) -> sqlite3.Connection:
        """DB 연결 가져오기"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # 딕셔너리 형태로 결과 반환
        return conn

    def search_products(
        self,
        credit_score: Optional[int] = None,
        target: Optional[str] = None,
        usage: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict]:
        """상품 검색"""
        conn = self._get_connection()
        cursor = conn.cursor()

        query = "SELECT * FROM financial_products WHERE 1=1"
        params = []

        # 대상자 필터
        if target:
            query += " AND target LIKE ?"
            params.append(f"%{target}%")

        # 용도 필터
        if usage:
            query += " AND usage LIKE ?"
            params.append(f"%{usage}%")

        # 신용점수 필터 (credit_score 텍스트 검색)
        if credit_score:
            # 예: "신용점수 600점 이상" 같은 조건 검색
            query += " AND (credit_score LIKE ? OR credit_score = '없음' OR credit_score = '')"
            params.append(f"%{credit_score}%")

        query += f" LIMIT ?"
        params.append(limit)

        cursor.execute(query, params)
        results = cursor.fetchall()
        conn.close()

        return [dict(row) for row in results]

    def get_products_by_target(self, target: str, limit: int = 50) -> List[Dict]:
        """대상자별 상품 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM financial_products
            WHERE target LIKE ? OR target_filter LIKE ?
            LIMIT ?
        """, (f"%{target}%", f"%{target}%", limit))

        results = cursor.fetchall()
        conn.close()

        return [dict(row) for row in results]

    def get_products_by_usage(self, usage: str, limit: int = 50) -> List[Dict]:
        """용도별 상품 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM financial_products
            WHERE usage LIKE ?
            LIMIT ?
        """, (f"%{usage}%", limit))

        results = cursor.fetchall()
        conn.close()

        return [dict(row) for row in results]

    def get_all_products(self, limit: int = 1000) -> List[Dict]:
        """전체 상품 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT * FROM financial_products
            ORDER BY created_at DESC
            LIMIT ?
        """, (limit,))

        results = cursor.fetchall()
        conn.close()

        return [dict(row) for row in results]

    def convert_to_financial_product(self, db_record: Dict) -> FinancialProduct:
        """DB 레코드를 FinancialProduct 모델로 변환"""
        # 상품 타입 매핑
        product_type = ProductType.LOAN  # 기본값

        product_name_lower = db_record.get("product_name", "").lower()
        if "대환" in product_name_lower:
            product_type = ProductType.REFINANCING
        elif "정부" in product_name_lower or "지원" in product_name_lower or "햇살" in product_name_lower:
            product_type = ProductType.GOVERNMENT_SUPPORT

        # 금리 파싱 (예: "6.5~9.5%" -> min=6.5, max=9.5)
        interest_rate = db_record.get("interest_rate", "")
        interest_rate_min = None
        interest_rate_max = None

        if interest_rate and "~" in interest_rate:
            try:
                parts = interest_rate.replace("%", "").split("~")
                interest_rate_min = float(parts[0].strip())
                interest_rate_max = float(parts[1].strip())
            except (ValueError, IndexError):
                pass

        # 대출한도 파싱 (예: "3500만원" -> 35000000)
        loan_limit = db_record.get("loan_limit", "")
        max_amount = None
        if "만원" in loan_limit:
            try:
                amount_str = loan_limit.replace("만원", "").replace(",", "").strip()
                max_amount = int(float(amount_str) * 10000)
            except (ValueError, TypeError):
                pass

        # 신용점수 범위 파싱
        credit_score_text = db_record.get("credit_score", "")
        min_credit_score = None
        max_credit_score = None

        if "점" in credit_score_text:
            # 예: "600점 이상" -> min=600
            # 예: "600~700점" -> min=600, max=700
            import re
            scores = re.findall(r'\d+', credit_score_text)
            if scores:
                if len(scores) >= 1:
                    min_credit_score = int(scores[0])
                if len(scores) >= 2:
                    max_credit_score = int(scores[1])
                elif "이상" in credit_score_text:
                    max_credit_score = 850
                elif "이하" in credit_score_text:
                    max_credit_score = min_credit_score
                    min_credit_score = 300

        return FinancialProduct(
            product_id=str(db_record.get("id")),
            product_name=db_record.get("product_name", ""),
            product_type=product_type,
            institution=db_record.get("offering_institution", ""),
            min_credit_score=min_credit_score,
            max_credit_score=max_credit_score,
            interest_rate_min=interest_rate_min,
            interest_rate_max=interest_rate_max,
            max_amount=max_amount,
            eligibility=[
                db_record.get("target_detail_condition", ""),
                f"연령: {db_record.get('age', '')}",
                f"소득: {db_record.get('income', '')}",
            ],
            required_documents=[],  # DB에 없는 정보
            benefits=[db_record.get("preferential_rate_condition", "")] if db_record.get("preferential_rate_condition") else [],
            features=[db_record.get("usage", "")],
            application_url=db_record.get("website", ""),
            contact=db_record.get("contact", ""),
            description=db_record.get("etc_reference", "")
        )

    def get_total_count(self) -> int:
        """전체 상품 수 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute("SELECT COUNT(*) FROM financial_products")
        count = cursor.fetchone()[0]
        conn.close()

        return count

    def get_statistics(self) -> Dict:
        """통계 정보 조회"""
        conn = self._get_connection()
        cursor = conn.cursor()

        stats = {}

        # 전체 상품 수
        cursor.execute("SELECT COUNT(*) FROM financial_products")
        stats["total_products"] = cursor.fetchone()[0]

        # 대상자별 분류
        cursor.execute("""
            SELECT target, COUNT(*) as count
            FROM financial_products
            GROUP BY target
            ORDER BY count DESC
            LIMIT 10
        """)
        stats["by_target"] = [{"target": row[0], "count": row[1]} for row in cursor.fetchall()]

        # 용도별 분류
        cursor.execute("""
            SELECT usage, COUNT(*) as count
            FROM financial_products
            GROUP BY usage
            ORDER BY count DESC
            LIMIT 10
        """)
        stats["by_usage"] = [{"usage": row[0], "count": row[1]} for row in cursor.fetchall()]

        # 기관별 분류
        cursor.execute("""
            SELECT institution_category, COUNT(*) as count
            FROM financial_products
            GROUP BY institution_category
            ORDER BY count DESC
        """)
        stats["by_institution"] = [{"institution": row[0], "count": row[1]} for row in cursor.fetchall()]

        conn.close()

        return stats
