"""신용점수 관련 데이터 모델"""
from datetime import datetime
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field, validator


class DataSource(str, Enum):
    """데이터 출처"""
    NICE_API = "nice_api"
    KCB_API = "kcb_api"
    USER_INPUT_RECENT = "user_input_recent"  # 3개월 이내
    USER_INPUT_OLD = "user_input_old"  # 3개월 이후
    ESTIMATED = "estimated"


class ReliabilityLevel(str, Enum):
    """신뢰도 등급"""
    VERY_HIGH = "매우높음"
    HIGH = "높음"
    MEDIUM = "보통"
    LOW = "낮음"


class CreditScore(BaseModel):
    """신용점수 기본 모델"""
    score: int = Field(..., ge=300, le=850, description="신용점수 (300-850)")
    grade: str = Field(..., description="신용등급 (1-10등급)")
    source: DataSource = Field(..., description="데이터 출처")
    check_date: datetime = Field(..., description="확인일자")
    credit_history_age: Optional[int] = Field(None, ge=0, description="신용거래기간 (개월 수)")
    monthly_income: Optional[int] = Field(None, ge=0, description="월 소득 (원)")

    @validator('grade')
    def validate_grade(cls, v):
        """신용등급 검증 (개선된 에러 메시지)"""
        import re
        # "6등급", "6급", "6" 등 다양한 형식 허용
        match = re.match(r'^(\d+)(등급|급)?$', v.strip())
        if not match:
            raise ValueError(
                f"❌ 등급 형식 오류: '{v}'\n"
                f"올바른 형식: '6등급' 또는 '6' (숫자만)\n"
                f"예시: 1등급, 6등급, 10등급"
            )

        grade_num = int(match.group(1))
        if grade_num < 1 or grade_num > 10:
            raise ValueError(
                f"❌ 등급 범위 오류: {grade_num}등급\n"
                f"신용등급은 1등급(최우수)부터 10등급(저신용)까지입니다.\n"
                f"입력값을 확인해주세요."
            )

        # 정규화: 항상 "숫자+등급" 형식으로 반환
        return f"{grade_num}등급"


class ReliabilityInfo(BaseModel):
    """신뢰도 정보"""
    level: ReliabilityLevel
    score: int = Field(..., ge=0, le=100, description="신뢰도 점수 (0-100)")
    description: str = Field(..., description="신뢰도 설명")

    @classmethod
    def from_data_source(cls, source: DataSource, check_date: datetime) -> "ReliabilityInfo":
        """데이터 출처로부터 신뢰도 정보 생성"""
        reliability_map = {
            DataSource.NICE_API: {
                "level": ReliabilityLevel.VERY_HIGH,
                "score": 95,
                "description": "🟢 NICE 실시간 연동 (신뢰도: 매우높음)"
            },
            DataSource.KCB_API: {
                "level": ReliabilityLevel.VERY_HIGH,
                "score": 95,
                "description": "🟢 KCB 실시간 연동 (신뢰도: 매우높음)"
            },
            DataSource.USER_INPUT_RECENT: {
                "level": ReliabilityLevel.HIGH,
                "score": 80,
                "description": "🟡 사용자 입력 - 최근 (신뢰도: 높음)"
            },
            DataSource.USER_INPUT_OLD: {
                "level": ReliabilityLevel.MEDIUM,
                "score": 60,
                "description": "🟠 사용자 입력 - 이전 (신뢰도: 보통)"
            },
            DataSource.ESTIMATED: {
                "level": ReliabilityLevel.LOW,
                "score": 40,
                "description": "🔴 추정 데이터 (신뢰도: 낮음)"
            }
        }

        # 사용자 입력의 경우 날짜에 따라 신뢰도 조정
        if source.value.startswith("user_input"):
            days_old = (datetime.now() - check_date).days
            if days_old <= 90:  # 3개월 이내
                return cls(**reliability_map[DataSource.USER_INPUT_RECENT])
            else:
                return cls(**reliability_map[DataSource.USER_INPUT_OLD])

        return cls(**reliability_map.get(source, reliability_map[DataSource.ESTIMATED]))


class CreditScoreInfo(BaseModel):
    """신용점수 상세 정보"""
    credit_score: CreditScore
    reliability: ReliabilityInfo
    update_required: bool = Field(..., description="업데이트 필요 여부")
    days_since_check: int = Field(..., description="확인 이후 경과일수")
    update_message: Optional[str] = Field(None, description="업데이트 안내 메시지")

    @classmethod
    def create(cls, credit_score: CreditScore) -> "CreditScoreInfo":
        """신용점수 정보 생성"""
        days_old = (datetime.now() - credit_score.check_date).days
        update_required = days_old > 90  # 3개월 이상 경과

        reliability = ReliabilityInfo.from_data_source(
            credit_score.source,
            credit_score.check_date
        )

        update_message = None
        if update_required:
            update_message = (
                f"⚠️ 마지막 신용점수 확인 후 {days_old}일 경과. "
                "최신 신용점수를 입력하시면 더욱 정확한 분석이 가능합니다."
            )

        return cls(
            credit_score=credit_score,
            reliability=reliability,
            update_required=update_required,
            days_since_check=days_old,
            update_message=update_message
        )


class CreditScoreInput(BaseModel):
    """사용자 신용점수 입력 모델"""
    user_id: str = Field(..., description="사용자 ID")
    score: int = Field(..., ge=300, le=850, description="신용점수 (300-850)")
    grade: str = Field(..., description="신용등급 (예: 6등급)")
    source_agency: str = Field(..., description="조회처 (NICE/KCB)")
    check_date: datetime = Field(..., description="확인일자")
    credit_history_age: Optional[int] = Field(None, ge=0, description="신용거래기간 (개월 수)")
    monthly_income: Optional[int] = Field(None, ge=0, description="월 소득 (원)")

    @validator('source_agency')
    def validate_source_agency(cls, v):
        """조회처 검증 (개선된 에러 메시지)"""
        v_upper = v.strip().upper()
        valid_agencies = ['NICE', 'KCB']

        if v_upper not in valid_agencies:
            raise ValueError(
                f"❌ 조회처 오류: '{v}'\n"
                f"허용된 조회처: NICE 또는 KCB\n\n"
                f"💳 신용점수 조회 방법:\n"
                f"- NICE: https://www.credit.co.kr (NICE지키미 앱)\n"
                f"- KCB: https://www.koreacb.com (올크레딧 앱)\n\n"
                f"대소문자 구분 없이 'NICE' 또는 'KCB'를 입력해주세요."
            )
        return v_upper

    def to_credit_score(self) -> CreditScore:
        """CreditScore 모델로 변환"""
        # 날짜에 따라 데이터 출처 결정
        days_old = (datetime.now() - self.check_date).days
        source = DataSource.USER_INPUT_RECENT if days_old <= 90 else DataSource.USER_INPUT_OLD

        return CreditScore(
            score=self.score,
            grade=self.grade,
            source=source,
            check_date=self.check_date,
            credit_history_age=self.credit_history_age,
            monthly_income=self.monthly_income
        )


class CreditScoreRequest(BaseModel):
    """신용점수 조회 요청"""
    user_id: str = Field(..., description="사용자 ID")
    force_user_input: bool = Field(False, description="사용자 입력 강제 사용")


class CreditScoreUpdateRequest(BaseModel):
    """신용점수 업데이트 요청"""
    action: str = Field("request_user_input", description="요청 액션")
    message: str = Field(..., description="사용자 안내 메시지")
    input_fields: dict = Field(..., description="입력 필드 정보")
    validation_note: str = Field(..., description="검증 안내")


class ActionProgressRequest(BaseModel):
    """액션 진행 상황 추적 요청"""
    user_id: str = Field(..., description="사용자 ID")
    action: str = Field(..., description="액션 타입: view(조회), complete(완료), list(목록), reset(초기화), register(등록)")
    action_id: Optional[str] = Field(None, description="완료할 액션 ID (action='complete'일 때 필요)")
    actions: Optional[list] = Field(None, description="등록할 액션 목록 (action='register'일 때 필요)")
