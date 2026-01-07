"""사용자 데이터 관련 모델"""
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, EmailStr


class UserProfile(BaseModel):
    """사용자 프로필"""
    user_id: str = Field(..., description="사용자 ID")
    name: Optional[str] = Field(None, description="이름")
    email: Optional[EmailStr] = Field(None, description="이메일")
    phone: Optional[str] = Field(None, description="전화번호")
    business_type: Optional[str] = Field(None, description="사업자 유형 (개인/법인)")
    monthly_income: Optional[int] = Field(None, description="월 소득")
    created_at: datetime = Field(default_factory=datetime.now, description="가입일")


class MyDataConsent(BaseModel):
    """마이데이터 동의 정보"""
    user_id: str = Field(..., description="사용자 ID")
    consent_date: datetime = Field(default_factory=datetime.now, description="동의 일시")
    consent_items: List[str] = Field(default_factory=list, description="동의 항목")
    data_retention_period: int = Field(default=365, description="데이터 보유 기간 (일)")
    is_active: bool = Field(default=True, description="동의 활성 상태")

    # 동의 범위
    loan_info_consent: bool = Field(..., description="대출 정보 동의")
    card_info_consent: bool = Field(..., description="카드 정보 동의")
    account_info_consent: bool = Field(..., description="계좌 정보 동의")
    transaction_info_consent: bool = Field(..., description="거래 내역 동의")

    def __init__(self, **data):
        super().__init__(**data)
        # consent_items 자동 생성 (비어있는 경우)
        if not self.consent_items:
            items = []
            if self.loan_info_consent:
                items.append("대출 정보 조회")
            if self.card_info_consent:
                items.append("카드 정보 조회")
            if self.account_info_consent:
                items.append("계좌 정보 조회")
            if self.transaction_info_consent:
                items.append("거래 내역 조회")
            self.consent_items = items


class TransactionData(BaseModel):
    """거래 내역 데이터"""
    transaction_id: str = Field(..., description="거래 ID")
    transaction_date: datetime = Field(..., description="거래 일시")
    transaction_type: str = Field(..., description="거래 유형 (입금/출금)")
    amount: int = Field(..., description="거래 금액")
    balance: int = Field(..., description="잔액")
    description: Optional[str] = Field(None, description="거래 설명")
    category: Optional[str] = Field(None, description="거래 카테고리")


class LoanInfo(BaseModel):
    """대출 정보"""
    loan_id: str = Field(..., description="대출 ID")
    institution: str = Field(..., description="금융기관")
    loan_type: str = Field(..., description="대출 유형")
    principal: int = Field(..., description="원금")
    balance: int = Field(..., description="잔액")
    interest_rate: float = Field(..., description="금리 (%)")
    monthly_payment: int = Field(..., description="월 상환액")
    start_date: datetime = Field(..., description="대출 시작일")
    end_date: datetime = Field(..., description="만기일")
    overdue_count: int = Field(default=0, description="연체 횟수")


class CardInfo(BaseModel):
    """신용카드 정보"""
    card_id: str = Field(..., description="카드 ID")
    card_name: str = Field(..., description="카드명")
    institution: str = Field(..., description="발급기관")
    card_type: str = Field(..., description="카드 유형")
    credit_limit: int = Field(..., description="이용 한도")
    current_usage: int = Field(..., description="당월 이용액")
    usage_rate: float = Field(..., description="이용률 (%)")
    overdue_count: int = Field(default=0, description="연체 횟수")
    last_payment_date: Optional[datetime] = Field(None, description="최근 결제일")


class AccountInfo(BaseModel):
    """계좌 정보"""
    account_id: str = Field(..., description="계좌 ID")
    institution: str = Field(..., description="금융기관")
    org_code: str = Field(..., description="기관 코드")
    account_type: str = Field(..., description="계좌 유형")
    balance: int = Field(..., description="잔액")
    account_number: str = Field(..., description="계좌번호")
    opened_date: datetime = Field(..., description="개설일")


class SpendingPattern(BaseModel):
    """지출 패턴 분석"""
    user_id: str = Field(..., description="사용자 ID")
    analysis_period: str = Field(..., description="분석 기간")
    total_spending: int = Field(..., description="총 지출액")
    average_monthly_spending: int = Field(..., description="월 평균 지출")

    # 카테고리별 지출
    spending_by_category: dict = Field(..., description="카테고리별 지출")

    # 위험 지출 항목
    risky_spendings: List[dict] = Field(
        default_factory=list,
        description="신용에 악영향을 주는 지출"
    )

    # 절약 가능 항목
    saving_opportunities: List[dict] = Field(
        default_factory=list,
        description="절약 가능한 지출 항목"
    )


class SpendingOptimizationPlan(BaseModel):
    """지출 최적화 계획"""
    user_id: str = Field(..., description="사용자 ID")
    current_pattern: SpendingPattern = Field(..., description="현재 지출 패턴")

    # 최적화 목표
    target_monthly_saving: int = Field(..., description="목표 월 절약액")
    target_credit_improvement: int = Field(..., description="목표 신용점수 향상")

    # 구체적 실행 계획
    action_items: List[dict] = Field(..., description="실행 항목")
    priority_actions: List[str] = Field(..., description="우선순위 액션")

    # 예상 효과
    expected_monthly_saving: int = Field(..., description="예상 월 절약액")
    expected_credit_score_change: int = Field(..., description="예상 신용점수 변화")
    achievement_period: str = Field(..., description="달성 예상 기간")


# ========== 사용자 입력 요청 및 저장 모델 ==========

class UserDataInputRequest(BaseModel):
    """사용자 데이터 입력 요청"""
    user_id: str = Field(..., description="사용자 ID")
    request_type: str = Field(..., description="요청 유형 (loan/card/account/transaction)")
    message: str = Field(..., description="사용자에게 보여줄 메시지")
    required_fields: List[str] = Field(..., description="필수 입력 필드 목록")


class UserLoanInput(BaseModel):
    """사용자 대출 정보 입력"""
    user_id: str = Field(..., description="사용자 ID")
    loans: List[dict] = Field(..., description="대출 정보 리스트")

    # 각 대출 dict 구조:
    # {
    #   "institution": "금융기관명",
    #   "loan_type": "대출유형",
    #   "balance": 잔액(int),
    #   "interest_rate": 금리(float),
    #   "monthly_payment": 월상환액(int),
    #   "overdue_count": 연체횟수(int)
    # }


class UserCardInput(BaseModel):
    """사용자 카드 정보 입력"""
    user_id: str = Field(..., description="사용자 ID")
    cards: List[dict] = Field(..., description="카드 정보 리스트")

    # 각 카드 dict 구조:
    # {
    #   "institution": "금융기관명",
    #   "card_name": "카드명",
    #   "card_type": "신용카드/체크카드",
    #   "credit_limit": 한도(int),
    #   "current_usage": 사용액(int),
    #   "overdue_count": 연체횟수(int)
    # }


class UserAccountInput(BaseModel):
    """사용자 계좌 정보 입력"""
    user_id: str = Field(..., description="사용자 ID")
    accounts: List[dict] = Field(..., description="계좌 정보 리스트")

    # 각 계좌 dict 구조:
    # {
    #   "institution": "금융기관명",
    #   "account_type": "입출금/예금/적금",
    #   "balance": 잔액(int)
    # }


class UserTransactionInput(BaseModel):
    """사용자 거래내역 입력 (간소화)"""
    user_id: str = Field(..., description="사용자 ID")
    monthly_spending_by_category: dict = Field(..., description="월평균 카테고리별 지출")

    # 구조 예시:
    # {
    #   "식비": 500000,
    #   "교통비": 200000,
    #   "대출이자": 400000,
    #   "구독서비스": 50000,
    #   ...
    # }


class SavedUserData(BaseModel):
    """저장된 사용자 데이터 (전체)"""
    user_id: str = Field(..., description="사용자 ID")
    saved_at: datetime = Field(default_factory=datetime.now, description="저장 시각")

    # 저장된 데이터
    loans: Optional[List[LoanInfo]] = Field(None, description="대출 정보")
    cards: Optional[List[CardInfo]] = Field(None, description="카드 정보")
    accounts: Optional[List[AccountInfo]] = Field(None, description="계좌 정보")
    spending_pattern: Optional[SpendingPattern] = Field(None, description="지출 패턴")
