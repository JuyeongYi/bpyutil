# bpyutil

Blender bpy 기반 메시 자동화 유틸리티. 서브커맨드 패턴, 인자 없이 실행하면 PySide6 GUI.

## 설치

GitHub 저장소에서 직접 설치:

```bash
uv tool install --python 3.13 git+https://github.com/<owner>/bpyutil
```

로컬 체크아웃에서:

```bash
uv tool install --python 3.13 .
```

> bpy가 cp313 wheel만 제공하므로 `--python 3.13` 명시가 필요합니다.

## CLI 사용

```bash
# 기본
bpyutil pack_uv_islands -i input.fbx -o output.fbx

# 옵션 전체
bpyutil pack_uv_islands -i in.obj -o out.obj \
    --all-together --margin 0.005 --shape-method CONVEX --no-rotate

# 도움말 (서브커맨드 클래스의 docstring이 description으로 출력)
bpyutil pack_uv_islands --help
```

## GUI

```bash
bpyutil
```

좌측 명령 목록에서 서브커맨드를 선택해 폼을 채우고 Run 클릭.

## 새 서브커맨드 추가

1. `src/bpyutil/commands/<name>.py` 생성
2. `Subcommand`를 상속해 클래스 정의 (`name`, `register_cli`, `ui_widget_class`, `execute`)
3. 같은 파일에 `CommandWidget`을 상속한 UI 위젯 정의 (PySide6 필요 — lazy 로드 패턴 권장)
4. 끝. 레지스트리가 자동 등록.

## 개발

```bash
uv venv
uv pip install -e ".[dev]"
pytest
ruff check . && ruff format .
```

테스트는 `bpy` 마커로 무거운 통합 테스트를 분리한다. bpy 미설치 환경에서는 해당 테스트가 자동 skip.
