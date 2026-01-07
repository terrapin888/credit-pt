# Credit.PT MCP

**신용 취약 등급을 위한 신용 회복 AI Agent**

Credit-PT는 신용점수 회복을 위한 방법을 제시하고 관리해주는 MCP(Model Context Protocol) 서버입니다.
획일화되고 제한된 신용회복상담 서비스를, 보다 **개인화되고 자유로운 서비스**로 만들어 제공하는 것이 목표입니다.

> **KOSCOM AI Agent Challenge 2025** 최우수상 (2등) 수상작

---

## Tech Stack

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-FastMCP-blueviolet)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

![XGBoost](https://img.shields.io/badge/XGBoost-FF6600?logo=xgboost&logoColor=white)
![Scikit--learn](https://img.shields.io/badge/Scikit--learn-F7931E?logo=scikit-learn&logoColor=white)
![ChromaDB](https://img.shields.io/badge/ChromaDB-FF6F61)
![Sentence Transformers](https://img.shields.io/badge/SBERT-KR--SBERT-orange)

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![JWT](https://img.shields.io/badge/JWT-000000?logo=jsonwebtokens&logoColor=white)

![Ruff](https://img.shields.io/badge/Ruff-D7FF64?logo=ruff&logoColor=black)
![Mypy](https://img.shields.io/badge/Mypy-blue)
![Pytest](https://img.shields.io/badge/Pytest-0A9EDC?logo=pytest&logoColor=white)

---

## Why Credit-PT?

### 1. 개인 맞춤형 분석 부족
- 현재 토스, 기타 핀테크 기업에서 제공하는 기능은 **단순 알람 서비스 위주**
- 개인화된 신용회복을 위한 AI Agent 서비스는 **전무한 상황**
- 공공기관 신용 회복 상담 서비스는 **오프라인 상담 위주**로 시간적/공간적 제한

### 2. 신용 취약 등급을 위한 서비스 부재
- 코로나19 이후 소상공인, 자영업자의 신용등급 하락으로 **새로운 신용취약계층 형성**
- 기존 금융기관 서비스는 **우량 고객 중심**으로만 설계
- 신용 취약 계층에게 회복 방향을 제시하는 제도 및 서비스 부족

### 3. 신용 회복 절차의 복잡성
- 복잡한 금융제도 및 용어로 인해 **일반인이 이해하고 실행하기 어려움**
- 다양한 기관들이 산재되어 **어떤 기관에서 무엇을 해야 하는지 파악 어려움**

---

## Goal

| 목표 | 설명 |
|------|------|
| **개인화된 분석 제공** | 신용점수, 대출, 지출 패턴을 종합적으로 분석하여 개선 포인트 제공 |
| **공공 서비스 연계** | 민간/공공 기관의 금융상품 및 신용 회복 관련 서비스와 자동 연결 |
| **Agent 시스템 구축** | 단순 분석이 아닌, 언제 어디서나 접근 가능하고 신용 회복 Plan을 관리해줄 Agent |
| **신용 회복 Plan 제시** | 분석된 데이터를 바탕으로 단기/중기/장기에 맞는 개인화된 신용 회복 플랜 제시 |

---

## 4대 핵심 기능

### 1. 데이터 수집 및 분석
- 마이데이터 API와 사용자 입력을 활용해 신용점수, 대출, 카드, 지출 내역 수집
- 수집된 데이터를 통합하고, **경량화 ML 모델(XGBoost)**을 활용하여 신용 개선 가능성 분석
- **5개 시나리오** (연체 해소, 카드 사용률, 부채비율, 금리 인하, 종합개선) 중 Best 시나리오 선정

### 2. 신용 회복 과정 계획 및 관리
- **RAG 시스템**: 공공기관(신용회복위원회, 금융복지상담센터, 서민금융진흥원, 긴급금융지원)에서 수집한 20개 전략 DB
- 단기/중기/장기 로드맵 제시
- 진행상황 추적 및 **마일스톤(25/50/75/100%)** 달성 체크

### 3. 공공 서비스 연계
- **6,832개 공공 금융상품** 매칭 (오픈 API 활용)
- 신용점수별 적합한 공공기관 연결 및 가이드라인 안내
- 연락처, 신청방법, 필요 서류 목록 제공

### 4. 인증 및 보안
- **JWT 토큰** 기반 인증 (회원가입/로그인)
- **bcrypt** 암호화로 비밀번호 보호
- 개인 금융정보 암호화 저장 및 접근 권한 관리

---

## Architecture

```
User 요청 (자연어)
    ↓
MCP Tool Orchestration (LLM이 적절한 Tool 선택)
    ↓
데이터 조회 (API → DB → 사용자 입력 Fallback Chain)
    ↓
분석 및 신용회복 Plan 도출 (ML + RAG)
    ↓
신용 회복 과정 관리 (진행상황 추적, Plan 최적화)
```

---

## MCP Tools (9개)

### 인증 및 보안

| Tool | 설명 |
|------|------|
| `auth_register` | 신규 사용자 회원가입 (UUID + bcrypt + JWT 발급) |
| `auth_login` | 로그인 및 인증 토큰 발급 |

### 데이터 수집 및 분석

| Tool | 설명 |
|------|------|
| `credit_score_manager` | 신용점수 조회/저장 (API → DB → 사용자 입력 Fallback Chain) |
| `get_mydata_summary` | 대출, 카드, 계좌 정보 수집 및 요약 |
| `run_credit_analysis` | ML 기반 신용개선점수 계산 + Best 시나리오 선정 |

### 신용 회복 계획 및 관리

| Tool | 설명 |
|------|------|
| `credit_recovery_planner` | RAG 시스템 기반 단기/중기/장기 로드맵 추천 |
| `action_progress_tracker` | 진행상황 추적 + 마일스톤(25/50/75/100%) 달성 체크 |

### 공공 서비스 연계

| Tool | 설명 |
|------|------|
| `public_product_matcher` | 6,832개 공공 금융상품 매칭 + 승인 가능성 평가 |
| `public_service_connector` | 신용회복위원회, 서민금융진흥원 등 공공기관 연결 안내 |

---

## 기대 효과

| 효과 | 설명 |
|------|------|
| **개인화된 분석** | 마이데이터 기반 ML 분석으로 개인 최적화된 신용회복 Plan 수립 |
| **신용 회복 Plan 제시** | RAG 시스템을 통한 신뢰도 높은 단기/중기/장기 전략 |
| **Agent 시스템** | 시간적/공간적 제한 없이 신용점수를 관리해주는 서비스 |
| **공공 서비스 연계** | 복잡한 공공 서비스를 금융상품 추천으로 쉽게 해결 |
| **신용 회복 절차 간소화** | 어려운 금융 용어를 LLM이 쉽게 설명, 산재된 기관 접근을 한번에 해결 |
| **신용 취약자 지원** | 신용 등급 취약자의 정상 신용점수 회복 지원 |

---

## 향후 발전 방향

### 기술적 확장
- **마이데이터 및 NICE/KCB API 연동**: 실제 신용점수 자동 수집
- **신용평가 기준 정교화**: 더 세분화된 시나리오 반영
- **한국형 ML 모델 고도화**: 실제 국내 신용정보 데이터로 재학습
- **RAG 시스템 DB 다양화**: 금융위원회 "금융권 공동 AI 플랫폼" 연계
- **민간 금융 상품 연동**: 은행권 기업 협업을 통한 상품 추천 확대

### 사업화 방향
- **코스콤-신용정보원 MOU 활용**: SaaS 기반 AI 솔루션 제공
- 금융사, 핀테크 기업, 공공기관 등 다양한 벤더를 통한 서비스 확장

---

## 프로젝트 구조

```
credit-pt-mcp/
├── Dockerfile              # Docker 이미지 빌드 설정
├── docker-compose.yml      # 개발 환경 (PostgreSQL 포함)
├── requirements.txt        # Python 의존성
├── run_server.py           # MCP 서버 진입점
├── .env.example            # 환경변수 예시
│
├── src/                    # 소스코드
│   ├── core/               # MCP 서버 핵심
│   ├── tools/              # MCP 도구 (9개)
│   ├── services/           # 비즈니스 로직 (ML, RAG, Auth)
│   ├── models/             # Pydantic 데이터 모델
│   ├── clients/            # 외부 API 클라이언트
│   └── utils/              # 유틸리티
│
├── models/                 # ML 모델 파일
│   ├── credit_score_predictor.pkl    # XGBoost 모델
│   └── feature_names.pkl             # 피처 목록
│
├── rag/                    # RAG 시스템
│   ├── chroma_db/          # 벡터 DB (20개 전략)
│   ├── embedding_model/    # KR-SBERT 임베딩
│   └── rag_manager.py      # RAG 검색 관리
│
└── data/                   # 데이터
    └── public_financial_products.db  # 6,832개 금융상품
```

---

## 설치 및 실행

### 전제 조건

- Docker Desktop 설치 및 실행
- MCP 클라이언트 (Claude Desktop 권장)

### Quick Start

```bash
# 1. 프로젝트 클론
git clone https://github.com/terrapin888/credit-pt.git
cd credit-pt

# 2. Docker 이미지 빌드
docker build -t credit-pt-mcp .

# 3. MCP 클라이언트 설정 후 재시작
```

### Claude Desktop 설정 (Windows)

1. 설정 파일 열기: `%APPDATA%\Claude\claude_desktop_config.json`

2. 다음 내용 추가:

```json
{
  "mcpServers": {
    "credit-pt": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm",
        "-v", "C:\\Users\\YOUR_USER\\credit-pt-data:/app/data",
        "credit-pt-mcp"
      ]
    }
  }
}
```

3. `YOUR_USER`를 실제 사용자명으로 변경 후 Claude Desktop 재시작

### Claude Desktop 설정 (macOS/Linux)

```json
{
  "mcpServers": {
    "credit-pt": {
      "command": "docker",
      "args": [
        "run", "-i", "--rm",
        "-v", "$HOME/credit-pt-data:/app/data",
        "credit-pt-mcp"
      ]
    }
  }
}
```

---

## 사용 예시

```
사용자: 회원가입 해줘. 아이디는 demo_user, 비밀번호는 demo123
→ auth_register 호출

사용자: 내 신용점수는 650점이고 6등급이야. NICE에서 확인했어.
→ credit_score_manager 호출

사용자: 신한은행에서 신용대출 3천만원 받았고, 금리 5.5%야. 연체 1회 있어.
→ get_mydata_summary 호출

사용자: 내 신용 상태를 분석해줘
→ run_credit_analysis 호출 (ML 기반 Best 시나리오 선정)

사용자: 신용점수를 올리려면 어떻게 해야 해?
→ credit_recovery_planner 호출 (RAG 기반 단기/중기/장기 Plan)

사용자: 나에게 맞는 금융상품 추천해줘
→ public_product_matcher 호출

사용자: 공공 지원 서비스도 알려줘
→ public_service_connector 호출
```

---

## 환경 변수 설정

### 기본 설정

**환경변수 설정 불필요** - Docker 이미지에 기본값 포함:
- `USE_POSTGRES=false` (SQLite 사용)
- `JWT_SECRET_KEY` (개발용 기본값)

### 고급 설정 (.env)

```env
# 데이터베이스
USE_POSTGRES=true
POSTGRES_HOST=your-postgres-host
POSTGRES_PASSWORD=secure-password

# JWT 인증
JWT_SECRET_KEY=your-production-secret-key

# API 키 (선택)
NICE_API_KEY=your_nice_api_key
KCB_API_KEY=your_kcb_api_key
MYDATA_CLIENT_ID=your_mydata_client_id
```

> **참고**: API 키가 없어도 모든 기능 사용 가능합니다. (Fallback Chain: API → DB → 사용자 입력)

---

## 트러블슈팅

| 문제 | 해결방법 |
|------|----------|
| 이미지 빌드 실패 | `docker build --no-cache -t credit-pt-mcp .` |
| Claude Desktop 연결 오류 | `docker images`로 이미지 존재 확인 |
| "database is locked" | `docker ps -a`로 중복 컨테이너 확인 후 중지 |
| "사용자 입력 모드로 작동합니다" | 정상 작동 (API 키 없이 수동 입력 모드) |

---

**Credit.PT MCP** - 신용 취약 등급을 위한 AI 신용 회복 Agent

KOSCOM AI Agent Challenge 2025
