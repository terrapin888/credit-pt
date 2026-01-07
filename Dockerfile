# Credit.PT MCP Docker Image
# GPU 지원 베이스 이미지 (CPU 환경에서도 작동)
FROM nvidia/cuda:11.8.0-base-ubuntu22.04

# 작업 디렉토리 설정
WORKDIR /app

# 시스템 패키지 업데이트 및 Python 설치
RUN apt-get update && apt-get install -y \
    python3.11 \
    python3-pip \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Python 의존성 파일 복사
COPY requirements.txt .

# pip 업그레이드
RUN python3.11 -m pip install --upgrade pip setuptools wheel

# 의존성 설치 (python3.11용)
RUN python3.11 -m pip install --no-cache-dir -r requirements.txt

# 애플리케이션 코드 복사
COPY src/ ./src/
COPY models/ ./models/
COPY rag/ ./rag/
COPY run_server.py .
COPY .env.example .env

# 데이터 디렉토리 생성
RUN mkdir -p /app/data && chmod 777 /app/data

# 환경 변수 설정
ENV PYTHONUNBUFFERED=1

# stdio 기반 MCP 서버 실행
CMD ["python3.11", "run_server.py"]
