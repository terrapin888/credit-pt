"""지출 카테고리 정의 (Phase 3: P2.1)"""
from enum import Enum
from typing import Dict, List


class SpendingCategory(str, Enum):
    """지출 카테고리"""
    FOOD = "식비"
    TRANSPORT = "교통비"
    SHOPPING = "쇼핑"
    MEDICAL = "의료"
    EDUCATION = "교육"
    HOUSING = "주거"
    CULTURE = "문화/여가"
    SUBSCRIPTION = "구독서비스"
    FINANCE = "금융/보험"
    LOAN_INTEREST = "대출이자"
    OVERDUE_FEE = "연체료"
    UTILITY = "공과금"
    COMMUNICATION = "통신비"
    OTHER = "기타"


# 카테고리별 키워드 매핑 (우선순위 순서)
CATEGORY_KEYWORDS: Dict[SpendingCategory, List[str]] = {
    # 금융 관련 (최우선 - 신용점수 영향)
    SpendingCategory.OVERDUE_FEE: [
        "연체", "지연배상금", "연체료", "연체이자", "지연손해금"
    ],

    SpendingCategory.LOAN_INTEREST: [
        "대출이자", "이자납입", "대출금이자", "신용대출", "마이너스통장",
        "카드론", "현금서비스이자"
    ],

    # 고정 지출
    SpendingCategory.HOUSING: [
        "월세", "관리비", "임대료", "부동산", "주택", "아파트", "오피스텔",
        "전세", "공인중개사"
    ],

    SpendingCategory.UTILITY: [
        "전기요금", "수도요금", "가스요금", "관리비", "공과금", "한국전력",
        "수도공사", "도시가스"
    ],

    SpendingCategory.COMMUNICATION: [
        "통신비", "휴대폰", "인터넷", "케이블", "유선전화", "sk텔레콤",
        "kt", "lg유플러스", "알뜰폰"
    ],

    SpendingCategory.FINANCE: [
        "보험료", "증권", "펀드", "주식", "금융", "은행", "카드대금",
        "삼성화재", "현대해상", "kb손해보험", "생명보험"
    ],

    # 식비
    SpendingCategory.FOOD: [
        # 카페/베이커리
        "스타벅스", "커피", "카페", "베이커리", "빵", "투썸", "이디야",
        "메가커피", "파리바게뜨", "뚜레쥬르",

        # 편의점
        "gs25", "cu", "세븐일레븐", "이마트24", "편의점", "미니스톱",

        # 패스트푸드
        "맥도날드", "버거킹", "롯데리아", "맘스터치", "kfc", "파파존스",
        "도미노피자", "피자헛", "버거", "피자",

        # 외식
        "식당", "음식점", "레스토랑", "치킨", "배달", "배민", "쿠팡이츠",
        "요기요", "BBQ", "bhc", "교촌", "네네", "백종원", "아웃백",

        # 식료품
        "마트", "슈퍼", "이마트", "롯데마트", "홈플러스", "코스트코",
        "식품", "과일", "야채", "정육점", "시장"
    ],

    # 교통
    SpendingCategory.TRANSPORT: [
        "교통", "버스", "지하철", "택시", "카카오T", "타다", "우버",
        "주유", "주차", "톨게이트", "고속도로", "sk에너지", "gs칼텍스",
        "현대오일뱅크", "s-oil", "LPG", "전철", "기차", "ktx", "코레일"
    ],

    # 쇼핑
    SpendingCategory.SHOPPING: [
        "쿠팡", "11번가", "g마켓", "옥션", "네이버쇼핑", "티몬", "위메프",
        "의류", "패션", "신발", "가방", "화장품", "올리브영", "다이소",
        "무신사", "에이블리", "지그재그", "백화점", "롯데", "현대",
        "신세계", "outlet", "아울렛"
    ],

    # 의료
    SpendingCategory.MEDICAL: [
        "병원", "약국", "의원", "한의원", "치과", "안과", "피부과",
        "정형외과", "내과", "산부인과", "소아과", "이비인후과",
        "약", "의료", "건강검진", "헬스케어"
    ],

    # 교육
    SpendingCategory.EDUCATION: [
        "학원", "교육", "학교", "대학", "유치원", "어린이집", "학비",
        "교재", "서점", "교보문고", "영풍문고", "예스24", "알라딘",
        "강의", "인강", "학습지", "과외", "토익", "토플"
    ],

    # 문화/여가
    SpendingCategory.CULTURE: [
        "영화", "CGV", "롯데시네마", "메가박스", "넷플릭스", "왓챠",
        "유튜브프리미엄", "멜론", "지니", "flo", "스포티파이",
        "헬스", "피트니스", "요가", "필라테스", "수영장", "골프",
        "노래방", "PC방", "게임", "스팀", "닌텐도", "플레이스테이션",
        "여행", "호텔", "에어비앤비", "펜션", "리조트", "놀이공원",
        "에버랜드", "롯데월드", "공연", "콘서트", "뮤지컬", "전시"
    ],

    # 구독 서비스
    SpendingCategory.SUBSCRIPTION: [
        "구독", "멤버십", "정기결제", "subscription", "월정액",
        "프리미엄", "플러스", "premium", "plus"
    ]
}


def get_category_display_name(category: SpendingCategory) -> str:
    """카테고리 표시명 반환"""
    return category.value


def get_all_categories() -> List[SpendingCategory]:
    """모든 카테고리 목록 반환"""
    return list(SpendingCategory)


def get_high_risk_categories() -> List[SpendingCategory]:
    """신용점수에 악영향을 주는 고위험 카테고리"""
    return [
        SpendingCategory.OVERDUE_FEE,
        SpendingCategory.LOAN_INTEREST
    ]


def get_fixed_expense_categories() -> List[SpendingCategory]:
    """고정 지출 카테고리"""
    return [
        SpendingCategory.HOUSING,
        SpendingCategory.UTILITY,
        SpendingCategory.COMMUNICATION,
        SpendingCategory.FINANCE
    ]


def get_variable_expense_categories() -> List[SpendingCategory]:
    """변동 지출 카테고리 (절약 가능)"""
    return [
        SpendingCategory.FOOD,
        SpendingCategory.TRANSPORT,
        SpendingCategory.SHOPPING,
        SpendingCategory.CULTURE,
        SpendingCategory.SUBSCRIPTION
    ]
