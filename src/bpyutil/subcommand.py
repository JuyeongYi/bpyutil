from abc import ABC, abstractmethod
from argparse import ArgumentParser, _SubParsersAction
from typing import ClassVar


class Subcommand(ABC):
    """모든 서브커맨드의 베이스. 클래스 docstring이 help 텍스트로 노출된다."""

    name: ClassVar[str]

    @classmethod
    def help_text(cls) -> str:
        return (cls.__doc__ or "").strip()

    @classmethod
    @abstractmethod
    def register_cli(cls, subparsers: _SubParsersAction) -> ArgumentParser:
        """argparse 서브파서 생성 + 플래그 등록."""

    @classmethod
    @abstractmethod
    def ui_widget_class(cls):
        """GUI 모드에서 호스팅할 위젯 클래스 반환."""

    @abstractmethod
    def execute(self, args: dict, ui_widget) -> None:
        """본 작업 수행. CLI 모드에서는 ui_widget=None."""
