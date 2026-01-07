"""
RAG Manager - ChromaDB 기반 신용 회복 전략 검색

Credit.PT v0.7.0
"""

import chromadb
from sentence_transformers import SentenceTransformer
from pathlib import Path
import json
from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class RAGManager:
    """신용 회복 전략 RAG 검색 매니저"""

    def __init__(self, rag_dir: Optional[Path] = None):
        """
        Args:
            rag_dir: RAG 데이터 디렉토리 (기본값: 프로젝트 루트/rag/)
        """
        if rag_dir is None:
            # 현재 파일 기준으로 rag 디렉토리 찾기
            rag_dir = Path(__file__).parent

        self.rag_dir = Path(rag_dir)
        self.chroma_db_path = self.rag_dir / "chroma_db"
        self.embedding_model_path = self.rag_dir / "embedding_model"
        self.metadata_path = self.rag_dir / "metadata.json"

        # 초기화 상태
        self._initialized = False
        self.client = None
        self.collection = None
        self.model = None
        self.metadata = None

    def initialize(self):
        """RAG 시스템 초기화"""
        if self._initialized:
            return

        try:
            # 메타데이터 로드
            logger.info(f"메타데이터 로드: {self.metadata_path}")
            with open(self.metadata_path, 'r', encoding='utf-8') as f:
                self.metadata = json.load(f)

            # ChromaDB 로드
            logger.info(f"ChromaDB 로드: {self.chroma_db_path}")
            self.client = chromadb.PersistentClient(path=str(self.chroma_db_path))
            self.collection = self.client.get_collection(
                name=self.metadata['collection_name']
            )

            # SBERT 모델 로드 (로컬 없으면 HuggingFace에서 자동 다운로드)
            model_name = "snunlp/KR-SBERT-V40K-klueNLI-augSTS"
            if self.embedding_model_path.exists() and (self.embedding_model_path / "model.safetensors").exists():
                logger.info(f"SBERT 모델 로드 (로컬): {self.embedding_model_path}")
                self.model = SentenceTransformer(str(self.embedding_model_path))
            else:
                logger.info(f"SBERT 모델 다운로드 (HuggingFace): {model_name}")
                self.model = SentenceTransformer(model_name)

            self._initialized = True
            logger.info("✅ RAG 시스템 초기화 완료")
            logger.info(f"   - 전략 수: {self.metadata['total_strategies']}")
            logger.info(f"   - 임베딩 차원: {self.metadata['embedding_dimension']}")

        except Exception as e:
            logger.error(f"❌ RAG 초기화 실패: {e}")
            raise

    def search(
        self,
        query: str,
        n_results: int = 5,
        credit_score: Optional[int] = None,
        debt_ratio: Optional[float] = None,
        category_filter: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        신용 회복 전략 검색

        Args:
            query: 사용자 질의 (자연어)
            n_results: 반환할 결과 수 (기본값: 5)
            credit_score: 신용점수 (필터링용, 선택사항)
            debt_ratio: 부채비율 (필터링용, 선택사항)
            category_filter: 카테고리 필터 (선택사항)

        Returns:
            검색 결과 리스트 (유사도 높은 순)
        """
        if not self._initialized:
            self.initialize()

        try:
            # 쿼리 임베딩 생성
            query_embedding = self.model.encode(query).tolist()

            # 메타데이터 필터 구성
            where_filter = {}
            if category_filter:
                where_filter['category'] = category_filter

            # ChromaDB 검색
            results = self.collection.query(
                query_embeddings=[query_embedding],
                n_results=n_results,
                where=where_filter if where_filter else None
            )

            # 결과 포맷팅
            formatted_results = []
            for i, (doc_id, metadata, document, distance) in enumerate(zip(
                results['ids'][0],
                results['metadatas'][0],
                results['documents'][0],
                results['distances'][0]
            )):
                # 신용점수 필터링 (선택사항)
                if credit_score is not None:
                    score_range = metadata['credit_score_range']
                    min_score, max_score = map(int, score_range.split('-'))
                    if not (min_score <= credit_score <= max_score):
                        continue

                # 부채비율 필터링 (선택사항)
                if debt_ratio is not None:
                    ratio_range = metadata['debt_ratio_range']
                    min_ratio, max_ratio = map(float, ratio_range.split('-'))
                    if not (min_ratio <= debt_ratio <= max_ratio):
                        continue

                # related_strategies JSON 파싱
                related_strategies = json.loads(metadata['related_strategies'])

                formatted_results.append({
                    'id': doc_id,
                    'title': metadata['title'],
                    'category': metadata['category'],
                    'situation': metadata['situation'],
                    'strategy': document,
                    'credit_score_range': metadata['credit_score_range'],
                    'debt_ratio_range': metadata['debt_ratio_range'],
                    'success_criteria': metadata['success_criteria'],
                    'prerequisites': metadata['prerequisites'],
                    'related_strategies': related_strategies,
                    'similarity_score': 1 - distance,  # 유사도 점수 (0~1)
                    'rank': i + 1
                })

            logger.info(f"🔍 검색 완료: {len(formatted_results)}개 결과")
            return formatted_results

        except Exception as e:
            logger.error(f"❌ 검색 실패: {e}")
            return []

    def search_by_situation(
        self,
        credit_score: int,
        debt_ratio: float,
        has_overdue: bool = False,
        monthly_income: Optional[int] = None,
        n_results: int = 5
    ) -> List[Dict[str, Any]]:
        """
        사용자 상황 기반 전략 검색

        Args:
            credit_score: 신용점수
            debt_ratio: 부채비율
            has_overdue: 연체 여부
            monthly_income: 월 소득 (선택사항)
            n_results: 반환할 결과 수

        Returns:
            추천 전략 리스트
        """
        # 상황 기반 쿼리 생성
        query_parts = []

        if has_overdue:
            query_parts.append("연체금이 있습니다")

        if debt_ratio > 70:
            query_parts.append("부채비율이 높습니다")
        elif debt_ratio > 50:
            query_parts.append("부채가 많습니다")

        if credit_score < 500:
            query_parts.append("신용점수가 매우 낮습니다")
        elif credit_score < 650:
            query_parts.append("신용점수가 낮습니다")

        if monthly_income is not None and monthly_income < 2000000:
            query_parts.append("소득이 적습니다")

        query = ". ".join(query_parts) if query_parts else "신용 회복이 필요합니다"

        # 검색 수행
        return self.search(
            query=query,
            n_results=n_results,
            credit_score=credit_score,
            debt_ratio=debt_ratio
        )

    def get_strategy_by_id(self, strategy_id: str) -> Optional[Dict[str, Any]]:
        """
        전략 ID로 특정 전략 조회

        Args:
            strategy_id: 전략 ID (예: "strategy_001")

        Returns:
            전략 정보 또는 None
        """
        if not self._initialized:
            self.initialize()

        try:
            result = self.collection.get(ids=[strategy_id])

            if not result['ids']:
                return None

            metadata = result['metadatas'][0]
            document = result['documents'][0]

            return {
                'id': result['ids'][0],
                'title': metadata['title'],
                'category': metadata['category'],
                'situation': metadata['situation'],
                'strategy': document,
                'credit_score_range': metadata['credit_score_range'],
                'debt_ratio_range': metadata['debt_ratio_range'],
                'success_criteria': metadata['success_criteria'],
                'prerequisites': metadata['prerequisites'],
                'related_strategies': json.loads(metadata['related_strategies'])
            }

        except Exception as e:
            logger.error(f"❌ 전략 조회 실패 ({strategy_id}): {e}")
            return None

    def get_related_strategies(
        self,
        strategy_id: str,
        n_results: int = 3
    ) -> List[Dict[str, Any]]:
        """
        연관 전략 조회

        Args:
            strategy_id: 기준 전략 ID
            n_results: 반환할 연관 전략 수

        Returns:
            연관 전략 리스트
        """
        strategy = self.get_strategy_by_id(strategy_id)
        if not strategy:
            return []

        # 연관 전략 ID 목록
        related_ids = strategy['related_strategies'][:n_results]

        # 각 연관 전략 조회
        related_strategies = []
        for rel_id in related_ids:
            rel_strategy = self.get_strategy_by_id(rel_id)
            if rel_strategy:
                related_strategies.append(rel_strategy)

        return related_strategies


# 싱글톤 인스턴스
_rag_manager_instance = None


def get_rag_manager() -> RAGManager:
    """RAG Manager 싱글톤 인스턴스 반환"""
    global _rag_manager_instance

    if _rag_manager_instance is None:
        _rag_manager_instance = RAGManager()
        _rag_manager_instance.initialize()

    return _rag_manager_instance
