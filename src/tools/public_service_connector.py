"""공공 금융 서비스 연계 MCP Tool (연계성 강화)"""
from mcp import types
from ..utils.auth_helpers import get_user_id_from_auth, AuthenticationError, create_auth_error_response
from ..services.credit_score_service import CreditScoreService
from ..utils.low_credit_guide import get_detailed_guide_for_low_credit


async def public_service_connector(arguments: dict) -> list[types.TextContent]:
    """
    공공 금융 서비스 연계 Tool 핸들러

    주요 기능:
    1. 신용점수 기반 맞춤형 공공 서비스 추천
    2. 저신용자 특별 케어 프로그램 안내
    3. 신용회복위원회, 금융복지상담센터 등 공공기관 연계
    4. 긴급 금융 지원 프로그램 정보 제공

    Args:
        arguments: Tool 호출 인자
            - token: JWT 인증 토큰 (권장) 또는
            - user_id: 사용자 ID (하위 호환성)
            - service_type: 서비스 유형 (선택, "all"|"credit_recovery"|"welfare"|"emergency")

    Returns:
        TextContent 리스트
    """
    # JWT 인증 처리
    try:
        user_id = await get_user_id_from_auth(arguments)
    except AuthenticationError as e:
        return create_auth_error_response(e)

    # 파라미터 추출
    service_type = arguments.get("service_type", "all")

    try:
        # 신용점수 조회 (맞춤형 추천을 위해)
        from ..models.credit_score import CreditScoreRequest
        credit_service = CreditScoreService()
        request = CreditScoreRequest(user_id=user_id, action="get_score")
        score_info = await credit_service.get_credit_score(request)

        # CreditScoreInfo 또는 UpdateRequest가 반환될 수 있음
        if hasattr(score_info, 'action') and score_info.action == "request_user_input":
            # 신용점수가 없는 경우 기본값 사용 (700점)
            credit_score = 700
        else:
            credit_score = score_info.credit_score.score

        # 신용점수에 따른 맞춤형 서비스 추천
        recommended_services = _recommend_services(credit_score, service_type)

        # 결과 포맷팅
        result_text = _format_services(credit_score, recommended_services, service_type)

        return [types.TextContent(type="text", text=result_text)]

    except Exception as e:
        return [types.TextContent(
            type="text",
            text=f"""# ❌ 오류 발생

{str(e)}

공공 서비스 정보를 불러오는데 실패했습니다.
잠시 후 다시 시도해주세요.

**디버깅 정보**:
- user_id: {user_id}
- service_type: {service_type}
"""
        )]


def _recommend_services(credit_score: int, service_type: str) -> dict:
    """신용점수 기반 맞춤형 서비스 추천"""

    # 기본 공공 서비스 정보
    services = {
        "credit_recovery": {
            "name": "신용회복위원회",
            "description": "채무조정, 신용회복 지원 전문 기관",
            "phone": "1600-5500",
            "website": "https://www.ccrs.or.kr",
            "services": [
                {
                    "name": "개인워크아웃",
                    "description": "채무자의 재산 범위 내에서 채무를 조정하여 신용회복을 지원",
                    "eligibility": "총 채무액 15억원 이하, 3개월 이상 연체자",
                    "benefit": "원금 감면 최대 50%, 이자 탕감, 상환 기간 최대 10년 연장"
                },
                {
                    "name": "프리워크아웃",
                    "description": "연체 전 채무조정으로 신용등급 하락 방지",
                    "eligibility": "총 채무액 15억원 이하, 연체 전 재무 어려움 예상자",
                    "benefit": "이자율 인하, 상환 기간 연장, 신용등급 보호"
                },
                {
                    "name": "개인회생",
                    "description": "법원의 결정으로 채무 감면 및 분할 상환",
                    "eligibility": "급여소득자, 총 채무액 무담보 5억/담보 10억 이하",
                    "benefit": "원금 감면 가능, 상환 기간 최대 5년"
                }
            ],
            "recommended_for_score": [0, 700]  # 0~700점 추천
        },
        "welfare": {
            "name": "금융복지상담센터",
            "description": "금융 취약계층 맞춤형 종합 상담 서비스",
            "phone": "1397",
            "website": "https://www.hopel.or.kr",
            "services": [
                {
                    "name": "금융복지상담",
                    "description": "채무, 신용, 재무 설계 등 종합 금융 상담",
                    "eligibility": "누구나 이용 가능 (무료)",
                    "benefit": "전문 상담사의 1:1 맞춤형 상담, 채무 해결 방안 제시"
                },
                {
                    "name": "긴급 생계비 대출",
                    "description": "저소득 가구 긴급 생계비 지원",
                    "eligibility": "기준 중위소득 65% 이하 가구",
                    "benefit": "최대 100만원, 금리 연 1.5%"
                },
                {
                    "name": "맞춤형 금융상품 연계",
                    "description": "신용등급별 최적 금융상품 추천 및 연계",
                    "eligibility": "상담 이용자 누구나",
                    "benefit": "개인 맞춤형 금융상품 정보 제공"
                }
            ],
            "recommended_for_score": [0, 750]  # 0~750점 추천
        },
        "inclusive_finance": {
            "name": "서민금융진흥원",
            "description": "서민, 취약계층 금융 지원 전문 기관",
            "phone": "1397",
            "website": "https://www.kinfa.or.kr",
            "services": [
                {
                    "name": "햇살론",
                    "description": "저신용자 중금리 대출 상품",
                    "eligibility": "신용점수 하위 20% 이하 또는 연소득 4,500만원 이하",
                    "benefit": "금리 연 10~20%, 최대 3,500만원"
                },
                {
                    "name": "미소금융",
                    "description": "저소득 서민, 영세 자영업자 창업/운영자금 지원",
                    "eligibility": "기준 중위소득 100% 이하, 신용등급 하위 20%",
                    "benefit": "금리 연 4.5%, 최대 7,000만원"
                },
                {
                    "name": "근로자 생활안정자금",
                    "description": "저소득 근로자 생활 안정 지원",
                    "eligibility": "연소득 3,500만원 이하 근로자",
                    "benefit": "금리 연 1.5%, 최대 1,000만원"
                }
            ],
            "recommended_for_score": [0, 650]  # 0~650점 추천
        },
        "emergency": {
            "name": "긴급 금융 지원",
            "description": "긴급한 재정 위기 상황 지원 프로그램",
            "phone": "129 (보건복지상담센터)",
            "website": "https://www.bokjiro.go.kr",
            "services": [
                {
                    "name": "긴급복지지원",
                    "description": "갑작스러운 위기 상황 생계비 지원",
                    "eligibility": "소득 기준 중위소득 75% 이하, 재산 1억 8,800만원 이하",
                    "benefit": "생계비 최대 143만원 (4인 가구 기준)"
                },
                {
                    "name": "소액생계비 대출",
                    "description": "긴급 생계비 즉시 대출",
                    "eligibility": "기준 중위소득 65% 이하",
                    "benefit": "최대 100만원, 금리 연 1.5%, 당일 지급 가능"
                },
                {
                    "name": "코로나19 피해 지원",
                    "description": "재난 상황 특별 금융 지원",
                    "eligibility": "재난 피해자 (소득 무관)",
                    "benefit": "이자 감면, 상환 유예 등"
                }
            ],
            "recommended_for_score": [0, 600]  # 0~600점 긴급 추천
        }
    }

    # 신용점수 기반 필터링
    recommended = {}
    for key, service in services.items():
        # service_type 필터링
        if service_type != "all" and key != service_type:
            continue

        # 신용점수 기반 추천 여부 판단
        min_score, max_score = service.get("recommended_for_score", [0, 1000])
        if min_score <= credit_score <= max_score:
            service["is_recommended"] = True
            service["recommendation_reason"] = _get_recommendation_reason(credit_score, key)
        else:
            service["is_recommended"] = False

        recommended[key] = service

    return recommended


def _get_recommendation_reason(credit_score: int, service_key: str) -> str:
    """신용점수별 추천 이유 생성"""
    if credit_score < 600:
        return "신용점수가 600점 미만으로, 긴급한 신용회복 지원이 필요합니다."
    elif credit_score < 650:
        return "저신용자 대상 금융 지원 프로그램을 이용하시면 금리 부담을 크게 줄일 수 있습니다."
    elif credit_score < 700:
        return "신용회복 프로그램을 통해 채무 조정 및 신용점수 개선이 가능합니다."
    elif credit_score < 750:
        return "금융복지 상담을 통해 맞춤형 재무 설계 및 상품 추천을 받을 수 있습니다."
    else:
        return "참고용 정보입니다. 필요 시 가족, 지인에게 공유해주세요."


def _format_services(credit_score: int, services: dict, service_type: str) -> str:
    """공공 서비스 정보를 사용자 친화적인 마크다운으로 포맷팅"""

    # 헤더
    result = f"""# 🏛️ 공공 금융 서비스 연계

## 📊 나의 신용 상태
- **현재 신용점수**: {credit_score}점
"""

    # 신용점수별 위험도 및 권장사항
    if credit_score < 600:
        risk_level = "🔴 긴급"
        recommendation = "즉시 전문가 상담을 받으시길 강력히 권장합니다."
    elif credit_score < 650:
        risk_level = "🟠 주의"
        recommendation = "신용회복 프로그램을 적극 검토해보세요."
    elif credit_score < 700:
        risk_level = "🟡 보통"
        recommendation = "금융복지 상담을 통해 개선 방안을 찾아보세요."
    else:
        risk_level = "🟢 양호"
        recommendation = "현재 상태를 유지하며, 필요 시 참고하세요."

    result += f"""- **위험도**: {risk_level}
- **권장사항**: {recommendation}

---

"""

    # 추천 서비스 섹션
    recommended_count = sum(1 for s in services.values() if s.get("is_recommended", False))

    if recommended_count > 0:
        result += f"""## 🎯 맞춤 추천 서비스 ({recommended_count}개)

귀하의 신용점수({credit_score}점)를 고려한 맞춤형 공공 서비스입니다.

"""

    # 각 서비스 상세 정보
    for key, service in services.items():
        is_recommended = service.get("is_recommended", False)

        # 추천 서비스는 상단에, 비추천은 하단에 배치
        if service_type == "all" and not is_recommended:
            continue  # all 모드에서는 추천 서비스만 표시

        icon = "⭐" if is_recommended else "ℹ️"

        result += f"""
### {icon} {service['name']}

**{service['description']}**

📞 **상담 전화**: {service['phone']}
🌐 **웹사이트**: {service['website']}

"""

        if is_recommended and service.get("recommendation_reason"):
            result += f"""💡 **추천 이유**: {service['recommendation_reason']}

"""

        # 세부 지원 프로그램
        result += f"""#### 📋 지원 프로그램

"""
        for program in service['services']:
            result += f"""
**{program['name']}**
- **설명**: {program['description']}
- **대상**: {program['eligibility']}
- **혜택**: {program['benefit']}

"""

        result += "---\n"

    # 비추천 서비스 정보 (service_type이 all일 경우 하단에 간략히)
    if service_type == "all":
        non_recommended = [s for s in services.values() if not s.get("is_recommended", False)]
        if non_recommended:
            result += f"""
## ℹ️ 기타 공공 서비스 정보

현재 신용점수에는 해당되지 않지만, 참고할 수 있는 서비스입니다.

"""
            for service in non_recommended:
                result += f"""- **{service['name']}**: {service['description']} (☎️ {service['phone']})
"""

    # 상담 신청 방법
    result += f"""

---

## 📞 상담 신청 방법

### 1. 전화 상담
"""

    for service in services.values():
        if service.get("is_recommended", False):
            result += f"- **{service['name']}**: {service['phone']}\n"

    result += """
### 2. 온라인 상담
각 기관 웹사이트에서 온라인 상담 신청이 가능합니다.

### 3. 방문 상담
전국 지점에서 대면 상담이 가능합니다. (예약 권장)

---

## ⚠️ 유의사항

1. **무료 상담**: 모든 공공 금융 서비스 상담은 무료입니다.
2. **개인정보 보호**: 정부 인증 기관이므로 안심하고 상담받을 수 있습니다.
3. **신속한 대응**: 긴급한 경우 즉시 상담을 신청하세요.
4. **사기 주의**: 공공기관을 사칭한 불법 대출 사기에 주의하세요.

---

## 💡 실행 가이드

"""

    # 상세 실행 가이드 호출
    result += f"""

{get_detailed_guide_for_low_credit(credit_score)}
"""

    # 다음 단계 안내
    result += f"""---

## 🚀 다음 단계

1. **우선순위 서비스 확인**: 위 추천 서비스 중 가장 시급한 것부터 상담하세요.
2. **Credit.PT 도구 활용**: 다른 MCP Tools로 신용 개선 계획을 수립하세요.
   - `run_credit_analysis`: 종합 신용 분석 및 시나리오 비교
   - `credit_recovery_planner`: 신용 회복 로드맵 수립
   - `action_progress_tracker`: 액션 진행 상황 추적
3. **정기 모니터링**: 월 1회 신용점수를 확인하며 진행 상황을 추적하세요.

---

**📌 참고**: 이 정보는 {credit_score}점 기준으로 생성되었습니다. 신용점수가 변경되면 다시 조회하여 최신 정보를 확인하세요.

**🔗 관련 공식 사이트**:
- 신용회복위원회: https://www.ccrs.or.kr
- 금융복지상담센터: https://www.hopel.or.kr
- 서민금융진흥원: https://www.kinfa.or.kr
- 복지로 (긴급지원): https://www.bokjiro.go.kr
"""

    return result
