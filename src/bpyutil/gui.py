import sys
from typing import Callable

from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QStackedWidget,
    QWidget,
)

from bpyutil.command_widget import CommandWidget
from bpyutil.subcommand import Subcommand


class _Worker(QObject):
    """QThread 위에서 subcommand.execute(args, widget)을 호출하는 워커."""

    finished = Signal(bool, str)

    def __init__(self, func: Callable[[], None]):
        super().__init__()
        self._func = func

    def run(self) -> None:
        try:
            self._func()
        except Exception as exc:
            self.finished.emit(False, str(exc))
            return
        self.finished.emit(True, "완료")


class MainWindow(QMainWindow):
    def __init__(self, registry: dict[str, type[Subcommand]]):
        super().__init__()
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
            item = QListWidgetItem(name)
            item.setToolTip(cls.help_text())
            self._list.addItem(item)
            widget_cls = cls.ui_widget_class()
            widget = widget_cls()
            if hasattr(widget, "run_requested"):
                widget.run_requested.connect(
                    lambda args, w=widget, c=cls: self._start(c, args, w)
                )
            self._widgets[name] = widget
            self._stack.addWidget(widget)

        self._list.currentRowChanged.connect(self._stack.setCurrentIndex)
        if self._list.count() > 0:
            self._list.setCurrentRow(0)

        self.setCentralWidget(central)

    def _start(self, cls: type[Subcommand], args: dict, widget: CommandWidget) -> None:
        if self._thread is not None:
            return
        self._thread = QThread()
        self._worker = _Worker(lambda: cls().execute(args, widget))
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(
            lambda success, msg: widget.on_finished(success, msg)
        )
        self._worker.finished.connect(self._thread.quit)
        self._worker.finished.connect(self._cleanup)
        self._thread.start()

    def _cleanup(self) -> None:
        if self._thread is not None:
            self._thread.wait()
            self._thread = None
            self._worker = None


def run_gui(registry: dict[str, type[Subcommand]]) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    window = MainWindow(registry)
    window.show()
    return app.exec()
