"""
액션 플랜 진행 추적 도구 (DB 기반 + 마일스톤 + 활동 패턴 분석)

사용자가 추천받은 액션 플랜의 진행 상황을 추적하고 관리합니다.
"""

from typing import Any, Dict, List, Optional
from datetime import datetime
from mcp import types

from ..services.user_data_db_service import UserDataDBService
from ..utils.auth_helpers import get_user_id_from_auth, AuthenticationError, create_auth_error_response


# 마일스톤 정의
MILESTONES = [25, 50, 75, 100]


async def action_progress_tracker(arguments: dict) -> list[types.TextContent]:
    """
    액션 플랜 진행 상황을 추적하고 관리합니다.

    Args:
        arguments: dict 형태의 인자
            - token: JWT 인증 토큰 (권장) 또는
            - user_id: 사용자 ID (하위 호환성)
            - action: 수행할 작업 ('view', 'complete', 'list', 'reset', 'register', 'pattern')
            - action_id: 완료할 액션 ID (action='complete'일 때 필요)
            - actions: 등록할 액션 목록 (action='register'일 때 필요)

    Returns:
        진행 상황 정보를 담은 TextContent 리스트
    """
    # JWT 인증 처리
    try:
        user_id = await get_user_id_from_auth(arguments)
    except AuthenticationError as e:
        return create_auth_error_response(e)

    action = arguments.get("action", "view")
    action_id = arguments.get("action_id")

    db_service = UserDataDBService()

    # 액션별 처리
    if action == "view":
        return _handle_view(db_service, user_id)
    elif action == "complete":
        return _handle_complete(db_service, user_id, action_id, arguments)
    elif action == "list":
        return _handle_list(db_service, user_id)
    elif action == "reset":
        return _handle_reset(db_service, user_id)
    elif action == "register":
        return _handle_register(db_service, user_id, arguments)
    elif action == "pattern":
        return _handle_pattern(db_service, user_id)
    else:
        return [types.TextContent(
            type="text",
            text=f"⚠️ 알 수 없는 액션: '{action}'. 'view', 'complete', 'list', 'reset', 'register', 'pattern' 중 하나를 사용하세요."
        )]


def _handle_view(db_service: UserDataDBService, user_id: str) -> list[types.TextContent]:
    """현재 진행 상황 확인"""
    plan_data = db_service.get_action_plan(user_id)

    if not plan_data:
        return [types.TextContent(
            type="text",
            text="""## 📊 액션 플랜 진행 상황

아직 등록된 액션 플랜이 없습니다.

**다음 단계:**
1. `run_credit_analysis` Tool로 신용 분석 실행
2. `credit_recovery_planner` Tool로 맞춤형 액션 플랜 받기
3. 플랜이 자동으로 이 도구에 등록됩니다!
"""
        )]

    total_actions = plan_data.get("total_actions", 0)
    completed_count = plan_data.get("completed_count", 0)
    current_milestone = plan_data.get("current_milestone", 0)

    if total_actions == 0:
        return [types.TextContent(type="text", text="등록된 액션이 없습니다.")]

    completion_rate = (completed_count / total_actions * 100)

    # 진행률 바 생성
    bar_length = 20
    filled = int(bar_length * completion_rate / 100)
    bar = "█" * filled + "░" * (bar_length - filled)

    # 다음 마일스톤 계산
    next_milestone = _get_next_milestone(completion_rate)

    result_text = f"""## 📊 액션 플랜 진행 상황

### 전체 진행률
{bar} **{completion_rate:.1f}%**

- ✅ 완료: {completed_count}개
- ⏳ 남은 액션: {total_actions - completed_count}개
- 📝 전체: {total_actions}개

### 🏆 마일스톤
- 현재 달성: {current_milestone}%
- 다음 목표: {next_milestone}%

---

### 💡 다음 추천 액션

"""

    # 다음 추천 액션 표시
    actions = plan_data.get("actions", [])
    completed_ids = plan_data.get("completed_action_ids", [])

    next_action = None
    for action_item in actions:
        if action_item["id"] not in completed_ids:
            next_action = action_item
            break

    if next_action:
        result_text += f"""**{next_action['title']}**
- 우선순위: {next_action.get('priority', '정보 없음')}
- 예상 소요기간: {next_action.get('estimated_time', '정보 없음')}
- 기대 효과: {next_action.get('expected_benefit', '정보 없음')}

액션 완료 후 `action='complete', action_id='{next_action['id']}'`로 표시하세요!
"""
    else:
        result_text += "\n🎉 **모든 액션을 완료했습니다!** 훌륭합니다!\n"

    # 재분석 권장 (50% 이상 달성 시)
    if completion_rate >= 50 and current_milestone < 100:
        result_text += f"""
---

### 🔄 재분석 권장

진행률이 {completion_rate:.0f}%에 도달했습니다!
신용점수 변화를 확인하고 계획을 업데이트하세요.

```
Tool: run_credit_analysis
```
"""

    if plan_data.get("updated_at"):
        result_text += f"\n*마지막 업데이트: {plan_data['updated_at']}*"

    return [types.TextContent(type="text", text=result_text)]


def _handle_complete(
    db_service: UserDataDBService,
    user_id: str,
    action_id: Optional[str],
    arguments: dict
) -> list[types.TextContent]:
    """액션 완료 표시"""
    if not action_id:
        return [types.TextContent(
            type="text",
            text="⚠️ action_id가 필요합니다. 완료할 액션의 ID를 지정해주세요."
        )]

    plan_data = db_service.get_action_plan(user_id)
    if not plan_data:
        return [types.TextContent(
            type="text",
            text="⚠️ 등록된 액션 플랜이 없습니다. 먼저 `credit_recovery_planner`를 실행하세요."
        )]

    completed_ids = plan_data.get("completed_action_ids", [])

    if action_id in completed_ids:
        return [types.TextContent(
            type="text",
            text=f"ℹ️ 액션 '{action_id}'은(는) 이미 완료된 액션입니다."
        )]

    # 완료할 액션 찾기
    actions = plan_data.get("actions", [])
    completed_action = None
    for action_item in actions:
        if action_item["id"] == action_id:
            completed_action = action_item
            break

    if not completed_action:
        return [types.TextContent(
            type="text",
            text=f"⚠️ 액션 ID '{action_id}'를 찾을 수 없습니다."
        )]

    # 완료 처리
    now = datetime.now()
    completed_ids.append(action_id)
    plan_data["completed_action_ids"] = completed_ids
    plan_data["completed_count"] = len(completed_ids)

    # 완료 이력 저장
    started_at = plan_data.get("started_at", now.isoformat())
    started_date = datetime.fromisoformat(started_at)
    actual_days = (now - started_date).days

    completion_data = {
        "action_id": action_id,
        "action_type": completed_action.get("category", ""),
        "action_title": completed_action.get("title", ""),
        "expected_days": _parse_expected_days(completed_action.get("estimated_time", "")),
        "actual_days": actual_days,
        "started_at": started_at,
        "completed_at": now.isoformat(),
        "difficulty_feedback": arguments.get("difficulty_feedback")
    }
    db_service.save_action_completion(user_id, completion_data)

    # 마일스톤 체크
    total_actions = plan_data.get("total_actions", 0)
    completion_rate = (len(completed_ids) / total_actions * 100) if total_actions > 0 else 0
    old_milestone = plan_data.get("current_milestone", 0)
    new_milestone = _get_achieved_milestone(completion_rate)

    milestone_message = ""
    if new_milestone > old_milestone:
        plan_data["current_milestone"] = new_milestone
        milestone_message = _generate_milestone_message(new_milestone, completion_rate)

    # 플랜 저장
    db_service.save_action_plan(user_id, plan_data)

    # 활동 패턴 업데이트
    _update_activity_pattern(db_service, user_id)

    # 결과 텍스트 생성
    result_text = f"""## ✅ 액션 완료!

**완료한 액션:** {completed_action['title']}

### 현재 진행 상황
- 완료: {len(completed_ids)}/{total_actions}개
- 진행률: {completion_rate:.1f}%

"""

    # 마일스톤 메시지 추가
    if milestone_message:
        result_text += milestone_message

    # 다음 액션 추천
    next_action = None
    for action_item in actions:
        if action_item["id"] not in completed_ids:
            next_action = action_item
            break

    if next_action:
        result_text += f"""
### 💡 다음 추천 액션

**{next_action['title']}**
- 우선순위: {next_action.get('priority', '정보 없음')}
- 예상 소요기간: {next_action.get('estimated_time', '정보 없음')}

계속 좋은 진전이 있네요! 화이팅! 💪
"""
    else:
        result_text += "\n🎉 **모든 액션을 완료했습니다!** 대단합니다! 🎊\n"
        result_text += "\n신용점수 변화를 확인하세요: `run_credit_analysis`\n"

    return [types.TextContent(type="text", text=result_text)]


def _handle_list(db_service: UserDataDBService, user_id: str) -> list[types.TextContent]:
    """모든 액션 목록 보기"""
    plan_data = db_service.get_action_plan(user_id)

    if not plan_data or not plan_data.get("actions"):
        return [types.TextContent(type="text", text="등록된 액션 플랜이 없습니다.")]

    actions = plan_data.get("actions", [])
    completed_ids = plan_data.get("completed_action_ids", [])

    result_text = "## 📋 전체 액션 플랜 목록\n\n"

    for action_item in actions:
        status = "✅" if action_item["id"] in completed_ids else "⏳"
        result_text += f"""
{status} **{action_item['title']}**
- ID: `{action_item['id']}`
- 우선순위: {action_item.get('priority', '정보 없음')}
- 카테고리: {action_item.get('category', '정보 없음')}
- 예상 효과: {action_item.get('expected_benefit', '정보 없음')}

"""

    return [types.TextContent(type="text", text=result_text)]


def _handle_reset(db_service: UserDataDBService, user_id: str) -> list[types.TextContent]:
    """진행 상황 초기화"""
    empty_plan = {
        "actions": [],
        "completed_action_ids": [],
        "total_actions": 0,
        "completed_count": 0,
        "current_milestone": 0,
        "started_at": datetime.now().isoformat()
    }
    db_service.save_action_plan(user_id, empty_plan)

    return [types.TextContent(type="text", text="✅ 진행 상황이 초기화되었습니다.")]


def _handle_register(
    db_service: UserDataDBService,
    user_id: str,
    arguments: dict
) -> list[types.TextContent]:
    """새 액션 플랜 등록"""
    actions = arguments.get('actions', [])

    plan_data = {
        "actions": actions,
        "completed_action_ids": [],
        "total_actions": len(actions),
        "completed_count": 0,
        "current_milestone": 0,
        "started_at": datetime.now().isoformat()
    }

    db_service.save_action_plan(user_id, plan_data)

    return [types.TextContent(
        type="text",
        text=f"✅ {len(actions)}개의 액션이 등록되었습니다.\n\n진행 상황 확인: `action='view'`"
    )]


def _handle_pattern(db_service: UserDataDBService, user_id: str) -> list[types.TextContent]:
    """활동 패턴 조회"""
    pattern_data = db_service.get_activity_pattern(user_id)

    if not pattern_data:
        return [types.TextContent(
            type="text",
            text="📊 아직 활동 패턴 데이터가 없습니다.\n\n액션을 완료하면 패턴이 분석됩니다."
        )]

    result_text = f"""## 📊 나의 활동 패턴 분석

### 전체 통계
- **평균 완료 소요일**: {pattern_data.get('avg_completion_days', 0):.1f}일
- **전체 완료율**: {pattern_data.get('completion_rate', 0) * 100:.1f}%
- **총 완료 액션 수**: {pattern_data.get('total_completed', 0)}개

### 잘하는 액션 유형
"""

    preferred_types = pattern_data.get('preferred_action_types', [])
    if preferred_types:
        for action_type in preferred_types[:3]:
            result_text += f"- ✅ {action_type}\n"
    else:
        result_text += "- 아직 데이터가 부족합니다\n"

    result_text += "\n### 개선이 필요한 액션 유형\n"
    delayed_types = pattern_data.get('delayed_action_types', [])
    if delayed_types:
        for action_type in delayed_types[:3]:
            result_text += f"- ⚠️ {action_type}\n"
    else:
        result_text += "- 아직 데이터가 부족합니다\n"

    result_text += f"\n*마지막 분석: {pattern_data.get('last_analyzed', '정보 없음')}*"

    return [types.TextContent(type="text", text=result_text)]


# ========== 헬퍼 함수들 ==========

def _get_next_milestone(completion_rate: float) -> int:
    """다음 마일스톤 계산"""
    for milestone in MILESTONES:
        if completion_rate < milestone:
            return milestone
    return 100


def _get_achieved_milestone(completion_rate: float) -> int:
    """달성한 마일스톤 계산"""
    achieved = 0
    for milestone in MILESTONES:
        if completion_rate >= milestone:
            achieved = milestone
    return achieved


def _generate_milestone_message(milestone: int, completion_rate: float) -> str:
    """마일스톤 달성 메시지 생성"""
    messages = {
        25: "🎯 **25% 달성!** 좋은 시작입니다! 꾸준히 진행하세요.",
        50: "🌟 **50% 달성!** 절반을 넘었습니다! 신용점수 재확인을 권장합니다.",
        75: "🔥 **75% 달성!** 거의 다 왔습니다! 조금만 더 힘내세요!",
        100: "🎉 **100% 완료!** 모든 액션을 완수했습니다! 대단합니다!"
    }

    message = messages.get(milestone, "")

    result = f"""
---

### 🏆 마일스톤 달성!

{message}

"""

    if milestone >= 50:
        result += """**권장 사항**: 신용점수 변화를 확인하세요.
```
Tool: run_credit_analysis
```
"""

    return result


def _parse_expected_days(time_str: str) -> Optional[int]:
    """예상 소요기간 문자열에서 일수 추출"""
    if not time_str:
        return None

    # "1개월", "2주", "14일" 등의 형식 파싱
    if "개월" in time_str:
        try:
            months = int(time_str.replace("개월", "").strip())
            return months * 30
        except ValueError:
            return None
    elif "주" in time_str:
        try:
            weeks = int(time_str.replace("주", "").strip())
            return weeks * 7
        except ValueError:
            return None
    elif "일" in time_str:
        try:
            return int(time_str.replace("일", "").strip())
        except ValueError:
            return None

    return None


def _update_activity_pattern(db_service: UserDataDBService, user_id: str) -> None:
    """활동 패턴 업데이트"""
    completions = db_service.get_action_completions(user_id)

    if not completions:
        return

    # 평균 완료 소요일 계산
    days_list = [c["actual_days"] for c in completions if c["actual_days"] is not None]
    avg_days = sum(days_list) / len(days_list) if days_list else 0

    # 액션 타입별 완료 수 계산
    type_counts: Dict[str, int] = {}
    type_delays: Dict[str, List[int]] = {}

    for c in completions:
        action_type = c.get("action_type", "기타")
        type_counts[action_type] = type_counts.get(action_type, 0) + 1

        expected = c.get("expected_days")
        actual = c.get("actual_days")
        if expected and actual:
            delay = actual - expected
            if action_type not in type_delays:
                type_delays[action_type] = []
            type_delays[action_type].append(delay)

    # 잘하는 유형 (완료 수 많은 순)
    sorted_types = sorted(type_counts.items(), key=lambda x: x[1], reverse=True)
    preferred_types = [t[0] for t in sorted_types[:3] if t[0]]

    # 지연되는 유형 (평균 지연일 큰 순)
    avg_delays = {}
    for action_type, delays in type_delays.items():
        avg_delays[action_type] = sum(delays) / len(delays)

    sorted_delays = sorted(avg_delays.items(), key=lambda x: x[1], reverse=True)
    delayed_types = [t[0] for t in sorted_delays[:3] if t[1] > 0]

    # 전체 완료율 (플랜 기준)
    plan_data = db_service.get_action_plan(user_id)
    total_actions = plan_data.get("total_actions", 0) if plan_data else 0
    completion_rate = len(completions) / total_actions if total_actions > 0 else 0

    pattern_data = {
        "avg_completion_days": avg_days,
        "total_completed": len(completions),
        "completion_rate": completion_rate,
        "preferred_action_types": preferred_types,
        "delayed_action_types": delayed_types,
        "type_counts": type_counts
    }

    db_service.save_activity_pattern(user_id, pattern_data)
