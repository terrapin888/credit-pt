import sys
"""Credit.PT MCP 서버"""
import asyncio
from mcp.server.models import InitializationOptions
from mcp.server import NotificationOptions, Server
from mcp.server.stdio import stdio_server
from mcp import types

# MCP 서버 인스턴스 생성
server = Server("credit-pt-mcp")


@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """사용 가능한 MCP Tools 목록 반환"""
    return [
        # ========== 1. 인증 ==========
        types.Tool(
            name="auth_register",
            description="사용자 등록 (회원가입) - JWT 토큰 발급",
            inputSchema={
                "type": "object",
                "properties": {
                    "username": {"type": "string", "description": "사용자명 (로그인 ID, 최소 3자)"},
                    "password": {"type": "string", "description": "비밀번호 (최소 6자)"},
                    "email": {"type": "string", "description": "이메일 (선택사항)"}
                },
                "required": ["username", "password"]
            }
        ),
        types.Tool(
            name="auth_login",
            description="사용자 로그인 - JWT 토큰 발급",
            inputSchema={
                "type": "object",
                "properties": {
                    "username": {"type": "string", "description": "사용자명"},
                    "password": {"type": "string", "description": "비밀번호"}
                },
                "required": ["username", "password"]
            }
        ),
        # ========== 2. 데이터 수집 및 분석 ==========
        types.Tool(
            name="credit_score_manager",
            description="신용점수 조회 및 관리 (API 우선, 사용자 입력 fallback)",
            inputSchema={
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "사용자 ID"},
                    "action": {
                        "type": "string",
                        "description": "액션 타입",
                        "enum": ["get_score", "save_user_input"]
                    },
                    "force_user_input": {"type": "boolean", "description": "사용자 입력 강제"},
                    "credit_score": {"type": "integer", "description": "신용점수 (300-850)", "minimum": 300, "maximum": 850},
                    "credit_grade": {"type": "string", "description": "신용등급 (예: 6등급 또는 6)"},
                    "source_agency": {"type": "string", "description": "조회처 (NICE 또는 KCB, 대소문자 구분 없음)"},
                    "check_date": {"type": "string", "description": "확인일자 (YYYY-MM-DD)", "format": "date"},
                    "credit_history_age": {"type": "integer", "description": "신용거래기간 (개월 수, 예: 24 = 2년)", "minimum": 0},
                    "monthly_income": {"type": "integer", "description": "월 소득 (원, 예: 3500000 = 350만원)", "minimum": 0}
                },
                "required": ["user_id", "action"]
            }
        ),
        types.Tool(
            name="get_mydata_summary",
            description="마이데이터 조회/요약 및 수동 데이터 입력 - API 조회(collect) 또는 사용자 수동 입력 저장(save_xxx_data)",
            inputSchema={
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "사용자 ID"},
                    "action": {
                        "type": "string",
                        "description": "액션 타입: collect(API조회), save_loan_data(대출저장), save_card_data(카드저장), save_account_data(계좌저장)",
                        "enum": ["collect", "save_loan_data", "save_card_data", "save_account_data"],
                        "default": "collect"
                    },
                    "loan_info_consent": {"type": "boolean", "description": "대출정보 제공 동의 (collect시)"},
                    "card_info_consent": {"type": "boolean", "description": "카드정보 제공 동의 (collect시)"},
                    "account_info_consent": {"type": "boolean", "description": "계좌정보 제공 동의 (collect시)"},
                    "transaction_info_consent": {"type": "boolean", "description": "거래내역 제공 동의 (collect시)"},
                    "user_data": {
                        "type": "object",
                        "description": "수동 입력 데이터 (save_xxx_data 액션시 필수)",
                        "properties": {
                            "loans": {
                                "type": "array",
                                "description": "대출 정보 배열 (save_loan_data시)",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "institution": {"type": "string", "description": "금융기관명 (예: 신한은행, KB국민은행)"},
                                        "loan_type": {"type": "string", "description": "대출종류 (예: 신용대출, 주택담보대출, 자동차대출)"},
                                        "principal": {"type": "number", "description": "대출원금 (원)"},
                                        "balance": {"type": "number", "description": "대출잔액 (원, 없으면 principal과 동일)"},
                                        "interest_rate": {"type": "number", "description": "금리 (%, 예: 5.5)"},
                                        "monthly_payment": {"type": "number", "description": "월상환액 (원)"},
                                        "remaining_months": {"type": "integer", "description": "남은 개월수"},
                                        "overdue_count": {"type": "integer", "description": "연체횟수 (기본값: 0)", "default": 0}
                                    },
                                    "required": ["institution", "loan_type", "principal", "interest_rate"]
                                }
                            },
                            "cards": {
                                "type": "array",
                                "description": "카드 정보 배열 (save_card_data시)",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "institution": {"type": "string", "description": "카드사명 (예: 삼성카드, 신한카드)"},
                                        "card_name": {"type": "string", "description": "카드명 (예: taptap O)"},
                                        "card_type": {"type": "string", "description": "카드종류 (신용/체크)", "default": "신용"},
                                        "credit_limit": {"type": "number", "description": "카드한도 (원)"},
                                        "current_usage": {"type": "number", "description": "현재사용액 (원)"},
                                        "overdue_count": {"type": "integer", "description": "연체횟수 (기본값: 0)", "default": 0}
                                    },
                                    "required": ["institution", "credit_limit", "current_usage"]
                                }
                            },
                            "accounts": {
                                "type": "array",
                                "description": "계좌 정보 배열 (save_account_data시)",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "institution": {"type": "string", "description": "은행명"},
                                        "account_type": {"type": "string", "description": "계좌종류 (입출금/저축/예금)"},
                                        "balance": {"type": "number", "description": "잔액 (원)"}
                                    },
                                    "required": ["institution", "account_type", "balance"]
                                }
                            }
                        }
                    }
                },
                "required": ["user_id"]
            }
        ),
        types.Tool(
            name="run_credit_analysis",
            description="저장된 데이터 기반 종합 신용 분석 - DB 마이데이터로 분석 수행, 시나리오 비교, 지출 패턴 분석 포함",
            inputSchema={
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "사용자 ID"},
                    "analysis_scope": {
                        "type": "array",
                        "description": "분석 범위 (선택)",
                        "items": {"type": "string"},
                        "default": ["loan_status", "card_usage", "payment_history"]
                    },
                    "transaction_info_consent": {"type": "boolean", "description": "거래내역 제공 동의 (지출 패턴 분석용)"}
                },
                "required": ["user_id"]
            }
        ),
        # ========== 3. 신용회복 계획 및 관리 ==========
        types.Tool(
            name="credit_recovery_planner",
            description="신용 회복 계획 수립 - 단기/중기/장기 로드맵 및 우선순위별 실행 계획 제공",
            inputSchema={
                "type": "object",
                "properties": {
                    "token": {"type": "string", "description": "JWT 인증 토큰"},
                    "user_id": {"type": "string", "description": "사용자 ID (하위 호환성)"},
                    "loan_info_consent": {"type": "boolean", "description": "대출정보 제공 동의"},
                    "card_info_consent": {"type": "boolean", "description": "카드정보 제공 동의"},
                    "account_info_consent": {"type": "boolean", "description": "계좌정보 제공 동의"},
                    "transaction_info_consent": {"type": "boolean", "description": "거래내역 제공 동의"},
                    "target_score": {
                        "type": "integer",
                        "description": "목표 신용점수 (선택, 기본값: 현재 + 50점)",
                        "minimum": 300,
                        "maximum": 850
                    }
                },
                "required": []
            }
        ),
        types.Tool(
            name="action_progress_tracker",
            description="액션 플랜 진행 상황 추적 - 완료한 액션 표시 및 진행률 조회",
            inputSchema={
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "사용자 ID"},
                    "action": {
                        "type": "string",
                        "description": "액션 타입",
                        "enum": ["view", "complete", "list", "reset", "register"],
                        "default": "view"
                    },
                    "action_id": {"type": "string", "description": "완료할 액션 ID (action='complete'일 때 필요)"}
                },
                "required": ["user_id"]
            }
        ),
        # ========== 4. 외부 서비스 연계 ==========
        types.Tool(
            name="public_product_matcher",
            description="현재 신용상태 기반 공공데이터 금융상품 매칭",
            inputSchema={
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "사용자 ID"},
                    "current_credit_score": {"type": "integer", "description": "현재 신용점수", "minimum": 300, "maximum": 850},
                    "debt_ratio": {"type": "number", "description": "부채비율 (%)", "minimum": 0, "maximum": 100},
                    "data_source": {
                        "type": "string",
                        "description": "신용점수 데이터 출처",
                        "enum": ["nice_api", "kcb_api", "user_input_recent", "user_input_old", "estimated"]
                    },
                    "monthly_income": {"type": "integer", "description": "월 소득"},
                    "target_purpose": {"type": "string", "description": "목적"}
                },
                "required": ["user_id", "current_credit_score", "debt_ratio", "data_source"]
            }
        ),
        types.Tool(
            name="public_service_connector",
            description="공공 금융 서비스 연계 - 신용회복위원회, 금융복지상담센터 등 맞춤형 공공 지원 서비스 추천",
            inputSchema={
                "type": "object",
                "properties": {
                    "token": {"type": "string", "description": "JWT 인증 토큰"},
                    "user_id": {"type": "string", "description": "사용자 ID (하위 호환성)"},
                    "service_type": {
                        "type": "string",
                        "description": "서비스 유형",
                        "enum": ["all", "credit_recovery", "welfare", "inclusive_finance", "emergency"],
                        "default": "all"
                    }
                },
                "required": []
            }
        ),
    ]


@server.call_tool()
async def handle_call_tool(name: str, arguments: dict | None) -> list[types.TextContent]:
    """MCP Tool 호출 핸들러"""
    if arguments is None:
        arguments = {}

    try:
        # ========== 인증 Tools (P1.1) ==========
        if name == "auth_register":
            from ..tools.auth_register import auth_register
            return await auth_register(arguments)
        elif name == "auth_login":
            from ..tools.auth_login import auth_login
            return await auth_login(arguments)
        # ========== 신용정보 Tools ==========
        elif name == "credit_score_manager":
            from ..tools.credit_score_manager import credit_score_manager
            return await credit_score_manager(arguments)
        elif name == "public_product_matcher":
            from ..tools.public_product_matcher import public_product_matcher
            return await public_product_matcher(arguments)
        elif name == "get_mydata_summary":
            from ..tools.get_mydata_summary import get_mydata_summary
            # user_data는 이제 직접 객체로 전달됨
            return await get_mydata_summary(arguments)
        elif name == "run_credit_analysis":
            from ..tools.run_credit_analysis import run_credit_analysis
            return await run_credit_analysis(arguments)
        # ========== 신용회복과정 계획 및 관리 ==========
        elif name == "credit_recovery_planner":
            from ..tools.credit_recovery_planner import credit_recovery_planner
            # consent 객체 생성
            consent = {
                "loan_info_consent": arguments.get("loan_info_consent"),
                "card_info_consent": arguments.get("card_info_consent"),
                "account_info_consent": arguments.get("account_info_consent"),
                "transaction_info_consent": arguments.get("transaction_info_consent")
            }
            arguments["consent"] = consent
            return await credit_recovery_planner(arguments)
        elif name == "public_service_connector":
            from ..tools.public_service_connector import public_service_connector
            return await public_service_connector(arguments)
        elif name == "action_progress_tracker":
            from ..tools.action_progress_tracker import action_progress_tracker
            return await action_progress_tracker(arguments)
        else:
            return [types.TextContent(
                type="text",
                text=f"❌ 알 수 없는 도구: {name}"
            )]
    except Exception as e:
        import traceback
        return [types.TextContent(
            type="text",
            text=f"❌ 오류 발생: {str(e)}\n\n{traceback.format_exc()}"
        )]


async def main():
    """MCP 서버 메인 함수"""
    async with stdio_server() as (read_stream, write_stream):
        init_options = InitializationOptions(
            server_name="credit-pt-mcp",
            server_version="0.1.0",
            capabilities=server.get_capabilities(
                notification_options=NotificationOptions(),
                experimental_capabilities={}
            )
        )
        await server.run(
            read_stream,
            write_stream,
            init_options
        )


if __name__ == "__main__":
    asyncio.run(main())