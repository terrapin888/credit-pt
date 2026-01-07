# Credit.PT MCP 개발 도구 Makefile

.PHONY: lint lint-fix format typecheck check all

# 린트 검사
lint:
	python -m ruff check src/

# 린트 자동 수정
lint-fix:
	python -m ruff check src/ --fix

# 코드 포맷팅
format:
	python -m ruff format src/

# 타입 체크
typecheck:
	python -m mypy src/

# 모든 검사 실행
check: lint typecheck

# 린트 + 포맷팅 + 타입체크 전체
all: format lint-fix typecheck

# 테스트 실행
test:
	python -m pytest tests/ -v

# 도움말
help:
	@echo "사용 가능한 명령어:"
	@echo "  make lint      - 린트 검사"
	@echo "  make lint-fix  - 린트 자동 수정"
	@echo "  make format    - 코드 포맷팅"
	@echo "  make typecheck - 타입 체크"
	@echo "  make check     - 린트 + 타입체크"
	@echo "  make all       - 포맷팅 + 린트수정 + 타입체크"
	@echo "  make test      - 테스트 실행"
