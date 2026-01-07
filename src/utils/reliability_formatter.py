"""신뢰도 정보 포맷팅 유틸리티"""
from ..models.credit_score import CreditScoreInfo
from typing import Optional


def format_reliability_section(credit_score_info: CreditScoreInfo) -> str:
    """
    신뢰도 정보 섹션 포맷팅 (공통)

    Args:
        credit_score_info: 신용점수 정보 (신뢰도 포함)

    Returns:
        포맷팅된 신뢰도 섹션 문자열
    """
    output = "## 🔍 데이터 신뢰도\n"
    output += f"- **신뢰도 등급**: {credit_score_info.reliability.level.value}\n"
    output += f"- **신뢰도 점수**: {credit_score_info.reliability.score}/100\n"
    output += f"- **설명**: {credit_score_info.reliability.description}\n"

    return output


def format_reliability_warning(credit_score_info: CreditScoreInfo) -> Optional[str]:
    """
    신뢰도 경고 메시지 생성

    Args:
        credit_score_info: 신용점수 정보

    Returns:
        경고 메시지 (업데이트 필요 시) 또는 None
    """
    if credit_score_info.update_required:
        return (
            f"\n## ⚠️ 데이터 신뢰도 경고\n\n"
            f"사용된 신용점수 데이터가 {credit_score_info.days_since_check}일 경과했습니다.\n"
            f"더 정확한 분석을 위해 최근 신용점수를 입력하는 것을 권장합니다.\n\n"
            f"**업데이트 방법**: `credit_score_manager` Tool의 `save_user_input` 액션 사용\n"
        )
    return None


def format_data_source_info(credit_score_info: CreditScoreInfo) -> str:
    """
    데이터 출처 정보 포맷팅

    Args:
        credit_score_info: 신용점수 정보

    Returns:
        포맷팅된 데이터 출처 정보
    """
    output = "\n## 📅 데이터 출처 정보\n"
    output += f"- **신용점수 출처**: {credit_score_info.credit_score.source.value}\n"
    output += f"- **확인일**: {credit_score_info.credit_score.check_date.strftime('%Y년 %m월 %d일')}\n"
    output += f"- **경과일수**: {credit_score_info.days_since_check}일\n"

    if credit_score_info.update_message:
        output += f"- **상태**: {credit_score_info.update_message}\n"

    return output


def format_data_sources_summary(
    credit_score_info: CreditScoreInfo,
    loan_count: int = 0,
    card_count: int = 0,
    account_count: int = 0,
    transaction_count: int = 0
) -> str:
    """
    전체 데이터 출처 요약

    Args:
        credit_score_info: 신용점수 정보
        loan_count: 대출 정보 건수
        card_count: 카드 정보 건수
        account_count: 계좌 정보 건수
        transaction_count: 거래내역 건수

    Returns:
        포맷팅된 데이터 출처 요약
    """
    output = "\n## 📊 사용된 데이터 출처\n"
    output += f"- **신용점수**: {credit_score_info.credit_score.source.value} "
    output += f"({credit_score_info.credit_score.check_date.strftime('%Y-%m-%d')})\n"

    if loan_count > 0:
        output += f"- **대출 정보**: {loan_count}건 (사용자 입력)\n"

    if card_count > 0:
        output += f"- **카드 정보**: {card_count}건 (사용자 입력)\n"

    if account_count > 0:
        output += f"- **계좌 정보**: {account_count}건 (사용자 입력)\n"

    if transaction_count > 0:
        output += f"- **거래내역**: {transaction_count}건 (사용자 입력)\n"

    return output
