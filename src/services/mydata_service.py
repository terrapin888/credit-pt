import sys
"""마이데이터 API 연동 서비스"""
import os
from typing import List, Dict, Optional
from datetime import datetime, timedelta
from ..models.user_data import (
    MyDataConsent,
    LoanInfo,
    CardInfo,
    AccountInfo,
    TransactionData,
    SpendingPattern,
    SavedUserData,
    UserLoanInput,
    UserCardInput,
    UserAccountInput,
    UserTransactionInput,
    UserDataInputRequest,
)
from .user_data_db_service import UserDataDBService


class MyDataService:
    """마이데이터 API 연동 서비스 (하이브리드: API → 저장된 사용자 입력 → 입력 요청, DB 기반)"""

    def __init__(self):
        self.api_key = os.getenv("MYDATA_API_KEY")
        self.api_url = os.getenv("MYDATA_API_URL", "https://testbed.mydata.or.kr")
        self.client_id = os.getenv("MYDATA_CLIENT_ID")
        self.client_secret = os.getenv("MYDATA_CLIENT_SECRET")
        self.use_mock_data = False  # Mock 데이터 사용 안 함 (v0.5.0)

        # DB 서비스 초기화
        self.db_service = UserDataDBService()

    async def verify_consent(self, consent: MyDataConsent) -> bool:
        """마이데이터 동의 검증"""
        if not consent.is_active:
            return False

        # 동의 유효기간 확인
        consent_expires = consent.consent_date + timedelta(days=consent.data_retention_period)
        if datetime.now() > consent_expires:
            return False

        return True

    async def get_loan_info(self, user_id: str, consent: MyDataConsent) -> List[LoanInfo] | UserDataInputRequest:
        """대출 정보 조회 (하이브리드: API → 저장값 → 입력요청)"""
        if not await self.verify_consent(consent):
            raise ValueError("마이데이터 동의가 유효하지 않습니다")

        if not consent.loan_info_consent:
            raise ValueError("대출 정보 조회 동의가 필요합니다")

        # 1단계: 마이데이터 API 시도
        if not self.use_mock_data:
            try:
                from ..clients.mydata_api_client import MyDataAPIClient
                from ..clients.mydata_oauth_client import MyDataOAuthClient

                oauth_client = MyDataOAuthClient()
                api_client = MyDataAPIClient(oauth_client)

                loan_list = await api_client.get_loan_list(user_id)

                # API 응답을 LoanInfo 객체로 변환
                return [
                    LoanInfo(
                        loan_id=loan["loan_id"],
                        institution=loan["org_name"],
                        loan_type=loan["loan_type"],
                        principal=loan["principal"],
                        balance=loan["balance"],
                        interest_rate=loan["interest_rate"],
                        monthly_payment=loan["monthly_payment"],
                        start_date=datetime.strptime(loan["start_date"], "%Y%m%d"),
                        end_date=datetime.strptime(loan["end_date"], "%Y%m%d"),
                        overdue_count=loan.get("overdue_count", 0)
                    )
                    for loan in loan_list
                ]
            except Exception:
                pass  # 2단계로 이동

        # 2단계: 저장된 사용자 입력 조회
        saved_data = self.get_saved_user_data(user_id)
        if saved_data and saved_data.loans:
            return saved_data.loans

        # 3단계: Mock 데이터 사용 (개발 모드)
        if self.use_mock_data:
            return self._get_mock_loan_info(user_id)

        # 4단계: 사용자 입력 요청 반환
        return UserDataInputRequest(
            user_id=user_id,
            request_type="loan",
            message="대출 정보를 직접 입력해주세요. API 연동이 불가능한 경우 사용자님의 대출 정보를 입력하시면 분석에 활용됩니다.",
            required_fields=[
                "institution (금융기관)",
                "loan_type (대출유형)",
                "balance (잔액)",
                "interest_rate (금리, %)",
                "monthly_payment (월상환액)",
                "overdue_count (연체횟수, 0이면 없음)"
            ]
        )

    async def get_card_info(self, user_id: str, consent: MyDataConsent) -> List[CardInfo]:
        """카드 정보 조회"""
        if not await self.verify_consent(consent):
            raise ValueError("마이데이터 동의가 유효하지 않습니다")

        if not consent.card_info_consent:
            raise ValueError("카드 정보 조회 동의가 필요합니다")

        if self.use_mock_data:
            return self._get_mock_card_info(user_id)

        # 마이데이터 테스트베드 API 호출
        try:
            from ..clients.mydata_api_client import MyDataAPIClient
            from ..clients.mydata_oauth_client import MyDataOAuthClient

            oauth_client = MyDataOAuthClient()
            api_client = MyDataAPIClient(oauth_client)

            card_list = await api_client.get_card_list(user_id)

            # API 응답을 CardInfo 객체로 변환
            return [
                CardInfo(
                    card_id=card["card_id"],
                    card_name=card["card_name"],
                    institution=card["org_name"],
                    card_type=card["card_type"],
                    credit_limit=card["credit_limit"],
                    current_usage=card["current_usage"],
                    usage_rate=card["usage_rate"],
                    overdue_count=card.get("overdue_count", 0),
                    last_payment_date=datetime.strptime(card["payment_due_date"], "%Y%m%d")
                )
                for card in card_list
            ]
        except Exception:
            return []

    async def get_account_info(self, user_id: str, consent: MyDataConsent) -> List[AccountInfo]:
        """계좌 정보 조회"""
        if not await self.verify_consent(consent):
            raise ValueError("마이데이터 동의가 유효하지 않습니다")

        if not consent.account_info_consent:
            raise ValueError("계좌 정보 조회 동의가 필요합니다")

        if self.use_mock_data:
            return self._get_mock_account_info(user_id)

        # 마이데이터 테스트베드 API 호출
        try:
            from ..clients.mydata_api_client import MyDataAPIClient
            from ..clients.mydata_oauth_client import MyDataOAuthClient

            oauth_client = MyDataOAuthClient()
            api_client = MyDataAPIClient(oauth_client)

            account_list = await api_client.get_account_list(user_id)

            # API 응답을 AccountInfo 객체로 변환
            return [
                AccountInfo(
                    account_id=account["account_id"],
                    institution=account["org_name"],
                    org_code=account["org_code"],
                    account_type=account["account_type"],
                    balance=account["balance"],
                    account_number=account["account_number"],
                    opened_date=datetime.strptime(account["opened_date"], "%Y%m%d")
                )
                for account in account_list
            ]
        except Exception:
            return []

    async def get_transactions(
        self,
        user_id: str,
        consent: MyDataConsent,
        start_date: datetime,
        end_date: datetime
    ) -> List[TransactionData]:
        """거래 내역 조회"""
        if not await self.verify_consent(consent):
            raise ValueError("마이데이터 동의가 유효하지 않습니다")

        if not consent.transaction_info_consent:
            raise ValueError("거래 내역 조회 동의가 필요합니다")

        if self.use_mock_data:
            return self._get_mock_transactions(user_id, start_date, end_date)

        # 실제 마이데이터 API 호출
        try:
            from ..clients.mydata_api_client import MyDataAPIClient
            from ..clients.mydata_oauth_client import MyDataOAuthClient

            oauth_client = MyDataOAuthClient()
            api_client = MyDataAPIClient(oauth_client)

            # 1단계: 계좌 목록 조회
            accounts = await self.get_account_info(user_id, consent)

            all_transactions = []

            # 2단계: 각 계좌별 거래내역 조회
            for account in accounts:
                transactions = await api_client.get_account_transactions(
                    user_id=user_id,
                    account_id=account.account_id,
                    org_code=account.org_code,
                    start_date=start_date.strftime("%Y%m%d"),
                    end_date=end_date.strftime("%Y%m%d")
                )

                # API 응답을 TransactionData 객체로 변환
                for tx in transactions:
                    all_transactions.append(TransactionData(
                        transaction_id=tx["transaction_id"],
                        transaction_date=datetime.strptime(tx["transaction_date"], "%Y%m%d"),
                        transaction_type=tx["transaction_type"],
                        amount=tx["amount"],
                        balance=tx["balance"],
                        description=tx.get("description", ""),
                        category=tx.get("category", "기타")
                    ))

            return all_transactions

        except Exception:
            return []

    async def analyze_spending_pattern(
        self,
        user_id: str,
        consent: MyDataConsent,
        months: int = 3
    ) -> SpendingPattern | UserDataInputRequest:
        """
        지출 패턴 분석 (하이브리드: API → 저장값 → Mock → 사용자입력)

        Fallback 체인:
        1. 마이데이터 API 조회 시도
        2. 저장된 사용자 입력 데이터 확인
        3. Mock 데이터 사용 (개발 모드)
        4. 사용자 입력 요청
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30 * months)

        # 1단계: API 시도 (use_mock_data가 False인 경우)
        if not self.use_mock_data:
            try:
                transactions = await self.get_transactions(user_id, consent, start_date, end_date)
                if transactions:
                    return self._calculate_spending_pattern(
                        user_id, transactions, start_date, end_date, months
                    )
            except Exception:
                pass

        # 2단계: 저장된 사용자 입력 확인
        saved_data = self.get_saved_user_data(user_id)
        if saved_data and saved_data.spending_pattern:
            return saved_data.spending_pattern

        # 3단계: Mock 데이터 사용 (개발 모드)
        if self.use_mock_data:
            transactions = self._get_mock_transactions(user_id, start_date, end_date)
            return self._calculate_spending_pattern(
                user_id, transactions, start_date, end_date, months
            )

        # 4단계: 사용자 입력 요청
        return UserDataInputRequest(
            user_id=user_id,
            request_type="transaction",
            message=(
                "거래내역 API 조회가 불가능합니다. "
                "월평균 카테고리별 지출액을 입력해주세요."
            ),
            required_fields=[
                "monthly_spending_by_category (dict): 카테고리명: 월평균 지출액",
                "예시: {\"식비\": 500000, \"교통비\": 200000, \"대출이자\": 400000}"
            ]
        )

    def _calculate_spending_pattern(
        self,
        user_id: str,
        transactions: List[TransactionData],
        start_date: datetime,
        end_date: datetime,
        months: int
    ) -> SpendingPattern:
        """거래내역 데이터로부터 지출 패턴 계산 (Phase 3: P2.1 - 자동 분류)"""
        from .spending_classifier import get_spending_classifier

        # Phase 3: P2.1 - 지출 분류기 초기화
        classifier = get_spending_classifier()

        # 지출 트랜잭션만 필터링
        spendings = [t for t in transactions if t.transaction_type == "출금"]

        # 카테고리별 지출 집계 (Phase 3: P2.1 - 자동 분류 적용)
        spending_by_category = {}
        total_spending = 0
        classification_count = 0  # 자동 분류된 건수

        for spending in spendings:
            # Phase 3: P2.1 - NLP 기반 자동 분류
            category, confidence = classifier.classify(
                description=spending.description or "",
                existing_category=spending.category
            )

            if not spending.category:  # 자동 분류된 경우
                classification_count += 1

            spending_by_category[category] = spending_by_category.get(category, 0) + spending.amount
            total_spending += spending.amount

        # 위험 지출 항목 식별
        risky_spendings = self._identify_risky_spendings(spending_by_category, total_spending)

        # 절약 기회 식별
        saving_opportunities = self._identify_saving_opportunities(spending_by_category)

        return SpendingPattern(
            user_id=user_id,
            analysis_period=f"{start_date.date()} ~ {end_date.date()}",
            total_spending=total_spending,
            average_monthly_spending=total_spending // months,
            spending_by_category=spending_by_category,
            risky_spendings=risky_spendings,
            saving_opportunities=saving_opportunities
        )

    def _identify_risky_spendings(
        self,
        spending_by_category: Dict[str, int],
        total_spending: int
    ) -> List[Dict]:
        """위험 지출 항목 식별"""
        risky_items = []

        # 고금리 대출 이자 지출 (신용에 악영향)
        if "대출이자" in spending_by_category:
            interest_amount = spending_by_category["대출이자"]
            if interest_amount / total_spending > 0.2:  # 20% 이상
                risky_items.append({
                    "category": "대출이자",
                    "amount": interest_amount,
                    "risk_level": "높음",
                    "impact": "높은 이자 부담은 신용점수에 악영향을 줍니다",
                    "recommendation": "대환대출로 금리를 낮추는 것을 고려하세요"
                })

        # 카드 연체료
        if "연체료" in spending_by_category:
            risky_items.append({
                "category": "연체료",
                "amount": spending_by_category["연체료"],
                "risk_level": "매우높음",
                "impact": "연체는 신용점수에 직접적인 악영향을 줍니다",
                "recommendation": "즉시 연체금을 해결하고 자동이체를 설정하세요"
            })

        return risky_items

    def _identify_saving_opportunities(
        self,
        spending_by_category: Dict[str, int]
    ) -> List[Dict]:
        """절약 기회 식별"""
        opportunities = []

        # 구독 서비스 중복 지출
        if "구독서비스" in spending_by_category:
            opportunities.append({
                "category": "구독서비스",
                "current_amount": spending_by_category["구독서비스"],
                "saving_potential": int(spending_by_category["구독서비스"] * 0.3),
                "action": "미사용 구독 서비스 해지 및 통합 요금제 검토"
            })

        return opportunities

    async def estimate_monthly_income(
        self,
        user_id: str,
        consent: MyDataConsent,
        months: int = 3
    ) -> Dict:
        """
        거래 내역에서 월 소득 추정

        분석 방법:
        1. 입금 거래 중 '급여', '월급', '상여', '보너스' 등 키워드 식별
        2. 정기적인 대량 입금 패턴 분석 (매월 비슷한 날짜, 비슷한 금액)
        3. 월 평균 소득 계산

        Returns:
            {
                'estimated_monthly_income': int,  # 추정 월소득
                'income_sources': List[Dict],     # 소득원 목록
                'confidence': str,                # 신뢰도 (높음/보통/낮음)
                'method': str                     # 추정 방법
            }
        """
        end_date = datetime.now()
        start_date = end_date - timedelta(days=30 * months)

        # 거래 내역 조회
        try:
            transactions = await self.get_transactions(user_id, consent, start_date, end_date)
        except Exception:
            transactions = []

        if not transactions:
            return {
                'estimated_monthly_income': 0,
                'income_sources': [],
                'confidence': '불가',
                'method': 'no_data'
            }

        # 입금 거래만 필터링
        income_transactions = [t for t in transactions if t.transaction_type == "입금"]

        # 소득 관련 키워드
        income_keywords = ['급여', '월급', '상여', '보너스', '성과급', '수당', '연봉', '임금', '페이']

        # 소득원 분류
        salary_income = []  # 급여성 소득
        regular_income = []  # 정기 입금 (큰 금액)
        other_income = []    # 기타 입금

        for tx in income_transactions:
            desc = tx.description.lower() if tx.description else ""

            # 급여 키워드 매칭
            is_salary = any(keyword in desc for keyword in income_keywords)

            if is_salary:
                salary_income.append(tx)
            elif tx.amount >= 1000000:  # 100만원 이상 정기 입금
                regular_income.append(tx)
            else:
                other_income.append(tx)

        # 월 소득 계산
        total_salary = sum(tx.amount for tx in salary_income)
        total_regular = sum(tx.amount for tx in regular_income)

        # 월 평균 계산
        monthly_salary = total_salary // months if salary_income else 0
        monthly_regular = total_regular // months if regular_income else 0

        # 신뢰도 판정
        if salary_income:
            confidence = '높음'
            estimated_income = monthly_salary
            method = 'salary_keyword'
        elif regular_income:
            confidence = '보통'
            estimated_income = monthly_regular
            method = 'regular_deposit'
        else:
            confidence = '낮음'
            # 전체 입금의 월평균
            total_income = sum(tx.amount for tx in income_transactions)
            estimated_income = total_income // months
            method = 'total_deposit'

        # 소득원 정리
        income_sources = []
        if salary_income:
            income_sources.append({
                'type': '급여',
                'monthly_amount': monthly_salary,
                'transaction_count': len(salary_income)
            })
        if regular_income:
            income_sources.append({
                'type': '정기입금',
                'monthly_amount': monthly_regular,
                'transaction_count': len(regular_income)
            })

        return {
            'estimated_monthly_income': estimated_income,
            'income_sources': income_sources,
            'confidence': confidence,
            'method': method
        }

    async def get_total_assets(
        self,
        user_id: str,
        consent: MyDataConsent
    ) -> Dict:
        """
        총 자산 현황 조회

        Returns:
            {
                'total_assets': int,           # 총 자산
                'liquid_assets': int,          # 유동 자산 (입출금 계좌)
                'savings_assets': int,         # 저축 자산 (예적금)
                'account_count': int,          # 계좌 수
                'accounts': List[Dict]         # 계좌별 상세
            }
        """
        try:
            accounts = await self.get_account_info(user_id, consent)
        except Exception:
            return {
                'total_assets': 0,
                'liquid_assets': 0,
                'savings_assets': 0,
                'account_count': 0,
                'accounts': []
            }

        if not accounts:
            return {
                'total_assets': 0,
                'liquid_assets': 0,
                'savings_assets': 0,
                'account_count': 0,
                'accounts': []
            }

        liquid_assets = 0
        savings_assets = 0
        account_details = []

        for account in accounts:
            account_type = account.account_type.lower()

            # 계좌 유형별 분류
            if '입출금' in account_type or '보통' in account_type:
                liquid_assets += account.balance
                asset_type = '유동자산'
            elif '예금' in account_type or '적금' in account_type or '저축' in account_type:
                savings_assets += account.balance
                asset_type = '저축자산'
            else:
                liquid_assets += account.balance
                asset_type = '기타'

            account_details.append({
                'institution': account.institution,
                'type': account.account_type,
                'asset_type': asset_type,
                'balance': account.balance
            })

        return {
            'total_assets': liquid_assets + savings_assets,
            'liquid_assets': liquid_assets,
            'savings_assets': savings_assets,
            'account_count': len(accounts),
            'accounts': account_details
        }

    # Mock 데이터 생성 메서드들 (개발/테스트용)
    def _get_mock_loan_info(self, user_id: str) -> List[LoanInfo]:
        """Mock 대출 정보"""
        return [
            LoanInfo(
                loan_id="LOAN001",
                institution="○○은행",
                loan_type="신용대출",
                principal=10000000,
                balance=8500000,
                interest_rate=8.5,
                monthly_payment=350000,
                start_date=datetime(2024, 1, 15),
                end_date=datetime(2026, 1, 15),
                overdue_count=0
            ),
            LoanInfo(
                loan_id="LOAN002",
                institution="△△저축은행",
                loan_type="담보대출",
                principal=15000000,
                balance=12000000,
                interest_rate=12.0,
                monthly_payment=450000,
                start_date=datetime(2023, 6, 1),
                end_date=datetime(2028, 6, 1),
                overdue_count=1  # 연체 1회
            )
        ]

    def _get_mock_card_info(self, user_id: str) -> List[CardInfo]:
        """Mock 카드 정보"""
        return [
            CardInfo(
                card_id="CARD001",
                card_name="○○체크카드",
                institution="○○은행",
                card_type="체크카드",
                credit_limit=3000000,
                current_usage=1500000,
                usage_rate=50.0,
                overdue_count=0,
                last_payment_date=datetime(2025, 1, 10)
            ),
            CardInfo(
                card_id="CARD002",
                card_name="△△신용카드",
                institution="△△카드",
                card_type="신용카드",
                credit_limit=5000000,
                current_usage=4200000,
                usage_rate=84.0,  # 높은 사용률
                overdue_count=1,
                last_payment_date=datetime(2024, 12, 25)
            )
        ]

    def _get_mock_account_info(self, user_id: str) -> List[AccountInfo]:
        """Mock 계좌 정보"""
        return [
            AccountInfo(
                account_id="ACC001",
                institution="○○은행",
                org_code="0001",
                account_type="입출금통장",
                balance=2500000,
                account_number="123-456-789012",
                opened_date=datetime(2020, 3, 15)
            )
        ]

    def _get_mock_transactions(
        self,
        user_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> List[TransactionData]:
        """Mock 거래 내역"""
        # 간단한 mock 거래 내역 생성
        transactions = []
        base_date = start_date

        while base_date <= end_date:
            # 월급 입금 (매월 25일)
            if base_date.day == 25:
                transactions.append(TransactionData(
                    transaction_id=f"TRX_{base_date.strftime('%Y%m%d')}_001",
                    transaction_date=base_date,
                    transaction_type="입금",
                    amount=3500000,
                    balance=3500000,
                    description="급여",
                    category="수입"
                ))

            # 대출 이자 (매월 1일)
            if base_date.day == 1:
                transactions.append(TransactionData(
                    transaction_id=f"TRX_{base_date.strftime('%Y%m%d')}_002",
                    transaction_date=base_date,
                    transaction_type="출금",
                    amount=180000,
                    balance=3320000,
                    description="대출이자",
                    category="대출이자"
                ))

            base_date += timedelta(days=1)

        return transactions

    # ========== 사용자 입력 데이터 저장 및 조회 ==========

    async def save_user_loan_data(self, input_data: UserLoanInput) -> None:
        """사용자 대출 정보 저장 (DB)"""
        user_id = input_data.user_id

        # dict를 LoanInfo로 변환
        loans = []
        for loan_dict in input_data.loans:
            # principal, balance 둘 다 체크 (어느 쪽으로 와도 처리)
            principal = loan_dict.get("principal", 0) or loan_dict.get("balance", 0)
            balance = loan_dict.get("balance", 0) or loan_dict.get("principal", 0)

            loans.append(LoanInfo(
                loan_id=f"USER_LOAN_{len(loans)+1}",
                institution=loan_dict.get("institution", "직접입력"),
                loan_type=loan_dict.get("loan_type", "대출"),
                principal=principal,
                balance=balance,
                interest_rate=loan_dict.get("interest_rate", 0.0),
                monthly_payment=loan_dict.get("monthly_payment", 0),
                start_date=datetime.now(),
                end_date=datetime.now() + timedelta(days=365*3),
                overdue_count=loan_dict.get("overdue_count", 0)
            ))

        # DB에 저장
        self.db_service.save_loans(user_id, loans)

    async def save_user_card_data(self, input_data: UserCardInput) -> None:
        """사용자 카드 정보 저장 (DB)"""
        user_id = input_data.user_id

        # dict를 CardInfo로 변환
        cards = []
        for card_dict in input_data.cards:
            credit_limit = card_dict.get("credit_limit", 0)
            current_usage = card_dict.get("current_usage", 0)
            usage_rate = (current_usage / credit_limit * 100) if credit_limit > 0 else 0

            cards.append(CardInfo(
                card_id=f"USER_CARD_{len(cards)+1}",
                card_name=card_dict.get("card_name", "직접입력카드"),
                institution=card_dict.get("institution", "직접입력"),
                card_type=card_dict.get("card_type", "신용카드"),
                credit_limit=credit_limit,
                current_usage=current_usage,
                usage_rate=usage_rate,
                overdue_count=card_dict.get("overdue_count", 0),
                last_payment_date=datetime.now()
            ))

        # DB에 저장
        self.db_service.save_cards(user_id, cards)

    async def save_user_account_data(self, input_data: UserAccountInput) -> None:
        """사용자 계좌 정보 저장 (DB)"""
        user_id = input_data.user_id

        # dict를 AccountInfo로 변환
        accounts = []
        for account_dict in input_data.accounts:
            accounts.append(AccountInfo(
                account_id=f"USER_ACC_{len(accounts)+1}",
                institution=account_dict.get("institution", "직접입력"),
                org_code="USER",
                account_type=account_dict.get("account_type", "입출금"),
                balance=account_dict.get("balance", 0),
                account_number="****",
                opened_date=datetime.now()
            ))

        # DB에 저장
        self.db_service.save_accounts(user_id, accounts)

    async def save_user_transaction_data(self, input_data: UserTransactionInput) -> None:
        """사용자 거래내역 (간소화) 저장 (DB)"""
        user_id = input_data.user_id

        # 월평균 카테고리별 지출을 SpendingPattern으로 변환
        total_spending = sum(input_data.monthly_spending_by_category.values())

        spending_pattern = SpendingPattern(
            user_id=user_id,
            analysis_period=f"사용자 입력 ({datetime.now().strftime('%Y-%m')})",
            total_spending=total_spending,
            average_monthly_spending=total_spending,
            spending_by_category=input_data.monthly_spending_by_category,
            risky_spendings=[],
            saving_opportunities=[]
        )

        # 위험 지출 및 절약 기회 재계산
        spending_pattern.risky_spendings = self._identify_risky_spendings(
            input_data.monthly_spending_by_category,
            total_spending
        )
        spending_pattern.saving_opportunities = self._identify_saving_opportunities(
            input_data.monthly_spending_by_category
        )

        # DB에 저장
        self.db_service.save_spending_pattern(user_id, spending_pattern)

    def get_saved_user_data(self, user_id: str) -> Optional[SavedUserData]:
        """저장된 사용자 데이터 조회 (DB)"""
        return self.db_service.get_saved_user_data(user_id)
