import contextlib
import logging
import os
import subprocess
import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QDockWidget,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from bpyutil._logging import get_log_path, get_logger
from bpyutil.command_widget import CommandWidget
from bpyutil.subcommand import Subcommand

_log = get_logger("bpyutil.gui")


# ----------------------------------------------------------------------------
# 로그 도크 (logging → Qt 시그널 → QPlainTextEdit)
# ----------------------------------------------------------------------------


class _QtLogSink(QObject):
    line = Signal(str)


class _QtLogHandler(logging.Handler):
    def __init__(self, sink: _QtLogSink):
        super().__init__()
        self._sink = sink

    def emit(self, record: logging.LogRecord) -> None:
        try:
            msg = self.format(record)
        except Exception:
            msg = record.getMessage()
        self._sink.line.emit(msg)


def _attach_log_dock(window: QMainWindow) -> QPlainTextEdit:
    view = QPlainTextEdit()
    view.setReadOnly(True)
    view.setMaximumBlockCount(5000)
    mono = QFont("Consolas")
    mono.setStyleHint(QFont.StyleHint.Monospace)
    view.setFont(mono)

    dock = QDockWidget("로그", window)
    bottom = Qt.DockWidgetArea.BottomDockWidgetArea
    top = Qt.DockWidgetArea.TopDockWidgetArea
    dock.setAllowedAreas(bottom | top)
    dock.setWidget(view)
    window.addDockWidget(bottom, dock)

    sink = _QtLogSink(window)
    sink.line.connect(view.appendPlainText)

    handler = _QtLogHandler(sink)
    handler.setLevel(logging.INFO)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s.%(msecs)03d [%(levelname)s] %(name)s: %(message)s", datefmt="%H:%M:%S"
        )
    )
    logging.getLogger().addHandler(handler)
    return view


# ----------------------------------------------------------------------------
# subprocess 워커
# ----------------------------------------------------------------------------


class _Worker(QObject):
    """bpyutil CLI를 subprocess로 실행. 매 실행마다 새 프로세스라 bpy 격리."""

    output = Signal(str)
    finished = Signal(bool, str)

    def __init__(self, argv: list[str], label: str = ""):
        super().__init__()
        self._argv = argv
        self._label = label

    def run(self) -> None:
        _log.debug("[worker:%s] subprocess 시작: %r", self._label, self._argv)
        creationflags = 0
        if os.name == "nt":
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            proc = subprocess.Popen(
                self._argv,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                creationflags=creationflags,
            )
        except OSError as exc:
            _log.exception("[worker:%s] subprocess 생성 실패", self._label)
            self.finished.emit(False, f"subprocess 생성 실패: {exc}")
            return

        assert proc.stdout is not None
        for raw in proc.stdout:
            line = raw.rstrip("\r\n")
            _log.debug("[child:%s] %s", self._label, line)
            self.output.emit(line)
        rc = proc.wait()
        _log.debug("[worker:%s] subprocess 종료 rc=%s", self._label, rc)
        if rc == 0:
            self.finished.emit(True, "완료")
        else:
            self.finished.emit(False, f"exit code {rc}")


# ----------------------------------------------------------------------------
# 메인 윈도우
# ----------------------------------------------------------------------------


class _InputQueuePanel(QWidget):
    """파일 큐 — 여러 입력 파일을 모아두고 순차 처리한다."""

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._list = QListWidget()
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self._list.setAcceptDrops(True)
        layout.addWidget(self._list)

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
        btn_row.addStretch(1)
        layout.addLayout(btn_row)

    def _add_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self, "입력 파일 추가", "", "Mesh files (*.fbx *.obj)"
        )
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
            if p:
                self._list.addItem(p)
        event.acceptProposedAction()


class MainWindow(QMainWindow):
    def __init__(self, registry: dict[str, type[Subcommand]]):
        super().__init__()
        _log.debug("MainWindow.__init__ 시작 — registry=%s", list(registry.keys()))
        self.setWindowTitle("bpyutil")
        self.resize(1100, 700)
        self._registry = registry
        self._widgets: dict[str, CommandWidget] = {}
        self._thread: QThread | None = None
        self._worker: _Worker | None = None
        self._pending: list[tuple[type[Subcommand], list[str]]] = []
        self._batch_total = 0

        # ── 공통 입력/출력 패널 ─────────────────────────────────
        io_panel = QWidget()
        io_layout = QFormLayout(io_panel)

        self._queue = _InputQueuePanel()
        io_layout.addRow("입력 큐:", self._queue)

        # 출력 override: 체크박스 + 경로
        self._output_override = QCheckBox("출력 경로 직접 지정 (단일 입력만)")
        self._output_override.toggled.connect(self._on_output_override_toggled)
        io_layout.addRow("", self._output_override)

        self._output_edit = QLineEdit()
        self._output_edit.setEnabled(False)
        output_btn = QPushButton("…")
        output_btn.setEnabled(False)
        output_btn.clicked.connect(self._pick_output)
        self._output_browse_btn = output_btn
        output_row = QHBoxLayout()
        output_row.addWidget(self._output_edit)
        output_row.addWidget(output_btn)
        output_wrap = QWidget()
        output_wrap.setLayout(output_row)
        io_layout.addRow("출력 경로:", output_wrap)

        # ── 좌측: 서브커맨드 목록 ────────────────────────────────
        self._list = QListWidget()
        self._list.setMaximumWidth(220)

        # ── 우측: 선택된 서브커맨드 위젯 ────────────────────────
        self._stack = QStackedWidget()

        for name, cls in registry.items():
            item = QListWidgetItem(name)
            item.setToolTip(cls.help_text())
            self._list.addItem(item)
            widget = cls.ui_widget_class()()
            self._widgets[name] = widget
            self._stack.addWidget(widget)

        self._list.currentRowChanged.connect(self._stack.setCurrentIndex)
        if self._list.count() > 0:
            self._list.setCurrentRow(0)

        # 명령부 = 목록 + 위젯 옵션
        cmd_split = QSplitter(Qt.Orientation.Horizontal)
        cmd_split.addWidget(self._list)
        cmd_split.addWidget(self._stack)
        cmd_split.setStretchFactor(1, 1)

        # ── Run 버튼 ─────────────────────────────────────────
        self._run_btn = QPushButton("Run")
        self._run_btn.clicked.connect(self._on_run_clicked)

        # ── 전체 레이아웃 ────────────────────────────────────
        central = QWidget()
        v = QVBoxLayout(central)
        v.addWidget(io_panel)
        v.addWidget(cmd_split, stretch=1)
        v.addWidget(self._run_btn)

        self.setCentralWidget(central)
        _log.debug("MainWindow.__init__ 완료")

    # ---------- UI 동작 ----------

    def _on_output_override_toggled(self, checked: bool) -> None:
        self._output_edit.setEnabled(checked)
        self._output_browse_btn.setEnabled(checked)

    def _pick_output(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "출력 파일 선택", "", "Mesh files (*.fbx *.obj)"
        )
        if path:
            self._output_edit.setText(path)

    def _current_widget(self) -> CommandWidget | None:
        idx = self._list.currentRow()
        if idx < 0:
            return None
        name = self._list.item(idx).text()
        return self._widgets.get(name)

    def _current_cls(self) -> type[Subcommand] | None:
        idx = self._list.currentRow()
        if idx < 0:
            return None
        name = self._list.item(idx).text()
        return self._registry.get(name)

    # ---------- Run + 큐 처리 ----------

    def _on_run_clicked(self) -> None:
        cls = self._current_cls()
        widget = self._current_widget()
        if cls is None or widget is None:
            QMessageBox.warning(self, "bpyutil", "서브커맨드를 선택하세요.")
            return

        inputs = self._queue.paths()
        if not inputs:
            QMessageBox.warning(self, "bpyutil", "입력 파일을 추가하세요.")
            return

        suffix = widget.suffix()
        override = self._output_override.isChecked()
        if override and len(inputs) > 1:
            QMessageBox.warning(
                self, "bpyutil", "출력 경로 직접 지정은 단일 입력일 때만 가능합니다."
            )
            return

        common_args = widget.collect_args()

        self._pending.clear()
        for in_path in inputs:
            in_p = Path(in_path)
            if override:
                out_path = self._output_edit.text().strip()
                if not out_path:
                    QMessageBox.warning(self, "bpyutil", "출력 경로를 입력하세요.")
                    return
            else:
                out_path = str(in_p.with_name(f"{in_p.stem}{suffix}{in_p.suffix}"))

            args = {"input": str(in_p), "output": out_path, **common_args}
            argv = cls.args_to_argv(args)
            self._pending.append((cls, argv))

        self._batch_total = len(self._pending)
        self._run_btn.setEnabled(False)
        _log.info("배치 시작: 총 %d개 파일", self._batch_total)
        self._start_next()

    def _start_next(self) -> None:
        if self._thread is not None:
            return
        if not self._pending:
            _log.info("배치 완료")
            self._run_btn.setEnabled(True)
            return
        cls, bpyutil_argv = self._pending.pop(0)
        full_argv = ["bpyutil", *bpyutil_argv]
        idx = self._batch_total - len(self._pending)
        _log.info("[%d/%d] 실행: bpyutil %s", idx, self._batch_total, " ".join(bpyutil_argv))

        self._thread = QThread()
        self._worker = _Worker(full_argv, label=cls.name)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.finished.connect(self._thread.quit)
        self._thread.start()

    def _on_worker_finished(self, success: bool, message: str) -> None:
        _log.info("%s: %s", "성공" if success else "실패", message)
        # 스레드 정리
        if self._thread is not None:
            self._thread.wait()
            self._thread = None
            self._worker = None
        # 실패해도 큐는 계속 — 다음 파일 진행
        self._start_next()


# ----------------------------------------------------------------------------
# 진입
# ----------------------------------------------------------------------------


def _install_excepthook() -> None:
    def handle(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        _log.error("uncaught exception:\n%s", text)
        print(text, file=sys.stderr)
        with contextlib.suppress(Exception):
            QMessageBox.critical(None, "bpyutil error", text)

    sys.excepthook = handle


def run_gui(registry: dict[str, type[Subcommand]]) -> int:
    _log.debug("run_gui() 진입 (로그파일: %s)", get_log_path())
    app = QApplication.instance() or QApplication(sys.argv)
    _install_excepthook()
    try:
        window = MainWindow(registry)
        _attach_log_dock(window)
        window.show()
    except Exception:
        _log.exception("MainWindow 생성/show 중 예외")
        traceback.print_exc()
        QMessageBox.critical(None, "bpyutil error", traceback.format_exc())
        return 1
    return app.exec()
