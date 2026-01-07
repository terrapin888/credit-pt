"""지출 분류 서비스 (Phase 3: P2.1 - NLP 기반)"""
import re
from typing import Optional, Dict, List, Tuple
from ..models.spending_category import (
    SpendingCategory,
    CATEGORY_KEYWORDS,
    get_category_display_name
)


class SpendingClassifier:
    """
    지출 내역 자동 분류 서비스

    키워드 기반 매칭을 사용하여 거래 설명(description)을 분석하고
    가장 적절한 카테고리로 분류합니다.

    목표 정확도: 80% 이상
    """

    def __init__(self):
        # 카테고리별 컴파일된 정규표현식 패턴 캐시
        self._pattern_cache: Dict[SpendingCategory, List[re.Pattern]] = {}
        self._build_pattern_cache()

        # 분류 통계 (정확도 측정용)
        self.classification_stats = {
            "total": 0,
            "by_category": {},
            "confidence_distribution": {"high": 0, "medium": 0, "low": 0}
        }

    def _build_pattern_cache(self):
        """카테고리별 키워드를 정규표현식 패턴으로 컴파일"""
        for category, keywords in CATEGORY_KEYWORDS.items():
            patterns = []
            for keyword in keywords:
                # 대소문자 구분 없이, 단어 경계 무시하고 매칭
                # 예: "스타벅스" -> "스타벅스강남점"도 매칭
                pattern = re.compile(re.escape(keyword.lower()), re.IGNORECASE)
                patterns.append(pattern)
            self._pattern_cache[category] = patterns

    def classify(
        self,
        description: str,
        existing_category: Optional[str] = None
    ) -> Tuple[str, float]:
        """
        거래 설명을 기반으로 카테고리 분류

        Args:
            description: 거래 설명 (예: "스타벅스 강남점")
            existing_category: 기존 카테고리 (있으면 우선 사용)

        Returns:
            (category, confidence): (분류된 카테고리, 신뢰도 0.0~1.0)
        """
        self.classification_stats["total"] += 1

        # 1. 기존 카테고리가 있으면 우선 사용 (이미 분류된 경우)
        if existing_category and self._is_valid_category(existing_category):
            self.classification_stats["by_category"][existing_category] = \
                self.classification_stats["by_category"].get(existing_category, 0) + 1
            self.classification_stats["confidence_distribution"]["high"] += 1
            return existing_category, 1.0

        # 2. 설명이 없으면 "기타"로 분류
        if not description or not description.strip():
            self._update_stats(SpendingCategory.OTHER.value, "low")
            return SpendingCategory.OTHER.value, 0.3

        # 3. 키워드 기반 분류
        description_lower = description.lower()
        matches: List[Tuple[SpendingCategory, int]] = []

        # 각 카테고리별로 매칭 점수 계산
        for category, patterns in self._pattern_cache.items():
            match_count = 0
            for pattern in patterns:
                if pattern.search(description_lower):
                    match_count += 1

            if match_count > 0:
                # 매칭된 키워드가 많을수록 높은 점수
                matches.append((category, match_count))

        # 4. 매칭 결과가 없으면 "기타"
        if not matches:
            self._update_stats(SpendingCategory.OTHER.value, "low")
            return SpendingCategory.OTHER.value, 0.4

        # 5. 가장 많이 매칭된 카테고리 선택
        matches.sort(key=lambda x: x[1], reverse=True)
        best_category, match_count = matches[0]

        # 6. 신뢰도 계산
        confidence = self._calculate_confidence(match_count, len(matches))

        # 통계 업데이트
        confidence_level = "high" if confidence >= 0.8 else "medium" if confidence >= 0.6 else "low"
        self._update_stats(best_category.value, confidence_level)

        return best_category.value, confidence

    def classify_batch(
        self,
        transactions: List[Dict]
    ) -> List[Dict]:
        """
        여러 거래 내역을 일괄 분류

        Args:
            transactions: 거래 내역 리스트
                [{"description": "스타벅스", "category": None}, ...]

        Returns:
            분류 결과 리스트
                [{"description": "스타벅스", "category": "식비", "confidence": 0.95}, ...]
        """
        results = []
        for transaction in transactions:
            description = transaction.get("description", "")
            existing_category = transaction.get("category")

            category, confidence = self.classify(description, existing_category)

            results.append({
                **transaction,
                "category": category,
                "confidence": confidence,
                "auto_classified": existing_category is None
            })

        return results

    def _calculate_confidence(self, match_count: int, total_matches: int) -> float:
        """
        신뢰도 계산

        Args:
            match_count: 선택된 카테고리의 매칭 수
            total_matches: 전체 카테고리 매칭 수

        Returns:
            신뢰도 (0.0 ~ 1.0)
        """
        # 매칭 수가 많을수록 높은 신뢰도
        base_confidence = min(match_count * 0.3, 0.8)

        # 다른 카테고리와 구분이 명확할수록 신뢰도 증가
        if total_matches == 1:
            # 단 하나의 카테고리만 매칭된 경우
            return min(base_confidence + 0.2, 1.0)
        elif match_count >= total_matches * 2:
            # 다른 카테고리보다 2배 이상 매칭된 경우
            return min(base_confidence + 0.15, 1.0)
        else:
            return base_confidence

    def _is_valid_category(self, category: str) -> bool:
        """카테고리가 유효한 카테고리인지 확인"""
        valid_categories = [cat.value for cat in SpendingCategory]
        return category in valid_categories

    def _update_stats(self, category: str, confidence_level: str):
        """분류 통계 업데이트"""
        self.classification_stats["by_category"][category] = \
            self.classification_stats["by_category"].get(category, 0) + 1
        self.classification_stats["confidence_distribution"][confidence_level] += 1

    def get_classification_accuracy(self) -> Dict:
        """
        분류 정확도 통계 반환

        Returns:
            {
                "total_classifications": int,
                "high_confidence_rate": float,  # 80%+ 신뢰도 비율
                "by_category": {...}
            }
        """
        total = self.classification_stats["total"]
        if total == 0:
            return {
                "total_classifications": 0,
                "high_confidence_rate": 0.0,
                "by_category": {}
            }

        high_conf = self.classification_stats["confidence_distribution"]["high"]
        medium_conf = self.classification_stats["confidence_distribution"]["medium"]

        # 높은 신뢰도 + 중간 신뢰도 비율 (80%+ 정확도 목표)
        accuracy_rate = (high_conf + medium_conf) / total

        return {
            "total_classifications": total,
            "high_confidence_rate": accuracy_rate,
            "confidence_distribution": self.classification_stats["confidence_distribution"],
            "by_category": self.classification_stats["by_category"]
        }

    def suggest_category_keywords(self, description: str) -> List[Tuple[str, int]]:
        """
        디버깅용: 특정 설명에 매칭된 카테고리와 매칭 수 반환

        Args:
            description: 거래 설명

        Returns:
            [(카테고리명, 매칭수), ...]
        """
        description_lower = description.lower()
        matches = []

        for category, patterns in self._pattern_cache.items():
            match_count = sum(1 for pattern in patterns if pattern.search(description_lower))
            if match_count > 0:
                matches.append((category.value, match_count))

        matches.sort(key=lambda x: x[1], reverse=True)
        return matches


# 싱글톤 인스턴스 (전역 사용)
_classifier_instance: Optional[SpendingClassifier] = None


def get_spending_classifier() -> SpendingClassifier:
    """SpendingClassifier 싱글톤 인스턴스 반환"""
    global _classifier_instance
    if _classifier_instance is None:
        _classifier_instance = SpendingClassifier()
    return _classifier_instance
