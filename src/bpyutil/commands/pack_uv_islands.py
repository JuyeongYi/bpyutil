import os

from bpyutil.errors import InputNotFoundError, UnsupportedFormatError

SUPPORTED_EXTENSIONS = (".fbx", ".obj")


def _ensure_bpy():
    import bpy
    return bpy


def load_mesh_file(path: str) -> None:
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(
            f"지원하지 않는 확장자: {ext}. {SUPPORTED_EXTENSIONS}만 지원."
        )
    if not os.path.exists(path):
        raise InputNotFoundError(path)

    bpy = _ensure_bpy()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)


def save_mesh_file(path: str) -> None:
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(
            f"지원하지 않는 확장자: {ext}. {SUPPORTED_EXTENSIONS}만 지원."
        )

    bpy = _ensure_bpy()
    if ext == ".fbx":
        bpy.ops.export_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_export(filepath=path)


from bpyutil.subcommand import Subcommand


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
        p.add_argument("-i", "--input", required=True, help="입력 파일 (.fbx | .obj)")
        p.add_argument("-o", "--output", required=True, help="출력 파일 (.fbx | .obj)")

        mode = p.add_mutually_exclusive_group()
        mode.add_argument(
            "--per-mesh", dest="mode", action="store_const", const="per_mesh",
            help="각 메시를 독립적으로 pack (기본)",
        )
        mode.add_argument(
            "--all-together", dest="mode", action="store_const", const="all_together",
            help="모든 메시를 합쳐서 한 번에 pack",
        )
        p.set_defaults(mode="per_mesh")

        p.add_argument(
            "--udim-source",
            choices=["CLOSEST_UDIM", "ACTIVE_UDIM", "ORIGINAL_AABB"],
            default="CLOSEST_UDIM",
        )
        p.add_argument("--rotate", dest="rotate", action="store_true", default=True)
        p.add_argument("--no-rotate", dest="rotate", action="store_false")
        p.add_argument(
            "--rotate-method",
            choices=["AXIS_ALIGNED", "AXIS_ALIGNED_X", "AXIS_ALIGNED_Y", "CARDINAL", "ANY"],
            default="ANY",
        )
        p.add_argument("--scale", dest="scale", action="store_true", default=True)
        p.add_argument("--no-scale", dest="scale", action="store_false")
        p.add_argument("--merge-overlap", action="store_true", default=False)
        p.add_argument(
            "--margin-method",
            choices=["SCALED", "ADD", "FRACTION"],
            default="SCALED",
        )
        p.add_argument("--margin", type=float, default=0.001)
        p.add_argument("--pin", action="store_true", default=False)
        p.add_argument(
            "--pin-method",
            choices=["LOCKED", "IGNORED", "SCALE", "ROTATION", "ROTATION_SCALE"],
            default="LOCKED",
        )
        p.add_argument(
            "--shape-method",
            choices=["CONCAVE", "CONVEX", "BOUNDING_BOX"],
            default="CONCAVE",
        )
        return p

    @classmethod
    def ui_widget_class(cls):
        from bpyutil.commands.pack_uv_islands import PackUVIslandsWidget
        return PackUVIslandsWidget

    def execute(self, args: dict, ui_widget) -> None:
        bpy = _ensure_bpy()

        load_mesh_file(args["input"])

        meshes = [o for o in bpy.data.objects if o.type == "MESH"]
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
                _pack_for_objects(bpy, [obj], pack_kwargs)
                if ui_widget is not None:
                    ui_widget.set_progress((idx + 1) / total)
                    ui_widget.log(f"pack 완료: {obj.name}")
        else:
            _pack_for_objects(bpy, meshes, pack_kwargs)
            if ui_widget is not None:
                ui_widget.set_progress(1.0)
                ui_widget.log(f"pack 완료: {len(meshes)}개 메시 합쳐서 처리")

        save_mesh_file(args["output"])


def _pack_for_objects(bpy, objects, pack_kwargs: dict) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(**pack_kwargs)
    bpy.ops.object.mode_set(mode="OBJECT")
