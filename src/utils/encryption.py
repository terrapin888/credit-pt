"""DB 필드 레벨 암호화 유틸리티 (P1.2)

기능:
- Fernet 대칭키 암호화/복호화
- 다중 버전 키 지원 (키 로테이션)
- 환경변수 기반 키 관리
"""

import os
import base64
from typing import Optional, Dict
from cryptography.fernet import Fernet, InvalidToken


# ============================================================================
# 키 관리
# ============================================================================

def load_encryption_keys() -> Dict[int, Fernet]:
    """환경변수에서 암호화 키 로드 (다중 버전 지원)

    환경변수 형식:
    - ENCRYPTION_KEY_V1: 버전 1 키 (현재 사용 중)
    - ENCRYPTION_KEY_V2: 버전 2 키 (키 로테이션 후)
    - ...

    Returns:
        Dict[int, Fernet]: {버전: Fernet 인스턴스} 딕셔너리
    """
    keys = {}

    # 버전 1부터 10까지 확인
    for version in range(1, 11):
        key_env_var = f"ENCRYPTION_KEY_V{version}"
        key_str = os.getenv(key_env_var)

        if key_str:
            try:
                # Base64 디코딩된 키로 Fernet 인스턴스 생성
                keys[version] = Fernet(key_str.encode())
            except Exception:
                pass

    # 키가 하나도 없으면 기본 키 생성 (개발용)
    if not keys:
        # 개발용 기본 키 (프로덕션에서는 절대 사용 금지!)
        default_key = Fernet.generate_key()
        keys[1] = Fernet(default_key)

    return keys


def get_current_key_version() -> int:
    """현재 사용 중인 키 버전 반환

    환경변수 CURRENT_ENCRYPTION_KEY_VERSION으로 지정
    기본값: 1

    Returns:
        int: 현재 키 버전
    """
    return int(os.getenv("CURRENT_ENCRYPTION_KEY_VERSION", "1"))


# 전역 키 딕셔너리 (모듈 로드 시 초기화)
ENCRYPTION_KEYS = load_encryption_keys()
CURRENT_KEY_VERSION = get_current_key_version()


# ============================================================================
# 암호화/복호화 함수
# ============================================================================

def encrypt_field(plaintext: str, key_version: Optional[int] = None) -> tuple[str, int]:
    """필드 값 암호화

    Args:
        plaintext: 암호화할 평문 데이터
        key_version: 사용할 키 버전 (None이면 현재 버전 사용)

    Returns:
        tuple[str, int]: (암호화된 데이터, 사용된 키 버전)
    """
    if not plaintext:
        return plaintext, key_version or CURRENT_KEY_VERSION

    # 키 버전 결정
    if key_version is None:
        key_version = CURRENT_KEY_VERSION

    # 해당 버전의 키 가져오기
    if key_version not in ENCRYPTION_KEYS:
        raise ValueError(f"Encryption key version {key_version} not found")

    fernet = ENCRYPTION_KEYS[key_version]

    # 암호화
    encrypted_bytes = fernet.encrypt(plaintext.encode('utf-8'))

    # Base64 문자열로 변환
    encrypted_str = encrypted_bytes.decode('utf-8')

    return encrypted_str, key_version


def decrypt_field(encrypted_text: str, key_version: int) -> Optional[str]:
    """필드 값 복호화

    Args:
        encrypted_text: 암호화된 데이터
        key_version: 암호화에 사용된 키 버전

    Returns:
        Optional[str]: 복호화된 평문 (실패 시 None)
    """
    if not encrypted_text:
        return encrypted_text

    # 해당 버전의 키 가져오기
    if key_version not in ENCRYPTION_KEYS:
        return None

    fernet = ENCRYPTION_KEYS[key_version]

    try:
        # 복호화
        decrypted_bytes = fernet.decrypt(encrypted_text.encode('utf-8'))
        return decrypted_bytes.decode('utf-8')

    except InvalidToken:
        return None

    except Exception:
        return None


# ============================================================================
# 키 생성 유틸리티 (관리용)
# ============================================================================

def generate_new_key() -> str:
    """새 암호화 키 생성

    Returns:
        str: Base64 인코딩된 새 키
    """
    key = Fernet.generate_key()
    return key.decode('utf-8')


# ============================================================================
# 테스트용 함수
# ============================================================================

if __name__ == "__main__":
    print("=== DB 암호화 유틸리티 테스트 ===\n")

    # 1. 키 로드 테스트
    print(f"로드된 키 버전: {list(ENCRYPTION_KEYS.keys())}")
    print(f"현재 키 버전: {CURRENT_KEY_VERSION}\n")

    # 2. 암호화 테스트
    test_data = "민감한 개인정보 테스트"
    print(f"원본 데이터: {test_data}")

    encrypted, version = encrypt_field(test_data)
    print(f"암호화 완료 (V{version}): {encrypted[:50]}...\n")

    # 3. 복호화 테스트
    decrypted = decrypt_field(encrypted, version)
    print(f"복호화 완료: {decrypted}")

    if test_data == decrypted:
        print("✓ 암호화/복호화 성공!\n")
    else:
        print("✗ 암호화/복호화 실패!\n")

    # 4. 새 키 생성 테스트
    new_key = generate_new_key()
    print(f"새 키 생성 샘플:\n{new_key}\n")
    print("이 키를 환경변수 ENCRYPTION_KEY_V2로 설정하세요.")
