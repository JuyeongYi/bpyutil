import contextlib
import logging
import sys
import traceback
from collections.abc import Callable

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
    """QThread 위에서 subcommand.execute(args, widget)을 호출하는 워커."""

    finished = Signal(bool, str)

    def __init__(self, func: Callable[[], None], label: str = ""):
        super().__init__()
        self._func = func
        self._label = label

    def run(self) -> None:
        _log.info("[worker:%s] run() 진입", self._label)
        try:
            self._func()
        except BaseException as exc:
            _log.exception("[worker:%s] 예외", self._label)
            self.finished.emit(False, f"{type(exc).__name__}: {exc}")
            return
        _log.info("[worker:%s] run() 정상 종료", self._label)
        self.finished.emit(True, "완료")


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
        self._thread = QThread()
        self._worker = _Worker(lambda: cls().execute(args, widget), label=cls.name)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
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
