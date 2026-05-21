from PySide6.QtCore import Signal
from PySide6.QtWidgets import QWidget


class CommandWidget(QWidget):
    """서브커맨드 UI 위젯의 베이스.

    execute(args, ui_widget)는 워커 스레드에서 호출되기 때문에,
    여기서 노출하는 log/set_progress/on_finished는 직접 위젯을 만지지 않고
    내부 시그널을 emit한다. Qt가 QueuedConnection으로 메인 스레드 슬롯에
    안전하게 전달한다. 서브클래스는 _handle_* 슬롯을 override한다.
    """

    _log_requested = Signal(str)
    _progress_requested = Signal(float)
    _finished_requested = Signal(bool, str)

    def __init__(self):
        super().__init__()
        self._log_requested.connect(self._handle_log)
        self._progress_requested.connect(self._handle_progress)
        self._finished_requested.connect(self._handle_finished)

    # ---- 호출용 (worker 스레드에서 호출 OK) ----

    def log(self, message: str) -> None:
        self._log_requested.emit(message)

    def set_progress(self, fraction: float) -> None:
        self._progress_requested.emit(fraction)

    def on_finished(self, success: bool, message: str) -> None:
        self._finished_requested.emit(success, message)

    # ---- 슬롯 (메인 스레드, 서브클래스가 override) ----

    def _handle_log(self, message: str) -> None:
        pass

    def _handle_progress(self, fraction: float) -> None:
        pass

    def _handle_finished(self, success: bool, message: str) -> None:
        pass
