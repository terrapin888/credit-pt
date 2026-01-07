"""마이데이터 조회 및 요약 MCP Tool (Tool 2a - Phase 2: JWT 인증 통합)"""
from mcp import types
from datetime import datetime
from ..services.mydata_service import MyDataService
from ..services.user_data_db_service import UserDataDBService
from ..models.user_data import UserLoanInput, UserCardInput, UserAccountInput, MyDataConsent
from ..utils.auth_helpers import get_user_id_from_auth, AuthenticationError, create_auth_error_response


async def get_mydata_summary(arguments: dict) -> list[types.TextContent]:
    """
    마이데이터 조회 및 요약 Tool 핸들러 (Phase 2: JWT 인증 통합)

    주요 기능:
    1. 마이데이터 API 기반 금융 데이터 조회 (collect)
    2. 데이터 요약 및 DB 저장
    3. 사용자 수동 입력 저장 (save_loan_data, save_card_data, save_account_data)

    ** 분석은 하지 않습니다 ** -> run_credit_analysis Tool 사용

    Args:
        arguments: Tool 호출 인자
            - token: JWT 인증 토큰 (권장) 또는
            - user_id: 사용자 ID (하위 호환성)
            - action: collect (기본) / save_loan_data / save_card_data / save_account_data
            - loan_info_consent: 대출정보 제공 동의 (collect시)
            - card_info_consent: 카드정보 제공 동의 (collect시)
            - account_info_consent: 계좌정보 제공 동의 (collect시)
            - transaction_info_consent: 거래내역 제공 동의 (collect시)
            - user_data_json: 사용자 입력 데이터 JSON (save 액션시)

    Returns:
        types.TextContent 리스트
    """
    # Phase 2: JWT 인증 처리
    try:
        user_id = await get_user_id_from_auth(arguments)
    except AuthenticationError as e:
        return create_auth_error_response(e)

    # 액션 확인
    action = arguments.get("action", "collect")

    # Save 액션 처리
    if action in ["save_loan_data", "save_card_data", "save_account_data"]:
        user_data = arguments.get("user_data", {})
        return await _handle_save_action(action, user_id, user_data)

    # 기본 collect 액션
    # 동의 정보 확인
    loan_consent = arguments.get("loan_info_consent", False)
    card_consent = arguments.get("card_info_consent", False)
    account_consent = arguments.get("account_info_consent", False)
    transaction_consent = arguments.get("transaction_info_consent", False)

    # 최소 하나의 동의가 필요
    if not any([loan_consent, card_consent, account_consent]):
        return [types.TextContent(
            type="text",
            text="""# ⚠️ 마이데이터 동의 필요

마이데이터 조회를 위해 최소 하나 이상의 정보 제공에 동의해주세요:
- loan_info_consent: 대출정보
- card_info_consent: 카드정보
- account_info_consent: 계좌정보

예시:
```
{
  "user_id": "user123",
  "loan_info_consent": true,
  "card_info_consent": true,
  "account_info_consent": true
}
```
"""
        )]

    service = MyDataService()
    db_service = UserDataDBService()

    try:
        # MyDataConsent 객체 생성
        consent = MyDataConsent(
            user_id=user_id,
            loan_info_consent=loan_consent,
            card_info_consent=card_consent,
            account_info_consent=account_consent,
            transaction_info_consent=transaction_consent
        )

        # 마이데이터 조회
        result_text = f"""# 📦 마이데이터 조회 결과

사용자 ID: {user_id}

"""

        loans = []
        cards = []
        accounts = []

        # 대출 정보 조회
        if loan_consent:
            try:
                loan_data = await service.get_loan_info(user_id, consent)
                # UserDataInputRequest가 반환된 경우 처리
                from ..models.user_data import UserDataInputRequest
                if isinstance(loan_data, UserDataInputRequest):
                    result_text += f"""## 💳 대출 정보
⚠️ {loan_data.message}

"""
                else:
                    loans = loan_data
                if loans:
                    db_service.save_loans(user_id, loans)
                    result_text += f"""## 💳 대출 정보 ({len(loans)}건)

"""
                    for i, loan in enumerate(loans, 1):
                        result_text += f"""### 대출 {i}
- 기관: {loan.institution}
- 종류: {loan.loan_type}
- 원금: {loan.principal:,}원
- 잔액: {loan.balance:,}원
- 금리: {loan.interest_rate}%
- 월 상환액: {loan.monthly_payment:,}원
- 연체 횟수: {loan.overdue_count}회

"""
                else:
                    result_text += "## 💳 대출 정보\n대출 정보가 없습니다.\n\n"
            except Exception as e:
                result_text += f"## 💳 대출 정보\n⚠️ 조회 실패: {str(e)}\n\n"

        # 카드 정보 조회
        if card_consent:
            try:
                cards = await service.get_card_info(user_id, consent)
                if cards:
                    db_service.save_cards(user_id, cards)
                    result_text += f"""## 💎 신용카드 정보 ({len(cards)}건)

"""
                    for i, card in enumerate(cards, 1):
                        result_text += f"""### 카드 {i}
- 기관: {card.institution}
- 카드명: {card.card_name}
- 종류: {card.card_type}
- 한도: {card.credit_limit:,}원
- 사용액: {card.current_usage:,}원
- 사용률: {card.usage_rate:.1f}%
- 연체 횟수: {card.overdue_count}회

"""
                else:
                    result_text += "## 💎 신용카드 정보\n카드 정보가 없습니다.\n\n"
            except Exception as e:
                result_text += f"## 💎 신용카드 정보\n⚠️ 조회 실패: {str(e)}\n\n"

        # 계좌 정보 조회
        if account_consent:
            try:
                accounts = await service.get_account_info(user_id, consent)
                if accounts:
                    db_service.save_accounts(user_id, accounts)
                    result_text += f"""## 🏦 계좌 정보 ({len(accounts)}건)

"""
                    for i, account in enumerate(accounts, 1):
                        result_text += f"""### 계좌 {i}
- 기관: {account.institution}
- 종류: {account.account_type}
- 잔액: {account.balance:,}원
- 계좌번호: {account.account_number}

"""
                else:
                    result_text += "## 🏦 계좌 정보\n계좌 정보가 없습니다.\n\n"
            except Exception as e:
                result_text += f"## 🏦 계좌 정보\n⚠️ 조회 실패: {str(e)}\n\n"

        # 요약 통계
        total_debt = sum(loan.balance for loan in loans)
        total_monthly_payment = sum(loan.monthly_payment for loan in loans)
        total_card_usage = sum(card.current_usage for card in cards)
        total_card_limit = sum(card.credit_limit for card in cards)
        total_account_balance = sum(account.balance for account in accounts)

        result_text += f"""---

## 📊 간단 요약

### 부채 현황
- 총 대출 잔액: {total_debt:,}원
- 월 대출 상환액: {total_monthly_payment:,}원

### 카드 현황
- 총 카드 사용액: {total_card_usage:,}원
- 총 카드 한도: {total_card_limit:,}원
- 평균 사용률: {(total_card_usage / total_card_limit * 100 if total_card_limit > 0 else 0):.1f}%

### 자산 현황
- 총 계좌 잔액: {total_account_balance:,}원

---

## ✅ 데이터 저장 완료

조회된 데이터가 데이터베이스에 저장되었습니다.

## 📌 다음 단계

**1. 상세 신용 분석** (권장)
```
Tool: run_credit_analysis
Input: {{"user_id": "{user_id}", "transaction_info_consent": true}}
```
→ 위험요소, 개선포인트, 시나리오 비교, 지출 패턴 분석

**2. 금융상품 매칭** (분석 후)
```
Tool: public_product_matcher
```
→ 신용 분석 후 맞춤 금융상품 추천
"""

        return [types.TextContent(type="text", text=result_text)]

    except Exception as e:
        return [types.TextContent(
            type="text",
            text=f"""# ❌ 마이데이터 조회 실패

{str(e)}

다시 시도하거나 사용자 데이터를 직접 저장해주세요:
- Tool: `get_mydata_summary`
- Action: `save_loan_data`, `save_card_data`, `save_account_data`
- user_data_json: JSON 형식의 데이터
"""
        )]


async def _handle_save_action(action: str, user_id: str, user_data: dict) -> list[types.TextContent]:
    """사용자 데이터 수동 입력 저장 액션 처리"""
    service = MyDataService()

    try:
        if action == "save_loan_data":
            # 대출 데이터 저장
            if "loans" not in user_data:
                return [types.TextContent(
                    type="text",
                    text="""# ❌ 대출 데이터가 필요합니다

user_data.loans 배열을 제공해주세요.

**입력 형식 예시**:
```json
{
  "action": "save_loan_data",
  "user_data": {
    "loans": [
      {
        "institution": "신한은행",
        "loan_type": "신용대출",
        "principal": 10000000,
        "balance": 8000000,
        "interest_rate": 5.5,
        "monthly_payment": 300000,
        "overdue_count": 0
      }
    ]
  }
}
```
"""
                )]

            loan_input = UserLoanInput(user_id=user_id, loans=user_data["loans"])
            await service.save_user_loan_data(loan_input)

            return [types.TextContent(
                type="text",
                text=f"""# ✅ 대출 데이터 저장 완료

- 사용자 ID: {user_id}
- 저장된 대출 건수: {len(user_data["loans"])}개

다음 분석 시 이 데이터가 사용됩니다.

**다음 단계**: `run_credit_analysis` Tool로 신용 분석을 실행하세요.
"""
            )]

        elif action == "save_card_data":
            # 카드 데이터 저장
            if "cards" not in user_data:
                return [types.TextContent(
                    type="text",
                    text="""# ❌ 카드 데이터가 필요합니다

user_data.cards 배열을 제공해주세요.

**입력 형식 예시**:
```json
{
  "action": "save_card_data",
  "user_data": {
    "cards": [
      {
        "institution": "삼성카드",
        "card_name": "taptap O",
        "card_type": "신용",
        "credit_limit": 5000000,
        "current_usage": 1500000,
        "overdue_count": 0
      }
    ]
  }
}
```
"""
                )]

            card_input = UserCardInput(user_id=user_id, cards=user_data["cards"])
            await service.save_user_card_data(card_input)

            return [types.TextContent(
                type="text",
                text=f"""# ✅ 카드 데이터 저장 완료

- 사용자 ID: {user_id}
- 저장된 카드 건수: {len(user_data["cards"])}개

다음 분석 시 이 데이터가 사용됩니다.

**다음 단계**: `run_credit_analysis` Tool로 신용 분석을 실행하세요.
"""
            )]

        elif action == "save_account_data":
            # 계좌 데이터 저장
            if "accounts" not in user_data:
                return [types.TextContent(
                    type="text",
                    text="""# ❌ 계좌 데이터가 필요합니다

user_data.accounts 배열을 제공해주세요.

**입력 형식 예시**:
```json
{
  "action": "save_account_data",
  "user_data": {
    "accounts": [
      {
        "institution": "국민은행",
        "account_type": "입출금",
        "account_number": "123-456-789",
        "balance": 2500000
      }
    ]
  }
}
```
"""
                )]

            account_input = UserAccountInput(user_id=user_id, accounts=user_data["accounts"])
            await service.save_user_account_data(account_input)

            return [types.TextContent(
                type="text",
                text=f"""# ✅ 계좌 데이터 저장 완료

- 사용자 ID: {user_id}
- 저장된 계좌 건수: {len(user_data["accounts"])}개

다음 분석 시 이 데이터가 사용됩니다.

**다음 단계**: `run_credit_analysis` Tool로 신용 분석을 실행하세요.
"""
            )]

        else:
            return [types.TextContent(
                type="text",
                text=f"❌ 알 수 없는 액션: {action}\n지원 액션: collect, save_loan_data, save_card_data, save_account_data"
            )]

    except Exception as e:
        return [types.TextContent(
            type="text",
            text=f"""# ❌ 저장 실패

{str(e)}

데이터 형식을 확인하고 다시 시도해주세요.
"""
        )]
