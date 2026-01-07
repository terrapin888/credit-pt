"""금융상품 관련 데이터 모델"""
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class ProductType(str, Enum):
    """금융상품 유형"""
    LOAN = "대출"
    REFINANCING = "대환대출"
    CREDIT_CARD = "신용카드"
    SAVINGS = "예적금"
    GOVERNMENT_SUPPORT = "정부지원금융"


class ProductCategory(str, Enum):
    """상품 카테고리"""
    IMMEDIATE = "즉시신청가능"
    AFTER_IMPROVEMENT = "개선후가능"
    LONG_TERM = "장기목표"


class FinancialProduct(BaseModel):
    """금융상품 정보"""
    product_id: str = Field(..., description="상품 ID")
    product_name: str = Field(..., description="상품명")
    product_type: ProductType = Field(..., description="상품 유형")
    institution: str = Field(..., description="금융기관")

    # 상품 조건
    min_credit_score: Optional[int] = Field(None, description="최소 신용점수")
    max_credit_score: Optional[int] = Field(None, description="최대 신용점수")
    interest_rate_min: Optional[float] = Field(None, description="최저 금리 (%)")
    interest_rate_max: Optional[float] = Field(None, description="최고 금리 (%)")
    max_amount: Optional[int] = Field(None, description="최대 한도 (원)")

    # 가입 조건
    eligibility: List[str] = Field(default_factory=list, description="가입 자격 조건")
    required_documents: List[str] = Field(default_factory=list, description="필요 서류")

    # 혜택
    benefits: List[str] = Field(default_factory=list, description="혜택")
    features: List[str] = Field(default_factory=list, description="특징")

    # 추가 정보
    application_url: Optional[str] = Field(None, description="신청 URL")
    contact: Optional[str] = Field(None, description="문의처")
    description: Optional[str] = Field(None, description="상품 설명")


class ProductMatch(BaseModel):
    """상품 매칭 결과"""
    product: FinancialProduct = Field(..., description="금융상품")
    category: ProductCategory = Field(..., description="카테고리")
    approval_probability: str = Field(..., description="승인 가능성 (예: 90%)")
    match_score: int = Field(..., ge=0, le=100, description="매칭 점수")

    # 예상 혜택
    expected_benefit: str = Field(..., description="예상 혜택")
    monthly_saving: Optional[int] = Field(None, description="월 절약액 (원)")

    # 추천 이유
    match_reason: str = Field(..., description="추천 이유")
    reliability_note: Optional[str] = Field(None, description="신뢰도 안내")

    # 신청 전략
    application_strategy: Optional[str] = Field(None, description="신청 전략")
    required_improvements: Optional[List[str]] = Field(None, description="필요한 개선사항")


class ProductMatchRequest(BaseModel):
    """상품 매칭 요청"""
    user_id: str = Field(..., description="사용자 ID")
    current_credit_score: int = Field(..., description="현재 신용점수")
    debt_ratio: float = Field(..., description="부채비율")
    data_source: str = Field(..., description="데이터 출처")
    monthly_income: Optional[int] = Field(None, description="월 소득")
    target_purpose: str = Field(..., description="목적 (예: 대출 통합 및 금리 절약)")


class ProductMatchResult(BaseModel):
    """상품 매칭 결과"""
    user_id: str = Field(..., description="사용자 ID")
    total_matches: int = Field(..., description="총 매칭 상품 수")

    # 카테고리별 매칭 결과
    immediate_options: List[ProductMatch] = Field(
        default_factory=list,
        description="즉시 신청 가능한 상품"
    )
    after_improvement: List[ProductMatch] = Field(
        default_factory=list,
        description="개선 후 가능한 상품"
    )
    long_term_goals: List[ProductMatch] = Field(
        default_factory=list,
        description="장기 목표 상품"
    )

    # 전략 안내
    application_strategy: str = Field(..., description="전체 신청 전략")
    data_improvement_benefit: str = Field(
        ...,
        description="데이터 개선시 혜택"
    )

    # 주의사항
    warnings: List[str] = Field(default_factory=list, description="주의사항")
    recommendations: List[str] = Field(default_factory=list, description="추천사항")
