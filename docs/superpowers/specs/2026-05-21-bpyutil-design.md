# bpyutil — 설계 문서

작성일: 2026-05-21

## 1. 목적

bpy(Blender Python)를 사용한 메시/렌더링 자동화 유틸리티. `uv tool install`로 설치 가능한 standalone Python CLI 도구이며, 서브커맨드 패턴을 따른다. 인자 없이 실행하면 PySide6 기반 GUI가 떠 지원하는 명령을 선택해 실행할 수 있다.

초기 버전(MVP) 범위는 `pack_uv_islands` 서브커맨드 하나. 이후 렌더링/베이크/매시 프로세싱 명령이 추가될 것을 전제로 확장 가능한 구조를 잡는다.

## 2. 진입 흐름

- `bpyutil <subcommand> [args...]` → CLI 모드: argparse로 파싱 → 해당 `Subcommand.execute(args_dict, ui_widget=None)` 호출
- `bpyutil` (인자 없음) → GUI 모드: PySide6 메인 윈도우 → 좌측 명령 목록 → 선택 → 우측에 위젯 표시 → Run 버튼 → 백그라운드 `QThread`에서 `execute(args_dict, ui_widget=<위젯 인스턴스>)` 호출

`--help` 시에는 각 `Subcommand` 클래스의 docstring이 그대로 description으로 노출된다.

## 3. 디렉토리 구조

```
bpyutil/
├── pyproject.toml              # uv tool 호환, [project.scripts] bpyutil = "bpyutil.__main__:main"
├── README.md
├── ruff.toml                   # 또는 pyproject.toml [tool.ruff]에 포함
├── docs/
│   └── superpowers/specs/
│       └── 2026-05-21-bpyutil-design.md
├── src/bpyutil/
│   ├── __init__.py
│   ├── __main__.py             # 진입점 — 인자 유무 보고 CLI/GUI 분기
│   ├── cli.py                  # argparse 파서 구성 + 디스패치
│   ├── gui.py                  # PySide6 메인 윈도우
│   ├── subcommand.py           # Subcommand 추상 클래스
│   ├── command_widget.py       # CommandWidget 베이스 (log/progress/finished hook)
│   ├── registry.py             # commands/ 하위 자동 스캔/등록
│   ├── errors.py               # 커스텀 예외
│   └── commands/
│       ├── __init__.py
│       └── pack_uv_islands.py  # PackUVIslands + PackUVIslandsWidget 동거
└── tests/
    ├── fixtures/
    │   ├── cube.fbx
    │   └── cube.obj
    ├── test_cli_parse.py
    └── test_pack_uv_islands.py
```

각 서브커맨드는 한 파일(`commands/<name>.py`)에 `Subcommand` 서브클래스와 그에 딸린 UI 위젯 클래스를 함께 정의한다.

## 4. Subcommand 추상 클래스

`src/bpyutil/subcommand.py`:

```python
from abc import ABC, abstractmethod
from argparse import _SubParsersAction, ArgumentParser
from typing import ClassVar

from PySide6.QtWidgets import QWidget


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
    def ui_widget_class(cls) -> type[QWidget]:
        """GUI 모드에서 호스팅할 위젯 클래스 반환."""

    @abstractmethod
    def execute(self, args: dict, ui_widget: QWidget | None) -> None:
        """본 작업 수행. CLI 모드에서는 ui_widget=None."""
```

## 5. CommandWidget 베이스

`src/bpyutil/command_widget.py`:

```python
from PySide6.QtWidgets import QWidget


class CommandWidget(QWidget):
    """서브커맨드 UI 위젯의 베이스. execute()가 호출할 hook을 제공."""

    def log(self, message: str) -> None: ...
    def set_progress(self, fraction: float) -> None: ...   # 0.0 ~ 1.0
    def on_finished(self, success: bool, message: str) -> None: ...
```

각 명령의 위젯은 `CommandWidget`을 상속해 자기 폼 UI를 추가로 정의한다. `execute(args, ui_widget)`은 `ui_widget`이 None이 아니면 위 메서드를 호출해 진행상황을 반영한다 (CLI 모드에선 None이라 호출 안 됨).

## 6. 레지스트리

`src/bpyutil/registry.py`:

- 모듈 임포트 시 `commands/` 하위 모든 파이썬 모듈을 import
- `Subcommand`의 모든 직접 서브클래스를 수집해 `{name: class}` 매핑 보관
- `cli.py`는 이 매핑을 순회하며 `register_cli(subparsers)`를 호출
- `gui.py`는 이 매핑으로 좌측 명령 목록을 구성

## 7. pack_uv_islands 서브커맨드

`src/bpyutil/commands/pack_uv_islands.py`:

### 7.1 클래스

```python
class PackUVIslands(Subcommand):
    """입력 메시 파일의 UV 아일랜드를 재배치(pack)하여 출력 파일로 저장한다.

    .fbx와 .obj 입출력을 지원하며, Blender의 bpy.ops.uv.pack_islands 옵션을
    그대로 노출한다. --per-mesh는 각 메시별 독립 UV 공간에 pack을,
    --all-together는 모든 메시 UV를 하나의 공간에 합쳐 pack(아틀라스 형태)을 수행한다.
    """

    name = "pack_uv_islands"
```

### 7.2 CLI 플래그

| 플래그 | 타입 | 기본값 | 설명 |
|---|---|---|---|
| `-i, --input`     | path | (required) | 입력 파일 (.fbx \| .obj) |
| `-o, --output`    | path | (required) | 출력 파일 (.fbx \| .obj) |
| `--per-mesh`      | flag | (default mode) | 각 메시별 독립 pack |
| `--all-together` | flag | — | 모든 메시 UV를 합쳐 pack |
| `--udim-source`   | choice | `CLOSEST_UDIM` | `CLOSEST_UDIM \| ACTIVE_UDIM \| ORIGINAL_AABB` |
| `--rotate / --no-rotate` | bool | `True` | 회전 허용 |
| `--rotate-method` | choice | `ANY` | `AXIS_ALIGNED \| AXIS_ALIGNED_X \| AXIS_ALIGNED_Y \| CARDINAL \| ANY` |
| `--scale / --no-scale` | bool | `True` | 스케일 허용 |
| `--merge-overlap` | flag | `False` | 겹치는 아일랜드 병합 |
| `--margin-method` | choice | `SCALED` | `SCALED \| ADD \| FRACTION` |
| `--margin`        | float | `0.001` | 아일랜드 간 간격 |
| `--pin`           | flag | `False` | pinned UV 처리 |
| `--pin-method`    | choice | `LOCKED` | `LOCKED \| IGNORED \| SCALE \| ROTATION \| ROTATION_SCALE` |
| `--shape-method`  | choice | `CONCAVE` | `CONCAVE \| CONVEX \| BOUNDING_BOX` |

기본값은 Blender Operator 기본값과 동일.

### 7.3 execute 흐름

1. 입력 검증: 파일 존재 여부, 확장자(.fbx/.obj). 실패 시 `InputNotFoundError` / `UnsupportedFormatError`.
2. bpy 씬 초기화 (`bpy.ops.wm.read_factory_settings(use_empty=True)`).
3. 확장자 보고 import:
   - `.fbx` → `bpy.ops.import_scene.fbx(filepath=...)`
   - `.obj` → `bpy.ops.wm.obj_import(filepath=...)`
4. 모드별 처리:
   - **per_mesh**: 씬의 mesh object 각각에 대해 — 단독 select/active → Edit Mode → `bpy.ops.uv.select_all(action='SELECT')` → `bpy.ops.uv.pack_islands(<옵션>)` → Object Mode
   - **all_together**: 모든 mesh object select → 첫 번째를 active → Edit Mode → 선택 전체 → `uv.pack_islands(<옵션>)` → Object Mode
5. 확장자 보고 export:
   - `.fbx` → `bpy.ops.export_scene.fbx(filepath=...)`
   - `.obj` → `bpy.ops.wm.obj_export(filepath=...)`
6. `ui_widget`이 있으면 단계마다 `set_progress`/`log` 호출, 종료 시 `on_finished(True, ...)`.

### 7.4 위젯

같은 파일에 `PackUVIslandsWidget(CommandWidget)` 정의:
- 파일 선택 버튼 (입력/출력)
- per-mesh / all-together 라디오 그룹
- 모든 pack_islands 옵션에 대응하는 입력 컨트롤 (체크박스/콤보박스/스핀박스)
- Run 버튼
- 로그 표시 영역(`QPlainTextEdit`) + 진행률 바
- `Run` 클릭 → 폼 값을 args dict로 빌드 → 메인 윈도우가 워커 스레드에서 `execute(args, self)` 호출

## 8. GUI 메인 윈도우

`src/bpyutil/gui.py`:

```
┌─────────────────────────────────────────────────────────┐
│ bpyutil                                                 │
├──────────────┬──────────────────────────────────────────┤
│ Commands     │  (선택된 명령의 위젯이 표시)              │
│ ▸ pack_uv_   │                                          │
│   islands    │  [PackUVIslandsWidget]                   │
└──────────────┴──────────────────────────────────────────┘
```

- 좌측: `QListWidget`. 항목 라벨 = `cls.name`, 툴팁 = `cls.help_text()` 첫 줄
- 우측: 선택된 명령의 `ui_widget_class()()` 인스턴스 호스팅 (`QStackedWidget` 또는 동적 교체)
- 위젯의 `Run` 버튼은 메인 윈도우에 시그널을 보내고, 메인 윈도우가 `QThread` 워커를 띄워 `subcommand.execute(args, widget)` 실행
- 워커 → 위젯 갱신은 Qt 시그널/슬롯으로 메인스레드에서 처리

## 9. 에러 처리

`src/bpyutil/errors.py`:

```python
class BpyutilError(Exception): ...
class InputNotFoundError(BpyutilError): ...
class UnsupportedFormatError(BpyutilError): ...
```

- `execute`는 실패 시 예외를 raise
- CLI: 최상위에서 catch → stderr에 메시지 출력 → exit code 1
- GUI: 워커가 catch → 위젯 `on_finished(False, message)` 호출 → 위젯이 로그/다이얼로그로 표시

## 10. 의존성

- Python: 3.11+
- bpy (PyPI, Blender 4.x에 대응하는 버전)
- PySide6
- argparse (stdlib)

개발용:
- pytest
- ruff

## 11. 테스트

- 위치: `tests/`
- `pytest` 사용
- **`test_cli_parse.py`**: argparse 파서가 모든 플래그를 올바르게 파싱하는지 (bpy 호출 없이 dry-run)
- **`test_pack_uv_islands.py`**:
  - cube.fbx round-trip: import → pack → export → 재import해 mesh/UV layer 존재 확인
  - cube.obj round-trip 동일
  - --per-mesh / --all-together 두 모드 각각 성공
  - 미존재 입력 → `InputNotFoundError`
  - .blend 입력 → `UnsupportedFormatError`
- bpy 의존 테스트는 `@pytest.mark.bpy`로 마킹, 가벼운 파싱 테스트와 분리
- GUI는 초기엔 수동 smoke 테스트만 (인자 없이 실행 → 명령 선택 → Run)

## 12. 향후 확장

추가 예정 서브커맨드 (이번 범위 아님):
- `render` — 씬 렌더링 자동화
- `bake` — 텍스처 베이크 (AO/Normal/Lightmap 등)
- `mesh` — 매시 자동 프로세싱 (decimate/normals/cleanup 등)
- `info` — .blend/.fbx/.obj 정보 조회

새 명령은 `commands/<name>.py` 하나만 추가하면 레지스트리가 자동 등록.
