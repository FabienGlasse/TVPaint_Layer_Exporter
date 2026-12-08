"""Local deployment checks and evidence collection for TVPaint Layer Exporter."""
import argparse
from datetime import datetime
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import threading
import time
import traceback

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))
from compare_png import compare


def digest(path):
    with Path(path).open("rb") as stream:
        checksum = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()


def save_report(folder, report):
    statuses = [row["status"] for row in report["checks"]]
    report["status"] = next((state for state in ("FAIL", "BLOCKED", "REVIEW", "MANUAL") if state in statuses), "PASS")
    temporary = folder / "compatibility-report.tmp"
    temporary.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(folder / "compatibility-report.json")
    lines = ["# TVPaint compatibility report", "", f"Overall result — {report['status']}", "",
             "## Environment", "", "~~~json", json.dumps(report["environment"], indent=2), "~~~", "",
             "## Checks", ""]
    for row in report["checks"]:
        lines.extend([f"### {row['id']} — {row['status']}", "", row["expected"], "", row["actual"], ""])
        if row.get("evidence"):
            lines.extend([f"[View evidence]({row['evidence'].replace(chr(92), '/')})", ""])
    (folder / "Compatibility Report.md").write_text("\n".join(lines), encoding="utf-8")


def add_check(folder, report, check_id, status, expected, actual, **details):
    row = dict(id=check_id, status=status, expected=expected, actual=str(actual), **details)
    report["checks"].append(row)
    save_report(folder, report)
    print(f"[{status}] {check_id} — {actual}", flush=True)


def annotate(args):
    folder = args.report.resolve()
    report = json.loads((folder / "compatibility-report.json").read_text(encoding="utf-8"))
    check = next((row for row in report["checks"] if row["id"] == args.note), None)
    if check is None or not args.actual or not args.status:
        raise ValueError("Choose an existing check ID, --status and --actual.")
    evidence = ""
    if args.evidence:
        source = args.evidence.resolve()
        destination = folder / "evidence"
        destination.mkdir(exist_ok=True)
        target = destination / (datetime.now().strftime("%H%M%S_%f_") + source.name)
        shutil.copy2(source, target)
        evidence = str(target.relative_to(folder))
    report.setdefault("observation_history", []).append(dict(check))
    check.update(status=args.status, actual=args.actual, evidence=evidence)
    save_report(folder, report)
    print(folder / "Compatibility Report.md")


def run(args):
    folder = KIT / "Results" / datetime.now().strftime("Run_%Y%m%d_%H%M%S_%f")
    folder.mkdir(parents=True)
    report = dict(schema=1, checks=[], environment=dict(
        windows=platform.platform(), architecture=platform.machine(),
        python=sys.version, python_executable=sys.executable, app=str(args.app.resolve()),
        logical_processors=os.cpu_count(), expected_tvpaint=args.expected_version))
    print(f"Results folder — {folder}", flush=True)
    try:
        baseline = json.loads((KIT / "reference.json").read_text(encoding="utf-8"))
        for filename, expected_hash in baseline["inventory"].items():
            actual_path = KIT / filename
            if not actual_path.is_file() or digest(actual_path) != expected_hash:
                raise ValueError(f"Test kit file is missing or changed: {filename}")
        add_check(folder, report, "kit", "PASS", "Reference kit matches its recorded files.", "Kit inventory verified.")
        differences = [name for name, expected in baseline["app_files"].items()
                       if not (args.app / name).is_file() or digest(args.app / name) != expected]
        add_check(folder, report, "build", "FAIL" if differences else "PASS",
                  f"Application build {baseline['app_version']}.",
                  "Different or missing files: " + ", ".join(differences) if differences else "Application files match the release.")
        sys.path.insert(0, str(args.app.resolve()))
        from export_layers import TVPaint, export, transport_path
        from export_options import Options, plan
        for name in ("pytvpaint", "websocket-client"):
            try:
                report["environment"][name] = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                report["environment"][name] = "missing"
        marker = args.app / "installation.json"
        if marker.exists():
            installation = json.loads(marker.read_text(encoding="utf-8"))
            bridge = installation.get("bridge", {})
            bridge_path = Path(bridge.get("path", ""))
            report["environment"]["bridge"] = dict(
                path=str(bridge_path), sha256=digest(bridge_path) if bridge_path.is_file() else "missing",
                recorded_sha256=bridge.get("sha256"), tvpaint_exe=bridge.get("tvpaint_exe"))
            actual_bridge = report["environment"]["bridge"]["sha256"]
            if bridge.get("sha256"):
                add_check(folder, report, "bridge-file",
                          "PASS" if actual_bridge == bridge["sha256"] else "FAIL",
                          "Installed bridge matches the installation record.",
                          f"{bridge_path} — {actual_bridge}")
            else:
                add_check(folder, report, "bridge-file", "MANUAL", "Identify the installed bridge and checksum.",
                          "The installation record contains no bridge checksum.")
        else:
            add_check(folder, report, "bridge-file", "MANUAL", "Identify the installed bridge and checksum.",
                      "No installation record. Record the host executable and bridge path manually.")
        api = TVPaint()
        info = api.inspect()
        report["environment"]["tvpaint"] = info["version"]
        version = str(info["version"][1])
        add_check(folder, report, "host-version", "PASS" if version == args.expected_version else "FAIL",
                  f"TVPaint {args.expected_version}.", "Connected to TVPaint " + version)
        current_scene = Path(info["project_path"])
        actual_layers = [{key: layer.get(key) for key in ("name", "visible", "colour_index", "colour_rgb", "colour_name")}
                         for layer in info["layers"] if not layer.get("is_folder")]
        if (current_scene.name != "Forest_Shot_010.tvpp" or not current_scene.is_file() or
                digest(current_scene) != baseline["scene_sha256"] or actual_layers != baseline["layers"] or
                any(info.get(key) != baseline["scene"][key] for key in baseline["scene"])):
            raise ValueError("Open the kit's unchanged scene/Forest_Shot_010.tvpp before running exports.")
        add_check(folder, report, "scene", "PASS", "Reference scene, range, dimensions, colours and layer order match.",
                  "Verified the saved sample. Export checks will write only inside this Results folder.")
        if differences or version != args.expected_version:
            raise ValueError("Resolve the build/version mismatch before interpreting render differences.")
        original = api.snapshot()
        selected = [layer["id"] for layer in info["layers"] if layer["visible"] and not layer.get("is_folder")]
        cases = json.loads((KIT / "cases.json").read_text(encoding="utf-8"))
        for case in cases:
            check_id = case["id"]
            options = Options(**case["options"])
            options.layer_ids = [layer["id"] for layer in info["layers"] if layer["name"] in case["layers"]] if case.get("layers") else selected
            destination = folder / check_id
            print(f"Exporting {check_id}…", flush=True)
            start = time.monotonic()
            try:
                export(api, destination, options=options, expected=info)
                elapsed = time.monotonic() - start
                manifest = json.loads((destination / "export_manifest.json").read_text(encoding="utf-8"))
                expected_files = baseline["cases"][check_id]["files"]
                if set(manifest["files"]) != set(expected_files):
                    raise ValueError("Exported filenames differ from the reference.")
                comparisons = {}
                for relative in expected_files:
                    actual = destination / relative
                    reference = KIT / "baseline" / check_id / relative
                    difference = actual.with_name(actual.stem + "_DIFFERENCE.png")
                    comparisons[relative] = compare(actual, reference, difference)
                verdicts = [result["verdict"] for result in comparisons.values()]
                status = "FAIL" if "FAIL" in verdicts else "REVIEW" if "REVIEW" in verdicts else "PASS"
                add_check(folder, report, check_id, status, "Reference filenames and RGBA pixels.",
                          f"{len(comparisons)} images checked in {elapsed:.2f}s.", comparisons=comparisons)
            except Exception as exc:
                add_check(folder, report, check_id, "FAIL", "Complete export with matching images.", exc)
            restored = api.snapshot() == original and api.inspect() == info
            add_check(folder, report, check_id + "-restore", "PASS" if restored else "FAIL",
                      "Original layer, frame, visibility and export settings restored.", restored)
            if not restored:
                raise RuntimeError("Scene restoration differs. Further export tests stopped.")
        for image_format in ("PNG", "TIFF"):
            destination = folder / ("resume-" + image_format.lower())
            stop = threading.Event()
            print(f"Checking cancellation and resume for {image_format}…", flush=True)
            try:
                try:
                    export(api, destination, stop, options=Options(
                        layer_ids=selected[:1], first=1, last=3, image_format=image_format),
                        expected=info, on_progress=lambda event: stop.set() if event["completed"] >= 1 else None)
                except InterruptedError:
                    pass
                else:
                    raise RuntimeError("Cancellation did not stop the export.")
                saved = json.loads((destination / "export_manifest.json").read_text(encoding="utf-8"))
                original_files = {relative: (destination / relative).stat().st_mtime_ns for relative in saved["files"]}
                time.sleep(1.1)  # TIFF saves can embed a new second in their DateTime tag.
                export(api, destination, resume=True, expected=info)
                assert all((destination / relative).stat().st_mtime_ns == stamp for relative, stamp in original_files.items())
                add_check(folder, report, "resume-" + image_format.lower(), "PASS",
                          "Resume completes and preserves existing images.", "Cancellation/resume passed.")
            except Exception as exc:
                add_check(folder, report, "resume-" + image_format.lower(), "FAIL",
                          "Resume completes and preserves existing images.", exc,
                          known_reference_issue=image_format == "TIFF")
            if api.snapshot() != original or api.inspect() != info:
                raise RuntimeError("Resume test did not restore the original scene.")
        if args.folders:
            if not version.startswith("12."):
                add_check(folder, report, "folders", "BLOCKED", "TVPaint 12 folder divider check.", "Host has no folder layers.")
            else:
                folder_id = api.g.tv_layer_create("QA folder", layer_type=0)
                api.g.tv_layer_display_set(folder_id, False)
                info = api.inspect()
                entry = next(layer for layer in info["layers"] if layer["id"] == folder_id)
                task = plan(info, folder / "folder-plan")
                correct = entry.get("is_folder") and not entry["visible"] and folder_id not in task["options"]["layer_ids"]
                api.g.tv_layer_set(original["layer"])
                api.g.tv_layer_image(original["frame"])
                api.send("tv_SaveProject", transport_path(folder) + "/Folder_review.tvpp", handle_string=False)
                add_check(folder, report, "folders", "PASS" if correct else "FAIL",
                          "Hidden folder appears in inspection and is excluded from image exports.",
                          "Saved Folder_review.tvpp for the visual check.")
        else:
            add_check(folder, report, "folders", "MANUAL", "Hidden folder divider is visible and unselectable.",
                      "Rerun with --folders on TVPaint 12 to generate the folder review project.")
        for check in baseline["ui_checks"]:
            add_check(folder, report, check["id"], "MANUAL", check["expected"],
                      "Requires observation of the real exporter window. See EXPECTED.md.")
    except Exception as exc:
        (folder / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        add_check(folder, report, "runner", "BLOCKED", "Complete the configured checks.", exc)
    save_report(folder, report)
    print(f"Report — {folder / 'Compatibility Report.md'}", flush=True)
    return 1 if report["status"] in ("FAIL", "BLOCKED") else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", type=Path, default=Path(os.environ.get("LOCALAPPDATA", ".")) / "TVPaintLayerExporter")
    parser.add_argument("--expected-version", default="12.1.0")
    parser.add_argument("--folders", action="store_true", help="Create a folder in the disposable sample and save a review copy.")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--note", help="Existing check ID to annotate.")
    parser.add_argument("--status", choices=("PASS", "FAIL", "BLOCKED", "REVIEW"))
    parser.add_argument("--actual")
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    if args.note:
        if not args.report:
            parser.error("--note requires --report")
        annotate(args)
        return 0
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
