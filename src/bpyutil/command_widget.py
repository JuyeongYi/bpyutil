from PySide6.QtWidgets import QWidget


class CommandWidget(QWidget):
    """서브커맨드 UI 위젯의 베이스.

    execute(args, ui_widget)가 호출할 수 있는 hook을 제공한다.
    각 서브커맨드 위젯이 이 클래스를 상속해 폼 UI를 추가하고,
    필요하면 아래 hook을 override해 로그/진행률을 시각화한다.
    """

    def log(self, message: str) -> None:
        pass

    def set_progress(self, fraction: float) -> None:
        pass

    def on_finished(self, success: bool, message: str) -> None:
        pass
