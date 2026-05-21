from typing import ClassVar

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


class InputQueuePanel(QWidget):
    """파일 큐 — 여러 입력을 모아두고 순차 처리한다.

    각 서브커맨드 위젯이 자기 확장자에 맞춰 인스턴스 1개를 가진다.
    """

    def __init__(self, extensions: tuple[str, ...]):
        super().__init__()
        self._extensions = extensions
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._list = QListWidget()
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._list.setAcceptDrops(True)
        layout.addWidget(self._list, stretch=1)

        btn_row = QHBoxLayout()
        add_btn = QPushButton("추가…")
        add_btn.clicked.connect(self._add_files)
        remove_btn = QPushButton("선택 제거")
        remove_btn.clicked.connect(self._remove_selected)
        clear_btn = QPushButton("비우기")
        clear_btn.clicked.connect(self._list.clear)
        btn_row.addWidget(add_btn)
        btn_row.addWidget(remove_btn)
        btn_row.addWidget(clear_btn)
        layout.addLayout(btn_row)

    @property
    def filter_string(self) -> str:
        pats = " ".join(f"*{e}" for e in self._extensions)
        return f"Supported ({pats})"

    def _add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(self, "입력 파일 추가", "", self.filter_string)
        for p in paths:
            self._list.addItem(p)

    def _remove_selected(self) -> None:
        for item in self._list.selectedItems():
            self._list.takeItem(self._list.row(item))

    def paths(self) -> list[str]:
        return [self._list.item(i).text() for i in range(self._list.count())]

    def count(self) -> int:
        return self._list.count()

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802
        for url in event.mimeData().urls():
            p = url.toLocalFile()
            if p and p.lower().endswith(self._extensions):
                self._list.addItem(p)
        event.acceptProposedAction()


class CommandWidget(QWidget):
    """서브커맨드 UI 위젯의 베이스.

    각 서브커맨드 widget이 자체 입력 큐 + 옵션 UI를 가진다.
    MainWindow는 widget의 inputs()/suffix()/collect_args()를 읽어
    파일별로 subprocess를 spawn한다.
    """

    # 서브클래스가 클래스 변수로 정의
    default_suffix: ClassVar[str] = ""
    supported_extensions: ClassVar[tuple[str, ...]] = ()

    _log_requested = Signal(str)
    _progress_requested = Signal(float)
    _finished_requested = Signal(bool, str)

    def __init__(self):
        super().__init__()
        self._suffix_edit = QLineEdit(self.default_suffix)
        self._suffix_edit.setPlaceholderText("출력 파일 stem 접미사 (예: _packed)")
        self._queue = InputQueuePanel(self.supported_extensions)

        self._description_label = QLabel()
        self._description_label.setWordWrap(True)
        self._description_label.setSizePolicy(
            QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum
        )
        self._description_label.setStyleSheet("color: gray;")

        self._log_requested.connect(self._handle_log)
        self._progress_requested.connect(self._handle_progress)
        self._finished_requested.connect(self._handle_finished)

    def set_description(self, text: str) -> None:
        self._description_label.setText(text)

    def collect_args(self) -> dict:
        """input/output/suffix를 제외한 서브커맨드 옵션."""
        return {}

    # ---- main UI 호출 ----

    def suffix(self) -> str:
        return self._suffix_edit.text()

    def inputs(self) -> list[str]:
        return self._queue.paths()

    # ---- worker → 위젯 (thread-safe) ----

    def log(self, message: str) -> None:
        self._log_requested.emit(message)

    def set_progress(self, fraction: float) -> None:
        self._progress_requested.emit(fraction)

    def on_finished(self, success: bool, message: str) -> None:
        self._finished_requested.emit(success, message)

    def _handle_log(self, message: str) -> None:
        pass

    def _handle_progress(self, fraction: float) -> None:
        pass

    def _handle_finished(self, success: bool, message: str) -> None:
        pass
