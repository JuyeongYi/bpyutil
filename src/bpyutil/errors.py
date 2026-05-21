class BpyutilError(Exception):
    """bpyutil 모든 사용자 정의 예외의 베이스."""


class InputNotFoundError(BpyutilError):
    """입력 파일이 존재하지 않을 때."""


class UnsupportedFormatError(BpyutilError):
    """지원하지 않는 파일 포맷일 때."""
