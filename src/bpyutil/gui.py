import contextlib
import logging
import os
import subprocess
import sys
import traceback

from PySide6.QtCore import QObject, Qt, QThread, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QStackedWidget,
    QWidget,
)

from bpyutil._logging import get_log_path, get_logger
from bpyutil.command_widget import CommandWidget
from bpyutil.subcommand import Subcommand

_log = get_logger("bpyutil.gui")


class _QtLogSink(QObject):
    """logging 핸들러 → Qt 시그널 변환. 다른 스레드에서 emit해도 메인스레드에서 슬롯이 돈다."""

    line = Signal(str)


class _QtLogHandler(logging.Handler):
    """logging.Handler 구현체. 포맷된 로그를 _QtLogSink.line 시그널로 흘려보낸다."""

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
    """MainWindow에 로그 패널(QDockWidget) 부착 + logging root에 핸들러 연결."""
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
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s.%(msecs)03d [%(levelname)s] %(name)s: %(message)s", datefmt="%H:%M:%S"
        )
    )
    logging.getLogger().addHandler(handler)
    return view


class _Worker(QObject):
    """QThread 위에서 bpyutil CLI를 subprocess로 실행하는 워커.

    bpy를 같은 프로세스에서 반복 사용하면 context/handler 상태가 누적되어
    두 번째 호출부터 깨진다. 매 실행마다 새 subprocess로 격리해 그 문제를 회피.
    자식이 native crash로 죽어도 GUI는 살아 남는다.
    """

    output = Signal(str)  # 자식 stdout/stderr 라인 한 줄
    finished = Signal(bool, str)

    def __init__(self, argv: list[str], label: str = ""):
        super().__init__()
        self._argv = argv
        self._label = label

    def run(self) -> None:
        _log.info("[worker:%s] subprocess 시작: %r", self._label, self._argv)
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
        for line in proc.stdout:
            self.output.emit(line.rstrip("\r\n"))
        rc = proc.wait()
        _log.info("[worker:%s] subprocess 종료 rc=%s", self._label, rc)
        if rc == 0:
            self.finished.emit(True, "완료")
        else:
            self.finished.emit(False, f"exit code {rc}")


class MainWindow(QMainWindow):
    def __init__(self, registry: dict[str, type[Subcommand]]):
        super().__init__()
        _log.info("MainWindow.__init__ 시작 — registry=%s", list(registry.keys()))
        self.setWindowTitle("bpyutil")
        self.resize(900, 600)
        self._registry = registry
        self._widgets: dict[str, CommandWidget] = {}
        self._thread: QThread | None = None
        self._worker: _Worker | None = None

        central = QWidget()
        layout = QHBoxLayout(central)

        self._list = QListWidget()
        self._list.setMaximumWidth(220)
        layout.addWidget(self._list)

        self._stack = QStackedWidget()
        layout.addWidget(self._stack, stretch=1)

        for name, cls in registry.items():
            _log.debug("widget 생성: %s", name)
            item = QListWidgetItem(name)
            item.setToolTip(cls.help_text())
            self._list.addItem(item)
            widget_cls = cls.ui_widget_class()
            widget = widget_cls()
            if hasattr(widget, "run_requested"):
                widget.run_requested.connect(lambda args, w=widget, c=cls: self._start(c, args, w))
            self._widgets[name] = widget
            self._stack.addWidget(widget)

        self._list.currentRowChanged.connect(self._stack.setCurrentIndex)
        if self._list.count() > 0:
            self._list.setCurrentRow(0)

        self.setCentralWidget(central)
        _log.info("MainWindow.__init__ 완료")

    def _start(self, cls: type[Subcommand], args: dict, widget: CommandWidget) -> None:
        _log.info("_start() — cls=%s args=%r", cls.__name__, args)
        if self._thread is not None:
            _log.warning("_start() — 이미 실행 중인 스레드가 있어 무시")
            return

        # bpyutil CLI를 subprocess로 실행. sys.executable -m bpyutil <subcmd> [args...]
        bpyutil_argv = cls.args_to_argv(args)
        full_argv = [sys.executable, "-m", "bpyutil", *bpyutil_argv]

        import shlex

        # 사용자가 보기 좋게 한 줄 CLI로 — 기본값과 다른 옵션만 args_to_argv에서 포함됐음.
        cli_str = "bpyutil " + " ".join(shlex.quote(a) for a in bpyutil_argv)
        _log.info("실행: %s", cli_str)

        self._thread = QThread()
        self._worker = _Worker(full_argv, label=cls.name)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.output.connect(widget.log)
        self._worker.finished.connect(lambda success, msg: widget.on_finished(success, msg))
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._cleanup)
        _log.debug("_start() — QThread.start() 호출")
        self._thread.start()

    def _cleanup(self) -> None:
        _log.info("_cleanup() 진입")
        if self._thread is not None:
            self._thread.wait()
            self._thread = None
            self._worker = None
        _log.info("_cleanup() 완료")


def _install_excepthook() -> None:
    """메인스레드에서 잡히지 않은 예외를 stderr + 다이얼로 노출.

    그렇지 않으면 GUI 초기화 중 예외가 나면 프로세스가 silently 종료되어
    "윈도우가 세워지자마자 닫힌 것"처럼 보인다.
    """

    def handle(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        _log.error("uncaught exception:\n%s", text)
        print(text, file=sys.stderr)
        with contextlib.suppress(Exception):
            QMessageBox.critical(None, "bpyutil error", text)

    sys.excepthook = handle


def run_gui(registry: dict[str, type[Subcommand]]) -> int:
    _log.info("run_gui() 진입 (로그파일: %s)", get_log_path())
    app = QApplication.instance() or QApplication(sys.argv)
    _log.debug("QApplication 준비됨: %s", app)
    _install_excepthook()
    try:
        window = MainWindow(registry)
        _attach_log_dock(window)
        _log.info("로그 패널 부착 — 로그 파일: %s", get_log_path())
        window.show()
        _log.info("window.show() 완료 — app.exec() 진입")
    except Exception:
        _log.exception("MainWindow 생성/show 중 예외")
        traceback.print_exc()
        QMessageBox.critical(None, "bpyutil error", traceback.format_exc())
        return 1
    rc = app.exec()
    _log.info("app.exec() 반환 rc=%s", rc)
    return rc
