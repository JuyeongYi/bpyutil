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

    @classmethod
    def args_to_argv(cls, args: dict) -> list[str]:
        """args dict를 CLI argv 조각으로 변환 (서브커맨드 이름 + 옵션).

        GUI 모드에서 subprocess로 bpyutil CLI를 실행할 때 사용된다.
        기본 구현은 일반적인 변환 (boolean true는 --flag, false는 생략, 그 외는 --key value).
        서브커맨드가 특수한 플래그 형태(`--per-mesh` 같은 mutually-exclusive 모드 등)를
        쓴다면 override한다.
        """
        argv = [cls.name]
        for key, val in args.items():
            flag = f"--{key.replace('_', '-')}"
            if isinstance(val, bool):
                if val:
                    argv.append(flag)
            elif val is None:
                continue
            else:
                argv.extend([flag, str(val)])
        return argv
