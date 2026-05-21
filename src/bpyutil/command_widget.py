from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLineEdit, QWidget


class CommandWidget(QWidget):
    """서브커맨드 UI 위젯의 베이스.

    각 서브커맨드 위젯은 자신만의 옵션 UI를 만들고, 출력 파일 stem에 붙일
    접미사 입력 (`_suffix_edit`)을 적당한 위치에 배치한다.

    MainWindow가 공통 입력/출력 경로를 관리하고, Run 시점에 위젯의
    `suffix()` + `collect_args()`로부터 args를 모아 subcommand를 실행한다.
    """

    _log_requested = Signal(str)
    _progress_requested = Signal(float)
    _finished_requested = Signal(bool, str)

    def __init__(self):
        super().__init__()
        self._suffix_edit = QLineEdit(self.default_suffix())
        self._suffix_edit.setPlaceholderText("출력 파일 stem 접미사 (예: _packed)")

        self._log_requested.connect(self._handle_log)
        self._progress_requested.connect(self._handle_progress)
        self._finished_requested.connect(self._handle_finished)

    # ---- 서브클래스가 override할 메타 ----

    @classmethod
    def default_suffix(cls) -> str:
        """출력 파일 stem에 붙일 기본 접미사."""
        return ""

    def collect_args(self) -> dict:
        """input/output/suffix를 제외한 서브커맨드 옵션만 dict로 반환."""
        return {}

    # ---- main UI가 호출 ----

    def suffix(self) -> str:
        return self._suffix_edit.text()

    # ---- worker가 호출 (thread-safe) ----

    def log(self, message: str) -> None:
        self._log_requested.emit(message)

    def set_progress(self, fraction: float) -> None:
        self._progress_requested.emit(fraction)

    def on_finished(self, success: bool, message: str) -> None:
        self._finished_requested.emit(success, message)

    # ---- 메인 스레드 슬롯 (override 가능) ----

    def _handle_log(self, message: str) -> None:
        pass

    def _handle_progress(self, fraction: float) -> None:
        pass

    def _handle_finished(self, success: bool, message: str) -> None:
        pass
