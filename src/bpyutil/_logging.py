"""상세 로깅 + native crash(faulthandler) 셋업.

bpy/Qt가 native crash로 프로세스를 죽이면 Python 예외 핸들러가 안 잡힌다.
faulthandler로 C-level 스택 트레이스를 찍고, 모든 로그를 파일로 flush해서
크래시 직전까지의 흐름이 디스크에 남도록 한다.
"""

from __future__ import annotations

import faulthandler
import logging
import os
import sys
import tempfile
from pathlib import Path

_LOG_PATH: Path | None = None
_LOG_FILE_HANDLE = None


def get_log_path() -> Path:
    """이번 프로세스의 로그 파일 경로."""
    global _LOG_PATH
    if _LOG_PATH is None:
        log_dir = Path(tempfile.gettempdir()) / "bpyutil"
        log_dir.mkdir(parents=True, exist_ok=True)
        _LOG_PATH = log_dir / f"bpyutil-{os.getpid()}.log"
    return _LOG_PATH


def setup_logging(verbose: bool = False) -> Path:
    """logging + faulthandler 셋업. 호출 시 로그 파일 경로 반환.

    기본 출력 레벨은 INFO. `verbose=True`이면 DEBUG (트러블슈팅용).
    """
    global _LOG_FILE_HANDLE
    log_path = get_log_path()

    # 라인 단위 flush를 위해 buffering=1 (text 모드 line buffered)
    # faulthandler가 프로세스 lifetime 내내 들고 있어야 하므로 context manager 미사용
    _LOG_FILE_HANDLE = open(log_path, "w", encoding="utf-8", buffering=1)  # noqa: SIM115

    # faulthandler — SIGSEGV/SIGABRT 등 native crash 시 스택 덤프
    faulthandler.enable(file=_LOG_FILE_HANDLE, all_threads=True)

    # 표준 logging — stderr + file 둘 다
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s.%(msecs)03d [%(levelname)s] %(name)s: %(message)s"
    formatter = logging.Formatter(fmt, datefmt="%H:%M:%S")

    root = logging.getLogger()
    root.setLevel(level)
    # 기존 핸들러 제거 (중복 방지)
    for h in list(root.handlers):
        root.removeHandler(h)

    file_h = logging.FileHandler(log_path, mode="a", encoding="utf-8")
    file_h.setLevel(level)
    file_h.setFormatter(formatter)
    root.addHandler(file_h)

    stderr_h = logging.StreamHandler(sys.stderr)
    stderr_h.setLevel(level)
    stderr_h.setFormatter(formatter)
    root.addHandler(stderr_h)

    logging.getLogger("bpyutil").debug("logging initialized — log file: %s", log_path)
    logging.getLogger("bpyutil").debug(
        "python=%s executable=%s pid=%s",
        sys.version.replace("\n", " "),
        sys.executable,
        os.getpid(),
    )
    return log_path


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
