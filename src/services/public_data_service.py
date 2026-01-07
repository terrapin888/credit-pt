import sys
"""공공데이터포털 API 연동 서비스 (SQLite DB 기반)"""
import os
from pathlib import Path
from typing import List, Optional
from ..models.financial_product import (
    FinancialProduct,
    ProductType,
    ProductCategory,
    ProductMatch,
    ProductMatchRequest,
    ProductMatchResult,
)
from .public_data_db_service import PublicDataDBService


class PublicDataService:
    """공공데이터포털 금융상품 정보 조회 서비스 (SQLite DB 기반)"""

    def __init__(self):
        self.api_key = os.getenv("PUBLIC_DATA_API_KEY")
        self.api_url = os.getenv("PUBLIC_DATA_API_URL", "https://api.odcloud.kr")
        self.use_mock_data = False  # Mock 데이터 사용 안 함 (v0.5.0)

        # SQLite DB 서비스 초기화
        self.db_service = PublicDataDBService()

        # DB 파일이 있는지 확인
        self.use_db = self.db_service.db_path.exists()

    async def get_all_products(self) -> List[FinancialProduct]:
        """전체 금융상품 조회"""
        # 우선순위: DB > Mock
        if self.use_db and not self.use_mock_data:
            return await self._get_products_from_db()
        elif self.use_mock_data:
            return self._get_mock_products()
        else:
            # DB도 없고 Mock도 아니면 빈 리스트
            return []

    async def _get_products_from_db(self, limit: int = 100) -> List[FinancialProduct]:
        """DB에서 상품 조회"""
        try:
            db_records = self.db_service.get_all_products(limit=limit)
            products = [
                self.db_service.convert_to_financial_product(record)
                for record in db_records
            ]
            return products
        except Exception:
            return self._get_mock_products()

    async def match_products(self, request: ProductMatchRequest) -> ProductMatchResult:
        """사용자 조건에 맞는 금융상품 매칭"""
        all_products = await self.get_all_products()

        immediate_options = []
        after_improvement = []
        long_term_goals = []

        for product in all_products:
            match = self._evaluate_product_match(product, request)
            if match:
                if match.category == ProductCategory.IMMEDIATE:
                    immediate_options.append(match)
                elif match.category == ProductCategory.AFTER_IMPROVEMENT:
                    after_improvement.append(match)
                else:
                    long_term_goals.append(match)

        # 매칭 점수 기준으로 정렬
        immediate_options.sort(key=lambda x: x.match_score, reverse=True)
        after_improvement.sort(key=lambda x: x.match_score, reverse=True)
        long_term_goals.sort(key=lambda x: x.match_score, reverse=True)

        # 전략 및 추천사항 생성
        strategy = self._generate_application_strategy(
            immediate_options,
            after_improvement,
            request
        )

        data_benefit = self._generate_data_improvement_benefit(request.data_source)

        warnings = self._generate_warnings(request)
        recommendations = self._generate_recommendations(immediate_options, request)

        return ProductMatchResult(
            user_id=request.user_id,
            total_matches=len(immediate_options) + len(after_improvement) + len(long_term_goals),
            immediate_options=immediate_options[:5],  # 상위 5개만
            after_improvement=after_improvement[:5],
            long_term_goals=long_term_goals[:3],
            application_strategy=strategy,
            data_improvement_benefit=data_benefit,
            warnings=warnings,
            recommendations=recommendations
        )

    def _evaluate_product_match(
        self,
        product: FinancialProduct,
        request: ProductMatchRequest
    ) -> Optional[ProductMatch]:
        """상품 매칭 평가"""
        # 신용점수 범위 체크
        if product.min_credit_score and request.current_credit_score < product.min_credit_score:
            # 개선 후 가능한 상품
            score_gap = product.min_credit_score - request.current_credit_score
            if score_gap <= 100:  # 100점 이내 차이
                return self._create_after_improvement_match(product, request, score_gap)
            else:
                return self._create_long_term_match(product, request, score_gap)

        if product.max_credit_score and request.current_credit_score > product.max_credit_score:
            return None  # 신용점수가 너무 높음

        # 즉시 신청 가능한 상품
        return self._create_immediate_match(product, request)

    def _create_immediate_match(
        self,
        product: FinancialProduct,
        request: ProductMatchRequest
    ) -> ProductMatch:
        """즉시 신청 가능한 상품 매칭"""
        # 승인 확률 계산 (데이터 출처에 따라 조정)
        base_probability = 90
        if request.data_source in ["user_input_old", "estimated"]:
            base_probability = 75  # 데이터 신뢰도 낮으면 확률 하향

        # 부채비율 고려
        if request.debt_ratio > 50:
            base_probability -= 15

        match_score = self._calculate_match_score(product, request)

        # 예상 혜택 계산
        expected_benefit = self._calculate_expected_benefit(product, request)
        monthly_saving = self._calculate_monthly_saving(product, request)

        # 신뢰도 안내
        reliability_note = None
        if request.data_source in ["user_input_recent", "user_input_old"]:
            reliability_note = "사용자 입력 신용점수 기반 추정입니다. API 연동시 더 정확한 승인 확률 제공"

        return ProductMatch(
            product=product,
            category=ProductCategory.IMMEDIATE,
            approval_probability=f"{base_probability}%",
            match_score=match_score,
            expected_benefit=expected_benefit,
            monthly_saving=monthly_saving,
            match_reason=f"현재 신용점수({request.current_credit_score})로 승인 가능성이 높습니다",
            reliability_note=reliability_note,
            application_strategy="즉시 신청 권장"
        )

    def _create_after_improvement_match(
        self,
        product: FinancialProduct,
        request: ProductMatchRequest,
        score_gap: int
    ) -> ProductMatch:
        """개선 후 가능한 상품 매칭"""
        match_score = self._calculate_match_score(product, request) - 20

        improvements = [
            f"신용점수 {score_gap}점 향상 필요",
            "3개월 이상 연체 없이 관리",
        ]

        if request.debt_ratio > 40:
            improvements.append("부채비율 40% 이하로 낮추기")

        expected_benefit = self._calculate_expected_benefit(product, request)
        monthly_saving = self._calculate_monthly_saving(product, request)

        return ProductMatch(
            product=product,
            category=ProductCategory.AFTER_IMPROVEMENT,
            approval_probability="60-80%",
            match_score=match_score,
            expected_benefit=expected_benefit,
            monthly_saving=monthly_saving,
            match_reason=f"신용점수 개선 후 승인 가능 (현재 {score_gap}점 부족)",
            required_improvements=improvements,
            application_strategy=f"3-6개월 신용 개선 후 신청 권장"
        )

    def _create_long_term_match(
        self,
        product: FinancialProduct,
        request: ProductMatchRequest,
        score_gap: int
    ) -> ProductMatch:
        """장기 목표 상품 매칭"""
        match_score = self._calculate_match_score(product, request) - 40

        return ProductMatch(
            product=product,
            category=ProductCategory.LONG_TERM,
            approval_probability="30-50%",
            match_score=match_score,
            expected_benefit=self._calculate_expected_benefit(product, request),
            monthly_saving=self._calculate_monthly_saving(product, request),
            match_reason=f"장기 신용 개선 후 목표 가능 ({score_gap}점 향상 필요)",
            required_improvements=[
                f"신용점수 {score_gap}점 향상 필요",
                "6개월 이상 체계적인 신용 관리",
                "부채비율 30% 이하로 낮추기"
            ],
            application_strategy="1년 이상 장기 계획으로 신용 개선"
        )

    def _calculate_match_score(
        self,
        product: FinancialProduct,
        request: ProductMatchRequest
    ) -> int:
        """매칭 점수 계산 (0-100)"""
        score = 50  # 기본 점수

        # 신용점수 범위 적합도
        if product.min_credit_score:
            if request.current_credit_score >= product.min_credit_score + 50:
                score += 20  # 여유있게 충족
            elif request.current_credit_score >= product.min_credit_score:
                score += 10  # 최소 요건 충족

        # 부채비율 적합도
        if request.debt_ratio < 30:
            score += 15
        elif request.debt_ratio < 50:
            score += 5

        # 금리 혜택
        if product.interest_rate_min and product.interest_rate_min < 10:
            score += 15  # 저금리 상품

        return min(score, 100)

    def _calculate_expected_benefit(
        self,
        product: FinancialProduct,
        request: ProductMatchRequest
    ) -> str:
        """예상 혜택 계산"""
        if product.product_type == ProductType.REFINANCING:
            return "기존 대출 통합 및 금리 절감 가능"
        elif product.product_type == ProductType.GOVERNMENT_SUPPORT:
            return "정부 지원으로 저금리 대출 가능"
        elif product.interest_rate_min:
            return f"연 {product.interest_rate_min}% 저금리 적용 가능"
        else:
            return "상품별 혜택 확인 필요"

    def _calculate_monthly_saving(
        self,
        product: FinancialProduct,
        request: ProductMatchRequest
    ) -> Optional[int]:
        """월 절약액 계산 (대략적 추정)"""
        if product.product_type == ProductType.REFINANCING and product.interest_rate_max:
            # 간단한 예시 계산 (실제로는 더 정교한 계산 필요)
            assumed_current_rate = 12.0
            if product.interest_rate_max < assumed_current_rate:
                rate_difference = assumed_current_rate - product.interest_rate_max
                # 대출 2천만원 가정시 월 절약액
                return int(20000000 * (rate_difference / 100) / 12)

        return None

    def _generate_application_strategy(
        self,
        immediate_options: List[ProductMatch],
        after_improvement: List[ProductMatch],
        request: ProductMatchRequest
    ) -> str:
        """전체 신청 전략 생성"""
        if immediate_options:
            return (
                "1단계: 즉시 신청 가능한 상품 우선 신청\n"
                "2단계: 승인 결과 확인 후 추가 상품 검토\n"
                "3단계: 신용 개선 후 더 나은 조건 상품 재신청"
            )
        elif after_improvement:
            return (
                "1단계: 3-6개월 신용 개선 계획 수립\n"
                "2단계: 목표 달성 후 상품 신청\n"
                "3단계: 지속적인 신용 관리로 더 나은 조건 확보"
            )
        else:
            return (
                "1단계: 6개월 이상 체계적인 신용 개선\n"
                "2단계: 단계별 목표 달성 모니터링\n"
                "3단계: 신용점수 충분히 향상 후 신청"
            )

    def _generate_data_improvement_benefit(self, data_source: str) -> str:
        """데이터 개선시 혜택 안내"""
        if data_source in ["nice_api", "kcb_api"]:
            return "실시간 API 연동으로 가장 정확한 상품 추천을 제공하고 있습니다."
        elif data_source == "user_input_recent":
            return (
                "💡 신용평가사 API 연동시 다음이 가능합니다:\n"
                "- 실시간 신용점수 기반 정확한 승인 확률\n"
                "- 더 다양한 맞춤형 상품 추천\n"
                "- 신용점수 변화 추이 분석"
            )
        else:
            return (
                "⚠️ 최신 신용점수 입력 또는 API 연동시:\n"
                "- 승인 확률 정확도 향상 (현재 추정치 사용)\n"
                "- 더 적합한 상품 추천 가능\n"
                "- 신청 전략 정확도 개선"
            )

    def _generate_warnings(self, request: ProductMatchRequest) -> List[str]:
        """주의사항 생성"""
        warnings = []

        if request.debt_ratio > 50:
            warnings.append(
                "⚠️ 부채비율이 50%를 초과하여 대출 승인이 어려울 수 있습니다. "
                "기존 대출 정리를 우선 고려하세요."
            )

        if request.data_source in ["user_input_old", "estimated"]:
            warnings.append(
                "⚠️ 신용점수 정보가 오래되었거나 추정치입니다. "
                "실제 승인 결과와 차이가 있을 수 있습니다."
            )

        if request.current_credit_score < 600:
            warnings.append(
                "⚠️ 신용점수가 낮아 일반 금융상품 승인이 어려울 수 있습니다. "
                "서민금융상품을 우선 검토하세요."
            )

        return warnings

    def _generate_recommendations(
        self,
        immediate_options: List[ProductMatch],
        request: ProductMatchRequest
    ) -> List[str]:
        """추천사항 생성"""
        recommendations = []

        if immediate_options:
            recommendations.append(
                "✅ 즉시 신청 가능한 상품이 있습니다. "
                "승인 확률이 높은 순서대로 신청하세요."
            )

        if request.debt_ratio > 40:
            recommendations.append(
                "✅ 대환대출을 통해 기존 고금리 대출을 저금리로 전환하면 "
                "이자 부담을 줄이고 신용점수도 개선할 수 있습니다."
            )

        recommendations.append(
            "✅ 여러 금융기관에 동시 신청하면 신용점수에 악영향을 줄 수 있습니다. "
            "승인 가능성이 높은 곳부터 순차적으로 신청하세요."
        )

        return recommendations

