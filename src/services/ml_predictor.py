"""ML 기반 신용점수 예측 서비스"""
import os
import pickle
import json
import numpy as np
import pandas as pd
from typing import Dict, List, Optional
from datetime import datetime


class MLCreditScorePredictor:
    """
    XGBoost 기반 신용점수 예측기

    - 입력: 마이데이터 수집 가능한 10개 feature
    - 출력: 1-1000점 (한국 NICE/KCB 기준)
    - 성능: MAE 15.74점, R² 0.8331
    """

    def __init__(self, model_dir: str = None):
        """
        Args:
            model_dir: 모델 파일이 있는 디렉토리 (기본값: project_root/models)
        """
        if model_dir is None:
            # 프로젝트 루트 기준 models 디렉토리
            project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
            model_dir = os.path.join(project_root, "models")

        self.model_dir = model_dir
        self.model = None
        self.feature_names = None
        self.metadata = None

        # 모델 로드
        self._load_model()

    def _load_model(self):
        """모델 및 메타데이터 로드"""
        try:
            # 1. XGBoost 모델 로드
            model_path = os.path.join(self.model_dir, "credit_score_predictor.pkl")
            with open(model_path, "rb") as f:
                self.model = pickle.load(f)

            # 2. Feature 이름 로드
            feature_path = os.path.join(self.model_dir, "feature_names.pkl")
            with open(feature_path, "rb") as f:
                self.feature_names = pickle.load(f)

            # 3. 메타데이터 로드
            metadata_path = os.path.join(self.model_dir, "model_metadata.json")
            with open(metadata_path, "r", encoding="utf-8") as f:
                self.metadata = json.load(f)

        except FileNotFoundError as e:
            raise FileNotFoundError(
                f"모델 파일을 찾을 수 없습니다: {e}\n"
                f"모델 디렉토리: {self.model_dir}"
            )
        except Exception as e:
            raise RuntimeError(f"모델 로드 실패: {e}")

    def predict(
        self,
        total_debt: float,
        monthly_payment: float,
        debt_ratio: float,
        avg_card_usage_rate: float,
        total_overdue_count: int,
        loan_count: int,
        card_count: int,
        max_loan_rate: float,
        type_of_loan: int,
        credit_history_age: int
    ) -> Dict:
        """
        신용점수 예측

        Args:
            total_debt: 총 부채 (원)
            monthly_payment: 월 상환액 (원)
            debt_ratio: 부채비율 (%)
            avg_card_usage_rate: 평균 카드 사용률 (%)
            total_overdue_count: 총 연체 횟수
            loan_count: 대출 건수
            card_count: 카드 건수
            max_loan_rate: 최대 대출 금리 (%)
            type_of_loan: 대출 종류 (factorized)
            credit_history_age: 신용거래 기간 (년)

        Returns:
            {
                'credit_score': 예측 신용점수 (1-1000),
                'credit_grade': 신용등급 (1-10등급),
                'confidence': 예측 신뢰도,
                'score_range': [최소, 최대] 범위,
                'feature_contributions': 각 feature의 기여도
            }
        """
        # 입력 데이터 생성
        input_data = pd.DataFrame([{
            'total_debt': total_debt,
            'monthly_payment': monthly_payment,
            'debt_ratio': debt_ratio,
            'avg_card_usage_rate': avg_card_usage_rate,
            'total_overdue_count': total_overdue_count,
            'loan_count': loan_count,
            'card_count': card_count,
            'max_loan_rate': max_loan_rate,
            'type_of_loan': type_of_loan,
            'credit_history_age': credit_history_age
        }])

        # Feature 순서 확인
        input_data = input_data[self.feature_names]

        # 예측
        raw_prediction = self.model.predict(input_data)[0]

        # 범위 제한 (1-1000)
        credit_score = int(np.clip(raw_prediction, 1, 1000))

        # 신용등급 계산 (NICE/KCB 기준)
        credit_grade = self._calculate_credit_grade(credit_score)

        # 예측 신뢰도 계산 (MAE 기반)
        mae = self.metadata['test_mae']
        confidence = max(0, min(100, 100 - (mae / 10)))  # MAE를 신뢰도로 변환

        # 예상 점수 범위 (±MAE)
        score_range = [
            max(1, int(credit_score - mae)),
            min(1000, int(credit_score + mae))
        ]

        # Feature 기여도 (Feature Importance)
        feature_contributions = self._get_feature_contributions(input_data)

        return {
            'credit_score': credit_score,
            'credit_grade': credit_grade,
            'confidence': round(confidence, 2),
            'score_range': score_range,
            'feature_contributions': feature_contributions,
            'predicted_at': datetime.now().isoformat()
        }

    def predict_from_mydata(self, mydata_summary: Dict) -> Dict:
        """
        마이데이터 요약 정보로부터 신용점수 예측

        Args:
            mydata_summary: {
                'loans': [LoanInfo, ...],
                'cards': [CardInfo, ...],
                'accounts': [AccountInfo, ...],
                'credit_history_years': int
            }

        Returns:
            예측 결과 dict
        """
        # 마이데이터에서 10개 feature 추출
        features = self._extract_features_from_mydata(mydata_summary)

        # 예측
        return self.predict(**features)

    def _extract_features_from_mydata(self, mydata_summary: Dict) -> Dict:
        """마이데이터 요약에서 10개 feature 추출"""
        loans = mydata_summary.get('loans', [])
        cards = mydata_summary.get('cards', [])
        accounts = mydata_summary.get('accounts', [])
        credit_history_years = mydata_summary.get('credit_history_years', 0)

        # 1. total_debt (총 부채)
        total_debt = sum([loan.get('balance', 0) for loan in loans])

        # 2. monthly_payment (월 상환액)
        monthly_payment = sum([loan.get('monthly_payment', 0) for loan in loans])

        # 3. debt_ratio (부채비율) - 임시로 계산 (월소득 대비 부채)
        monthly_income = mydata_summary.get('monthly_income', 3000000)  # 기본값
        debt_ratio = (total_debt / (monthly_income * 12)) * 100 if monthly_income > 0 else 0

        # 4. avg_card_usage_rate (평균 카드 사용률)
        if cards:
            usage_rates = [
                (card.get('current_usage', 0) / card.get('credit_limit', 1)) * 100
                for card in cards if card.get('credit_limit', 0) > 0
            ]
            avg_card_usage_rate = sum(usage_rates) / len(usage_rates) if usage_rates else 0
        else:
            avg_card_usage_rate = 0

        # 5. total_overdue_count (총 연체 횟수)
        total_overdue_count = (
            sum([loan.get('overdue_count', 0) for loan in loans]) +
            sum([card.get('overdue_count', 0) for card in cards])
        )

        # 6. loan_count (대출 건수)
        loan_count = len(loans)

        # 7. card_count (카드 건수)
        card_count = len(cards)

        # 8. max_loan_rate (최대 대출 금리)
        loan_rates = [loan.get('interest_rate', 0) for loan in loans]
        max_loan_rate = max(loan_rates) if loan_rates else 0

        # 9. type_of_loan (대출 종류) - 간단히 loan_count로 대체
        type_of_loan = min(loan_count, 5)  # 0-5 범위로 제한

        # 10. credit_history_age (신용거래 기간)
        credit_history_age = credit_history_years

        return {
            'total_debt': total_debt,
            'monthly_payment': monthly_payment,
            'debt_ratio': debt_ratio,
            'avg_card_usage_rate': avg_card_usage_rate,
            'total_overdue_count': total_overdue_count,
            'loan_count': loan_count,
            'card_count': card_count,
            'max_loan_rate': max_loan_rate,
            'type_of_loan': type_of_loan,
            'credit_history_age': credit_history_age
        }

    def predict_improvement_scenarios(self, mydata_summary: Dict) -> Dict:
        """
        개선 시나리오별 신용점수 예측 및 개선 가능성 분석

        Args:
            mydata_summary: 마이데이터 요약 정보

        Returns:
            {
                'current_score': 현재 신용점수,
                'max_improvement': 최대 개선 가능 점수,
                'improvement_percentage': 개선 가능성 (%),
                'scenarios': {시나리오명: {score_after, improvement, feasibility}},
                'recommended_action': 추천 개선 방안
            }
        """
        # 1. 현재 상태 feature 추출 및 예측
        current_features = self._extract_features_from_mydata(mydata_summary)
        current_prediction = self.predict(**current_features)
        current_score = current_prediction['credit_score']

        scenarios = {}

        # 2. 시나리오 1: 연체 해소
        if current_features['total_overdue_count'] > 0:
            scenario_features = current_features.copy()
            scenario_features['total_overdue_count'] = 0
            scenario_score = self.predict(**scenario_features)['credit_score']
            improvement = scenario_score - current_score

            scenarios['연체_해소'] = {
                'score_after': scenario_score,
                'improvement': improvement,
                'feasibility': 'high' if improvement > 0 else 'low',
                'description': f"모든 연체 해소 ({current_features['total_overdue_count']}회 → 0회)"
            }

        # 3. 시나리오 2: 카드 사용률 개선 (30% 이하로)
        if current_features['avg_card_usage_rate'] > 30:
            scenario_features = current_features.copy()
            scenario_features['avg_card_usage_rate'] = 30.0
            scenario_score = self.predict(**scenario_features)['credit_score']
            improvement = scenario_score - current_score

            scenarios['카드_개선'] = {
                'score_after': scenario_score,
                'improvement': improvement,
                'feasibility': 'medium' if improvement > 0 else 'low',
                'description': f"카드 사용률 낮춤 ({current_features['avg_card_usage_rate']:.1f}% → 30%)"
            }

        # 4. 시나리오 3: 부채비율 개선 (40% 이하로)
        if current_features['debt_ratio'] > 40:
            scenario_features = current_features.copy()
            # 부채비율을 40%로 낮추려면 부채를 줄여야 함
            reduction_ratio = 40 / current_features['debt_ratio']
            scenario_features['debt_ratio'] = 40.0
            scenario_features['total_debt'] = current_features['total_debt'] * reduction_ratio
            scenario_features['monthly_payment'] = current_features['monthly_payment'] * reduction_ratio
            scenario_score = self.predict(**scenario_features)['credit_score']
            improvement = scenario_score - current_score

            scenarios['부채_감축'] = {
                'score_after': scenario_score,
                'improvement': improvement,
                'feasibility': 'low',  # 부채 감축은 어려움
                'description': f"부채비율 개선 ({current_features['debt_ratio']:.1f}% → 40%)"
            }

        # 5. 시나리오 4: 대출 금리 인하 (대환대출, 현재 금리의 70%로)
        if current_features['max_loan_rate'] > 5:
            scenario_features = current_features.copy()
            scenario_features['max_loan_rate'] = current_features['max_loan_rate'] * 0.7
            scenario_score = self.predict(**scenario_features)['credit_score']
            improvement = scenario_score - current_score

            scenarios['금리_인하'] = {
                'score_after': scenario_score,
                'improvement': improvement,
                'feasibility': 'medium',
                'description': f"대환대출로 금리 인하 ({current_features['max_loan_rate']:.1f}% → {scenario_features['max_loan_rate']:.1f}%)"
            }

        # 6. 시나리오 5: 종합 개선 (모든 시나리오 적용)
        scenario_features = current_features.copy()
        scenario_features['total_overdue_count'] = 0
        scenario_features['avg_card_usage_rate'] = min(30.0, current_features['avg_card_usage_rate'])

        if current_features['debt_ratio'] > 40:
            reduction_ratio = 40 / current_features['debt_ratio']
            scenario_features['debt_ratio'] = 40.0
            scenario_features['total_debt'] = current_features['total_debt'] * reduction_ratio
            scenario_features['monthly_payment'] = current_features['monthly_payment'] * reduction_ratio

        if current_features['max_loan_rate'] > 5:
            scenario_features['max_loan_rate'] = current_features['max_loan_rate'] * 0.7

        scenario_score = self.predict(**scenario_features)['credit_score']
        improvement = scenario_score - current_score

        scenarios['종합_개선'] = {
            'score_after': scenario_score,
            'improvement': improvement,
            'feasibility': 'low',  # 모두 개선은 어려움
            'description': "모든 개선 방안 동시 적용"
        }

        # 7. 최대 개선 가능 점수 및 추천 액션 계산
        if scenarios:
            # feasibility가 high나 medium인 시나리오 중 improvement가 가장 큰 것
            feasible_scenarios = {
                name: data for name, data in scenarios.items()
                if data['feasibility'] in ['high', 'medium'] and data['improvement'] > 0
            }

            if feasible_scenarios:
                recommended = max(feasible_scenarios.items(), key=lambda x: x[1]['improvement'])
                recommended_action = recommended[0]
            else:
                recommended_action = None

            max_improvement = max([s['improvement'] for s in scenarios.values()])
            improvement_percentage = (max_improvement / current_score * 100) if current_score > 0 else 0
        else:
            max_improvement = 0
            improvement_percentage = 0
            recommended_action = None

        return {
            'current_score': current_score,
            'max_improvement': max_improvement,
            'improvement_percentage': round(improvement_percentage, 1),
            'scenarios': scenarios,
            'recommended_action': recommended_action,
            'current_features': current_features  # 디버깅용
        }

    def _calculate_credit_grade(self, score: int) -> int:
        """
        신용점수 → 신용등급 변환 (한국 기준)

        Args:
            score: 신용점수 (1-1000)

        Returns:
            신용등급 (1-10등급)
        """
        if score >= 901:
            return 1  # 최우수
        elif score >= 801:
            return 2  # 우수
        elif score >= 751:
            return 3  # 양호
        elif score >= 701:
            return 4
        elif score >= 651:
            return 5  # 보통
        elif score >= 601:
            return 6
        elif score >= 501:
            return 7  # 저신용
        elif score >= 401:
            return 8
        elif score >= 301:
            return 9
        else:
            return 10  # 매우 나쁨

    def _get_feature_contributions(self, input_data: pd.DataFrame) -> Dict[str, float]:
        """각 feature의 예측 기여도 (Feature Importance 기반)"""
        # XGBoost Feature Importance 가져오기
        importance_dict = self.model.get_booster().get_score(importance_type='gain')

        # Feature 이름 매핑
        feature_contributions = {}
        for i, feature_name in enumerate(self.feature_names):
            feature_key = f"f{i}"
            importance = importance_dict.get(feature_key, 0)
            feature_contributions[feature_name] = round(importance, 2)

        # 정규화 (전체 합 = 100)
        total = sum(feature_contributions.values())
        if total > 0:
            feature_contributions = {
                k: round((v / total) * 100, 2)
                for k, v in feature_contributions.items()
            }

        # 중요도 순으로 정렬
        feature_contributions = dict(
            sorted(feature_contributions.items(), key=lambda x: x[1], reverse=True)
        )

        return feature_contributions

    def get_model_info(self) -> Dict:
        """모델 정보 반환"""
        return {
            'model_type': 'XGBoost Regressor',
            'features': self.feature_names,
            'feature_count': len(self.feature_names),
            'target_range': self.metadata['target_range'],
            'performance': {
                'test_mae': self.metadata['test_mae'],
                'test_rmse': self.metadata['test_rmse'],
                'test_r2': self.metadata['test_r2'],
            },
            'trained_at': self.metadata.get('trained_at', 'unknown'),
            'training_samples': self.metadata.get('train_samples', 0)
        }


# ========== 편의 함수 ==========

def predict_credit_score(
    total_debt: float,
    monthly_payment: float,
    debt_ratio: float,
    avg_card_usage_rate: float,
    total_overdue_count: int,
    loan_count: int,
    card_count: int,
    max_loan_rate: float,
    type_of_loan: int = 0,
    credit_history_age: int = 0
) -> Dict:
    """
    간단한 신용점수 예측 함수

    Returns:
        예측 결과 dict
    """
    predictor = MLCreditScorePredictor()
    return predictor.predict(
        total_debt=total_debt,
        monthly_payment=monthly_payment,
        debt_ratio=debt_ratio,
        avg_card_usage_rate=avg_card_usage_rate,
        total_overdue_count=total_overdue_count,
        loan_count=loan_count,
        card_count=card_count,
        max_loan_rate=max_loan_rate,
        type_of_loan=type_of_loan,
        credit_history_age=credit_history_age
    )
