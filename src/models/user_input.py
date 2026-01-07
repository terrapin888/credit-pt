"""사용자 입력 가이드 모델"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict


class InputFieldGuide(BaseModel):
    """입력 필드 가이드 정보"""
    field_name: str = Field(..., description="필드 이름")
    label: str = Field(..., description="사용자에게 표시될 레이블")
    description: str = Field(..., description="필드 설명")
    example: str = Field(..., description="입력 예시")
    validation_rules: List[str] = Field(default_factory=list, description="검증 규칙")
    help_url: Optional[str] = Field(None, description="도움말 URL")


class UserInputRequest(BaseModel):
    """사용자 입력 요청 (개선 버전)"""
    title: str = Field(..., description="입력 요청 제목")
    message: str = Field(..., description="안내 메시지")
    fields: List[InputFieldGuide] = Field(..., description="입력 필드 가이드")
    tips: List[str] = Field(default_factory=list, description="입력 팁")
    help_links: Dict[str, str] = Field(default_factory=dict, description="도움말 링크")
