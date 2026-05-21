import os
from typing import ClassVar

from bpyutil._logging import get_logger
from bpyutil.errors import InputNotFoundError, UnsupportedFormatError
from bpyutil.subcommand import Subcommand

_log = get_logger("bpyutil.pack_uv_islands")

SUPPORTED_EXTENSIONS = (".fbx", ".obj")


def _ensure_bpy():
    _log.debug("import bpy …")
    import bpy

    _log.debug("import bpy 완료: %s", getattr(bpy, "app", None))
    return bpy


def _clear_scene(bpy) -> None:
    """현재 씬에서 모든 object를 unlink하고 orphan data를 purge.

    `bpy.ops.wm.read_factory_settings`은 매번 호출 시 load_pre/load_post
    핸들러를 중복 등록해서 두 번째 호출에서 native crash를 일으킨다.
    그렇다고 `bpy.data.objects.remove(..., do_unlink=True)`를 쓰면 view layer
    구조가 깨져서 후속 import 후 `context.view_layer.objects.active` 설정이
    먹지 않는다. unlink-only + orphans_purge가 가장 안전.
    """
    scene = bpy.context.scene
    _log.debug("_clear_scene 시작 (scene.objects=%d)", len(scene.objects))
    for obj in list(scene.collection.objects):
        scene.collection.objects.unlink(obj)
    # 자식 컬렉션의 object들도 처리
    for coll in list(scene.collection.children):
        for obj in list(coll.objects):
            coll.objects.unlink(obj)
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=False, do_recursive=True)
    _log.debug("_clear_scene 완료")


def load_mesh_file(path: str) -> None:
    _log.debug("load_mesh_file(%r)", path)
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(f"지원하지 않는 확장자: {ext}. {SUPPORTED_EXTENSIONS}만 지원.")
    if not os.path.exists(path):
        raise InputNotFoundError(path)

    bpy = _ensure_bpy()
    _clear_scene(bpy)
    if ext == ".fbx":
        _log.debug("bpy.ops.import_scene.fbx(%r)", path)
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        _log.debug("bpy.ops.wm.obj_import(%r)", path)
        bpy.ops.wm.obj_import(filepath=path)
    _log.debug("load_mesh_file 완료")


def save_mesh_file(path: str) -> None:
    _log.debug("save_mesh_file(%r)", path)
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(f"지원하지 않는 확장자: {ext}. {SUPPORTED_EXTENSIONS}만 지원.")

    bpy = _ensure_bpy()
    if ext == ".fbx":
        _log.debug("bpy.ops.export_scene.fbx(%r)", path)
        bpy.ops.export_scene.fbx(
            filepath=path,
            mesh_smooth_type="FACE",  # smoothing/split normal 보존
            use_tspace=True,  # tangent space 보존 (normal map)
            use_custom_props=True,  # 커스텀 속성 보존
        )
    elif ext == ".obj":
        _log.debug("bpy.ops.wm.obj_export(%r)", path)
        bpy.ops.wm.obj_export(filepath=path)
    _log.debug("save_mesh_file 완료")


def _pack_for_objects(bpy, objects, pack_kwargs: dict) -> None:
    """선택된 object들의 UV를 pack.

    standalone bpy(Python 모듈 모드)는 같은 프로세스에서 두 번째 호출부터
    `bpy.context.active_object`가 `view_layer.objects.active`와 동기화되지 않는다.
    그래서 모든 operator 호출을 `bpy.context.temp_override(...)`로 감싸 context를
    명시적으로 주입한다.
    """
    names = [o.name for o in objects]
    _log.debug("_pack_for_objects names=%r kwargs=%r", names, pack_kwargs)

    scene_coll = bpy.context.scene.collection
    for obj in objects:
        if obj.name not in scene_coll.objects:
            _log.debug("scene collection에 link: %s", obj.name)
            scene_coll.objects.link(obj)

    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.context.view_layer.update()

    override = {
        "active_object": objects[0],
        "object": objects[0],
        "edit_object": objects[0],
        "selected_objects": list(objects),
        "selected_editable_objects": list(objects),
    }
    _log.debug("temp_override 진입: active=%s", objects[0].name)
    with bpy.context.temp_override(**override):
        _log.debug("Edit Mode 진입")
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.select_all(action="SELECT")
        _log.debug("bpy.ops.uv.pack_islands(**kwargs)")
        bpy.ops.uv.pack_islands(**pack_kwargs)
        bpy.ops.object.mode_set(mode="OBJECT")
    _log.debug("_pack_for_objects 완료")


_ARG_HELP: dict[str, str] = {
    "input": "입력 파일 (.fbx | .obj)",
    "output": "출력 파일 (.fbx | .obj)",
    "mode": "per-mesh: 각 메시별 독립 pack / all-together: 모든 메시 UV를 합쳐서 pack(아틀라스)",
    "udim_source": "어느 UDIM 타일로 island를 묶을지 선택",
    "rotate": "pack 시 island 회전 허용",
    "rotate_method": "회전 정렬 방식 (AXIS_ALIGNED/CARDINAL/ANY)",
    "scale": "공간에 맞게 island 크기 조정",
    "merge_overlap": "겹치는 island 병합",
    "margin_method": "island 간격 계산 방식 (SCALED/ADD/FRACTION)",
    "margin": "island 간 간격 (0.0 ~ 1.0)",
    "pin": "pinned UV는 변경하지 않음",
    "pin_method": "pinned island 처리 방식 (LOCKED/IGNORED/SCALE/ROTATION/ROTATION_SCALE)",
    "shape_method": "island 형상 인식 방식 (CONCAVE/CONVEX/BOUNDING_BOX)",
}


class PackUVIslands(Subcommand):
    """입력 메시 파일의 UV 아일랜드를 재배치(pack)하여 출력 파일로 저장한다.

    .fbx와 .obj 입출력을 지원하며, Blender의 bpy.ops.uv.pack_islands 옵션을
    그대로 노출한다. --per-mesh는 각 메시별 독립 UV 공간에 pack을,
    --all-together는 모든 메시 UV를 하나의 공간에 합쳐 pack(아틀라스 형태)을 수행한다.
    """

    name = "pack_uv_islands"

    @classmethod
    def register_cli(cls, subparsers):
        p = subparsers.add_parser(
            cls.name,
            help=cls.help_text().splitlines()[0] if cls.help_text() else None,
            description=cls.help_text(),
        )
        p.add_argument("-i", "--input", required=True, help=_ARG_HELP["input"])
        p.add_argument("-o", "--output", required=True, help=_ARG_HELP["output"])

        mode = p.add_mutually_exclusive_group()
        mode.add_argument(
            "--per-mesh",
            dest="mode",
            action="store_const",
            const="per_mesh",
            help="각 메시를 독립적으로 pack (기본)",
        )
        mode.add_argument(
            "--all-together",
            dest="mode",
            action="store_const",
            const="all_together",
            help="모든 메시를 합쳐서 한 번에 pack",
        )
        p.set_defaults(mode="per_mesh")

        p.add_argument(
            "--udim-source",
            choices=["CLOSEST_UDIM", "ACTIVE_UDIM", "ORIGINAL_AABB"],
            default="CLOSEST_UDIM",
            help=_ARG_HELP["udim_source"],
        )
        p.add_argument(
            "--rotate", dest="rotate", action="store_true", default=True, help=_ARG_HELP["rotate"]
        )
        p.add_argument("--no-rotate", dest="rotate", action="store_false")
        p.add_argument(
            "--rotate-method",
            choices=["AXIS_ALIGNED", "AXIS_ALIGNED_X", "AXIS_ALIGNED_Y", "CARDINAL", "ANY"],
            default="ANY",
            help=_ARG_HELP["rotate_method"],
        )
        p.add_argument(
            "--scale", dest="scale", action="store_true", default=True, help=_ARG_HELP["scale"]
        )
        p.add_argument("--no-scale", dest="scale", action="store_false")
        p.add_argument(
            "--merge-overlap", action="store_true", default=False, help=_ARG_HELP["merge_overlap"]
        )
        p.add_argument(
            "--margin-method",
            choices=["SCALED", "ADD", "FRACTION"],
            default="SCALED",
            help=_ARG_HELP["margin_method"],
        )
        p.add_argument("--margin", type=float, default=0.001, help=_ARG_HELP["margin"])
        p.add_argument("--pin", action="store_true", default=False, help=_ARG_HELP["pin"])
        p.add_argument(
            "--pin-method",
            choices=["LOCKED", "IGNORED", "SCALE", "ROTATION", "ROTATION_SCALE"],
            default="LOCKED",
            help=_ARG_HELP["pin_method"],
        )
        p.add_argument(
            "--shape-method",
            choices=["CONCAVE", "CONVEX", "BOUNDING_BOX"],
            default="CONCAVE",
            help=_ARG_HELP["shape_method"],
        )
        return p

    @classmethod
    def ui_widget_class(cls):
        return _get_widget_class()

    # CLI 플래그 기본값 (args_to_argv에서 기본값 매칭 시 생략 판단용).
    _DEFAULTS: ClassVar[dict] = {
        "mode": "per_mesh",
        "udim_source": "CLOSEST_UDIM",
        "rotate": True,
        "rotate_method": "ANY",
        "scale": True,
        "merge_overlap": False,
        "margin_method": "SCALED",
        "margin": 0.001,
        "pin": False,
        "pin_method": "LOCKED",
        "shape_method": "CONCAVE",
    }

    @classmethod
    def args_to_argv(cls, args: dict) -> list[str]:
        argv: list[str] = [cls.name, "-i", args["input"], "-o", args["output"]]
        d = cls._DEFAULTS

        # mode: mutually-exclusive group. 기본값(per_mesh)이면 생략.
        if args.get("mode", d["mode"]) != d["mode"]:
            argv.append("--all-together" if args["mode"] == "all_together" else "--per-mesh")

        # boolean pair: True가 기본이면 false일 때만 --no-X
        for key in ("rotate", "scale"):
            val = args.get(key, d[key])
            if val != d[key]:
                argv.append(f"--no-{key}" if not val else f"--{key}")

        # single-flag boolean (기본 False): True일 때만 출력
        for key in ("merge_overlap", "pin"):
            if args.get(key, d[key]) != d[key]:
                argv.append(f"--{key.replace('_', '-')}")

        # choice/value flags — 기본값과 다를 때만
        for key in (
            "udim_source",
            "rotate_method",
            "margin_method",
            "margin",
            "pin_method",
            "shape_method",
        ):
            val = args.get(key, d[key])
            if val != d[key]:
                argv.extend([f"--{key.replace('_', '-')}", str(val)])
        return argv

    def execute(self, args: dict, ui_widget) -> None:
        _log.debug("PackUVIslands.execute 진입 args=%r ui_widget=%s", args, ui_widget)
        bpy = _ensure_bpy()

        load_mesh_file(args["input"])

        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
        _log.debug("로드된 mesh 수: %d (%r)", len(meshes), [o.name for o in meshes])
        if not meshes:
            if ui_widget is not None:
                ui_widget.log("경고: 메시가 없어 pack을 건너뜁니다.")
            save_mesh_file(args["output"])
            return

        pack_kwargs = {
            "udim_source": args["udim_source"],
            "rotate": args["rotate"],
            "rotate_method": args["rotate_method"],
            "scale": args["scale"],
            "merge_overlap": args["merge_overlap"],
            "margin_method": args["margin_method"],
            "margin": args["margin"],
            "pin": args["pin"],
            "pin_method": args["pin_method"],
            "shape_method": args["shape_method"],
        }

        if args["mode"] == "per_mesh":
            total = len(meshes)
            for idx, obj in enumerate(meshes):
                _log.debug("[per_mesh %d/%d] %s", idx + 1, total, obj.name)
                _pack_for_objects(bpy, [obj], pack_kwargs)
                if ui_widget is not None:
                    ui_widget.set_progress((idx + 1) / total)
                    ui_widget.log(f"pack 완료: {obj.name}")
        else:
            _log.debug("[all_together] %d meshes", len(meshes))
            _pack_for_objects(bpy, meshes, pack_kwargs)
            if ui_widget is not None:
                ui_widget.set_progress(1.0)
                ui_widget.log(f"pack 완료: {len(meshes)}개 메시 합쳐서 처리")

        save_mesh_file(args["output"])
        _log.debug("PackUVIslands.execute 정상 완료")


# ------------------------------------------------------------------
# UI 위젯: PySide6가 있어야 정의 가능 — GUI 모드 진입 시 lazy하게 생성
# ------------------------------------------------------------------

_widget_class_cache = None


def _get_widget_class():
    """PackUVIslandsWidget 클래스를 lazy하게 생성/캐시한다."""
    global _widget_class_cache
    if _widget_class_cache is not None:
        return _widget_class_cache

    from PySide6.QtWidgets import (
        QCheckBox,
        QComboBox,
        QDoubleSpinBox,
        QFormLayout,
        QHBoxLayout,
        QLabel,
        QPushButton,
        QRadioButton,
        QVBoxLayout,
        QWidget,
    )

    from bpyutil.command_widget import CommandWidget

    def _row_with_desc(control: QWidget, description: str) -> QWidget:
        """control + 그 아래 회색 설명 라인을 묶은 위젯을 반환."""
        wrap = QWidget()
        v = QVBoxLayout(wrap)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)
        v.addWidget(control)
        if description:
            desc = QLabel(description)
            desc.setWordWrap(True)
            desc.setStyleSheet("color: gray; font-size: 11px;")
            v.addWidget(desc)
        return wrap

    class PackUVIslandsWidget(CommandWidget):
        """pack_uv_islands 옵션 위젯. 좌측에 옵션, 우측에 입력 큐."""

        default_suffix = "_packed"
        supported_extensions = (".fbx", ".obj")

        def __init__(self):
            super().__init__()
            outer = QVBoxLayout(self)
            form = QFormLayout()
            outer.addLayout(form)

            form.addRow("접미사 (output stem):", self._suffix_edit)
            form.addRow(self._description_label)

            self._mode_per = QRadioButton("per-mesh (기본)")
            self._mode_all = QRadioButton("all-together")
            self._mode_per.setChecked(True)
            mode_row = QHBoxLayout()
            mode_row.addWidget(self._mode_per)
            mode_row.addWidget(self._mode_all)
            mode_wrap = QWidget()
            mode_wrap.setLayout(mode_row)
            form.addRow("모드:", _row_with_desc(mode_wrap, _ARG_HELP["mode"]))

            self._udim_source = QComboBox()
            self._udim_source.addItems(["CLOSEST_UDIM", "ACTIVE_UDIM", "ORIGINAL_AABB"])
            form.addRow("udim_source:", _row_with_desc(self._udim_source, _ARG_HELP["udim_source"]))

            self._rotate = QCheckBox()
            self._rotate.setChecked(True)
            form.addRow("rotate:", _row_with_desc(self._rotate, _ARG_HELP["rotate"]))

            self._rotate_method = QComboBox()
            self._rotate_method.addItems(
                ["AXIS_ALIGNED", "AXIS_ALIGNED_X", "AXIS_ALIGNED_Y", "CARDINAL", "ANY"]
            )
            self._rotate_method.setCurrentText("ANY")
            form.addRow(
                "rotate_method:", _row_with_desc(self._rotate_method, _ARG_HELP["rotate_method"])
            )

            self._scale = QCheckBox()
            self._scale.setChecked(True)
            form.addRow("scale:", _row_with_desc(self._scale, _ARG_HELP["scale"]))

            self._merge_overlap = QCheckBox()
            form.addRow(
                "merge_overlap:", _row_with_desc(self._merge_overlap, _ARG_HELP["merge_overlap"])
            )

            self._margin_method = QComboBox()
            self._margin_method.addItems(["SCALED", "ADD", "FRACTION"])
            form.addRow(
                "margin_method:", _row_with_desc(self._margin_method, _ARG_HELP["margin_method"])
            )

            self._margin = QDoubleSpinBox()
            self._margin.setDecimals(6)
            self._margin.setSingleStep(0.001)
            self._margin.setMaximum(1.0)
            self._margin.setValue(0.001)

            # 텍스쳐 해상도 프리셋 — 2픽셀 간격 = margin 2/resolution
            margin_row = QHBoxLayout()
            margin_row.setContentsMargins(0, 0, 0, 0)
            margin_row.addWidget(self._margin)
            for res in (512, 1024, 2048, 4096, 8192):
                btn = QPushButton(f"{res}")
                btn.setToolTip(f"{res}px 텍스쳐 기준 2픽셀 간격 (margin = 2/{res})")
                btn.setFixedWidth(56)
                btn.clicked.connect(lambda _=False, r=res: self._margin.setValue(2.0 / r))
                margin_row.addWidget(btn)
            margin_wrap = QWidget()
            margin_wrap.setLayout(margin_row)
            form.addRow("margin:", _row_with_desc(margin_wrap, _ARG_HELP["margin"]))

            self._pin = QCheckBox()
            form.addRow("pin:", _row_with_desc(self._pin, _ARG_HELP["pin"]))

            self._pin_method = QComboBox()
            self._pin_method.addItems(["LOCKED", "IGNORED", "SCALE", "ROTATION", "ROTATION_SCALE"])
            form.addRow("pin_method:", _row_with_desc(self._pin_method, _ARG_HELP["pin_method"]))

            self._shape_method = QComboBox()
            self._shape_method.addItems(["CONCAVE", "CONVEX", "BOUNDING_BOX"])
            form.addRow(
                "shape_method:", _row_with_desc(self._shape_method, _ARG_HELP["shape_method"])
            )

            outer.addStretch(1)

        def collect_args(self) -> dict:
            return {
                "mode": "per_mesh" if self._mode_per.isChecked() else "all_together",
                "udim_source": self._udim_source.currentText(),
                "rotate": self._rotate.isChecked(),
                "rotate_method": self._rotate_method.currentText(),
                "scale": self._scale.isChecked(),
                "merge_overlap": self._merge_overlap.isChecked(),
                "margin_method": self._margin_method.currentText(),
                "margin": self._margin.value(),
                "pin": self._pin.isChecked(),
                "pin_method": self._pin_method.currentText(),
                "shape_method": self._shape_method.currentText(),
            }

    _widget_class_cache = PackUVIslandsWidget
    return _widget_class_cache
