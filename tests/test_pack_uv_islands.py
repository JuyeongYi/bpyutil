import argparse

import pytest


@pytest.mark.bpy
def test_load_save_fbx_round_trip(cube_fbx, tmp_path):
    bpy = pytest.importorskip("bpy")
    from bpyutil.commands.pack_uv_islands import load_mesh_file, save_mesh_file

    load_mesh_file(cube_fbx)
    meshes_before = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(meshes_before) >= 1

    out = tmp_path / "out.fbx"
    save_mesh_file(str(out))
    assert out.exists()


@pytest.mark.bpy
def test_load_save_obj_round_trip(cube_obj, tmp_path):
    bpy = pytest.importorskip("bpy")
    from bpyutil.commands.pack_uv_islands import load_mesh_file, save_mesh_file

    load_mesh_file(cube_obj)
    assert any(o.type == "MESH" for o in bpy.data.objects)

    out = tmp_path / "out.obj"
    save_mesh_file(str(out))
    assert out.exists()


def test_load_unsupported_extension_raises():
    from bpyutil.commands.pack_uv_islands import load_mesh_file
    from bpyutil.errors import UnsupportedFormatError

    with pytest.raises(UnsupportedFormatError):
        load_mesh_file("foo.blend")


def test_load_missing_file_raises():
    from bpyutil.commands.pack_uv_islands import load_mesh_file
    from bpyutil.errors import InputNotFoundError

    with pytest.raises(InputNotFoundError):
        load_mesh_file("does_not_exist.fbx")


def test_register_cli_defines_all_flags():
    from bpyutil.commands.pack_uv_islands import PackUVIslands

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="subcommand")
    PackUVIslands.register_cli(subparsers)

    parsed = parser.parse_args(
        [
            "pack_uv_islands",
            "-i",
            "in.fbx",
            "-o",
            "out.fbx",
            "--all-together",
            "--udim-source",
            "ACTIVE_UDIM",
            "--no-rotate",
            "--rotate-method",
            "CARDINAL",
            "--no-scale",
            "--merge-overlap",
            "--margin-method",
            "ADD",
            "--margin",
            "0.05",
            "--pin",
            "--pin-method",
            "SCALE",
            "--shape-method",
            "CONVEX",
        ]
    )
    assert parsed.input == "in.fbx"
    assert parsed.output == "out.fbx"
    assert parsed.mode == "all_together"
    assert parsed.udim_source == "ACTIVE_UDIM"
    assert parsed.rotate is False
    assert parsed.rotate_method == "CARDINAL"
    assert parsed.scale is False
    assert parsed.merge_overlap is True
    assert parsed.margin_method == "ADD"
    assert parsed.margin == 0.05
    assert parsed.pin is True
    assert parsed.pin_method == "SCALE"
    assert parsed.shape_method == "CONVEX"


def test_register_cli_defaults():
    from bpyutil.commands.pack_uv_islands import PackUVIslands

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="subcommand")
    PackUVIslands.register_cli(subparsers)

    parsed = parser.parse_args(["pack_uv_islands", "-i", "in.fbx", "-o", "out.fbx"])
    assert parsed.mode == "per_mesh"
    assert parsed.udim_source == "CLOSEST_UDIM"
    assert parsed.rotate is True
    assert parsed.rotate_method == "ANY"
    assert parsed.scale is True
    assert parsed.merge_overlap is False
    assert parsed.margin_method == "SCALED"
    assert parsed.margin == 0.001
    assert parsed.pin is False
    assert parsed.pin_method == "LOCKED"
    assert parsed.shape_method == "CONCAVE"


def test_help_text_from_docstring():
    from bpyutil.commands.pack_uv_islands import PackUVIslands

    text = PackUVIslands.help_text()
    assert "UV" in text
    assert "pack" in text.lower()


@pytest.mark.bpy
def test_execute_per_mesh_fbx(cube_fbx, tmp_path):
    from bpyutil.commands.pack_uv_islands import PackUVIslands

    out = tmp_path / "packed.fbx"
    args = {
        "input": cube_fbx,
        "output": str(out),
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
    PackUVIslands().execute(args, None)
    assert out.exists()


@pytest.mark.bpy
def test_execute_all_together_obj(cube_obj, tmp_path):
    from bpyutil.commands.pack_uv_islands import PackUVIslands

    out = tmp_path / "packed.obj"
    args = {
        "input": cube_obj,
        "output": str(out),
        "mode": "all_together",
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
    PackUVIslands().execute(args, None)
    assert out.exists()
