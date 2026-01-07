"""신용점수 입력 검증 강화"""
import sys
import re
from datetime import datetime
from pydantic import BaseModel, Field, validator
from .credit_score import CreditScore, DataSource


class CreditScoreInputEnhanced(BaseModel):
    """사용자 신용점수 입력 모델 (검증 강화)"""
    user_id: str = Field(..., description="사용자 ID")
    score: int = Field(..., ge=300, le=850, description="신용점수 (300-850)")
    grade: str = Field(..., description="신용등급 (예: 6등급)")
    source_agency: str = Field(..., description="조회처 (NICE/KCB)")
    check_date: datetime = Field(..., description="확인일자")

    @validator('score')
    def validate_score(cls, v):
        """신용점수 검증 (개선)"""
        if not isinstance(v, int):
            raise ValueError(
                f"신용점수는 정수여야 합니다. 입력값: {v} (타입: {type(v).__name__})\n"
                "올바른 예시: 650"
            )
        if v < 300:
            raise ValueError(
                f"신용점수가 너무 낮습니다: {v}\n"
                "신용점수는 300 이상이어야 합니다."
            )
        if v > 850:
            raise ValueError(
                f"신용점수가 범위를 초과했습니다: {v}\n"
                "신용점수는 850 이하여야 합니다."
            )
        return v

    @validator('grade')
    def validate_grade(cls, v):
        """신용등급 검증 (개선 - 정규화 지원)"""
        match = re.match(r'^(\d+)(등급|급)?$', v)
        if not match:
            raise ValueError(
                f"신용등급 형식이 올바르지 않습니다: {v}\n"
                "올바른 형식: '6등급', '6급', 또는 '6'"
            )
        grade_num = int(match.group(1))
        if grade_num < 1 or grade_num > 10:
            raise ValueError(
                f"신용등급이 범위를 벗어났습니다: {grade_num}\n"
                "신용등급은 1등급~10등급입니다."
            )
        return f"{grade_num}등급"

    @validator('source_agency')
    def validate_source_agency(cls, v):
        """조회처 검증 (한글 지원)"""
        if v in ['나이스', 'NICE', 'nice']:
            return 'NICE'
        elif v in ['코리아크레딧뷰로', 'KCB', 'kcb']:
            return 'KCB'
        else:
            raise ValueError(
                f"유효하지 않은 조회처: {v}\n"
                "조회처는 'NICE' 또는 'KCB'여야 합니다."
            )

    @validator('check_date')
    def validate_check_date(cls, v):
        """확인일자 검증 (미래/과거 체크)"""
        now = datetime.now()
        if v > now:
            raise ValueError(
                f"확인일자가 미래입니다: {v.strftime('%Y-%m-%d')}\n"
                f"오늘: {now.strftime('%Y-%m-%d')}"
            )
        days_old = (now - v).days
        if days_old > 365:
            raise ValueError(
                f"확인일자가 너무 오래되었습니다: {v.strftime('%Y-%m-%d')} ({days_old}일 전)"
            )
        return v

    def to_credit_score(self) -> CreditScore:
        """CreditScore 모델로 변환"""
        days_old = (datetime.now() - self.check_date).days
        source = DataSource.USER_INPUT_RECENT if days_old <= 90 else DataSource.USER_INPUT_OLD
        return CreditScore(
            score=self.score,
            grade=self.grade,
            source=source,
            check_date=self.check_date
        )
