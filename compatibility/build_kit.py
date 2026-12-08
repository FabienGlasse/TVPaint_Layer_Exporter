"""Build a separate compatibility ZIP from reviewed TVPaint 11 reference exports."""
import argparse
import configparser
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(scene, baseline):
    config = configparser.ConfigParser()
    config.read(ROOT / "exporter/version.ini")
    version = config["app"]["version"]
    staging = tempfile.TemporaryDirectory(prefix=f"compatibility_{version}_", dir=ROOT / "output")
    target = Path(staging.name)
    for name in ("check_configuration.py", "compare_png.py", "Run Compatibility.bat", "cases.json", "README.md", "EXPECTED.md"):
        shutil.copy2(SOURCE / name, target / name)
    (target / "scene").mkdir()
    shutil.copy2(scene, target / "scene/Forest_Shot_010.tvpp")
    reference = dict(app_version=version, scene_sha256=digest(scene), cases={}, inventory={})
    cases = json.loads((SOURCE / "cases.json").read_text(encoding="utf-8"))
    for case in cases:
        manifest_path = baseline / case["id"] / "export_manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        if manifest["status"] != "complete" or manifest.get("restore_errors"):
            raise ValueError(f"Reference case did not finish cleanly: {case['id']}")
        reference["cases"][case["id"]] = dict(files=manifest["files"], host=manifest["version"],
                                              options=manifest["options"], seconds=manifest["elapsed_seconds"])
        reference["layers"] = [{key: layer.get(key) for key in ("name", "visible", "colour_index", "colour_rgb", "colour_name")}
                               for layer in manifest["source_stack"] if not layer.get("is_folder")]
        reference["scene"] = {key: manifest[key] for key in ("width", "height", "fps", "start", "end", "frame_offset", "clip_name")}
        for relative, expected in manifest["files"].items():
            source = baseline / case["id"] / relative
            if digest(source) != expected:
                raise ValueError(f"Reference image changed: {source}")
            destination = target / "baseline" / case["id"] / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
    reference["app_files"] = {name: digest(ROOT / "exporter" / name) for name in (
        "export_layers.py", "export_options.py", "exporter_ui.py", "colour_names.py",
        "ui_help.py", "updater.py", "version.ini", "requirements.txt")}
    reference["ui_checks"] = [
        dict(id="ui-modes", expected="AUTO, LAYER COLORS, MANUAL appear in that order. Active mode is orange."),
        dict(id="ui-folders", expected="QA folder appears as a hidden, unselectable divider in Layer stack."),
        dict(id="ui-colours", expected="Colour groups and Layer stack occupy separate, equally sized scrolling panes. Group naming previews are grey."),
        dict(id="ui-naming", expected="Use custom names has colour swatches, compact rows, grey filename previews, inline duplicate validation and a scrollbar only when required."),
        dict(id="ui-manual", expected="Manual Mode keeps one folder across exports. Duplicate names offer an explicit Overwrite layers action."),
        dict(id="ui-layout", expected="The footer buttons remain reachable at the minimum window size and the application launches in Auto Mode.")
    ]
    reference["inventory"] = {str(path.relative_to(target)).replace("\\", "/"): digest(path)
                              for path in target.rglob("*") if path.is_file()}
    (target / "reference.json").write_text(json.dumps(reference, indent=2), encoding="utf-8")
    archive = ROOT / "dist" / f"TVPaint_Layer_Exporter_{version}_Compatibility.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as package:
        for path in target.rglob("*"):
            if path.is_file():
                package.write(path, str(path.relative_to(target)).replace("\\", "/"))
    print(archive)
    staging.cleanup()
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", required=True, type=Path)
    parser.add_argument("--baseline", required=True, type=Path)
    args = parser.parse_args()
    build(args.scene.resolve(), args.baseline.resolve())
