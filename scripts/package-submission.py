#!/usr/bin/env python3
"""
Build and validate the UCAS Software & System Security EX2A submission ZIP
strictly following Slide 3 of 实验 2 讲解 2026.pdf:

  <姓名>_<学号>_EX2A.zip
  └── <姓名>_<学号>_EX2A/
      ├── <姓名>_<学号>_ex2A_src/
      ├── <姓名>_<学号>_ex2A_play.mp4
      └── <姓名>_<学号>_ex2A_report.pdf   (or .docx)

Rules enforced:
- Standard unencrypted ZIP only (no encryption flag, testzip() passes).
- Exact top-level and second-level folder/file names and casing.
- No README.md, .git, __pycache__, core dumps, or temporary files inside ZIP.
- If report is PDF, verifies page count >= 4 via PyMuPDF.
- Outputs final SHA256 checksum for submission tracking.
"""

from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import fitz  # PyMuPDF


EXCLUDED_NAMES = {
    ".git",
    ".gitignore",
    ".gitkeep",
    "__pycache__",
    "README.md",
    "readme.md",
    "paste_image",
    "assets",
    ".DS_Store",
    "Thumbs.db",
    ".gdb_history",
}

EXCLUDED_SUFFIXES = {".tmp", ".bak", ".pyc", ".pyo", ".idb", ".i64", ".log"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def should_skip(path: Path) -> bool:
    if path.name in EXCLUDED_NAMES:
        return True
    if path.suffix.lower() in EXCLUDED_SUFFIXES:
        return True
    if path.name == "core" or path.name.startswith("core."):
        return True
    return False


def validate_zip(zip_path: Path, student_name: str, student_id: str, min_pages: int = 4) -> None:
    prefix = f"{student_name}_{student_id}"
    expected_root = f"{prefix}_EX2A"
    expected_src = f"{expected_root}/{prefix}_ex2A_src/"
    expected_video = f"{expected_root}/{prefix}_ex2A_play.mp4"
    expected_reports = {
        f"{expected_root}/{prefix}_ex2A_report.pdf",
        f"{expected_root}/{prefix}_ex2A_report.docx",
    }

    errors: list[str] = []

    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad is not None:
            errors.append(f"Corrupt ZIP entry detected: {bad}")

        infos = zf.infolist()
        names = [info.filename for info in infos]

        for info in infos:
            if info.flag_bits & 0x1:
                errors.append(f"Encrypted entry is forbidden: {info.filename}")
            if not info.filename.startswith(expected_root + "/"):
                errors.append(f"Entry outside expected root '{expected_root}/': {info.filename}")
            parts = [p for p in info.filename.split("/") if p]
            for part in parts:
                if part.lower() == "readme.md" or part == ".git":
                    errors.append(f"Forbidden file/dir inside submission ZIP: {info.filename}")

        has_src = any(n.startswith(expected_src) and not n.endswith("/") for n in names)
        has_video = expected_video in names
        found_reports = [n for n in names if n in expected_reports]

        if not has_src:
            errors.append(f"Missing files under required source dir: {expected_src}")
        if not has_video:
            errors.append(f"Missing required demo video: {expected_video}")
        if len(found_reports) != 1:
            errors.append(f"Expected exactly one report (.pdf or .docx) matching {expected_reports}, found: {found_reports}")

        # Verify PDF page count if PDF report present
        for rname in found_reports:
            if rname.endswith(".pdf"):
                pdf_bytes = zf.read(rname)
                doc = fitz.open(stream=pdf_bytes, filetype="pdf")
                pages = len(doc)
                doc.close()
                if pages < min_pages:
                    errors.append(f"Report PDF page count ({pages}) < required minimum ({min_pages})")
                else:
                    print(f"[CHECK] Report PDF pages : {pages} (>= {min_pages}) OK")

    if errors:
        for e in errors:
            print(f"[FAIL] {e}", file=sys.stderr)
        raise SystemExit(1)

    print(f"[PASS] ZIP compliance check succeeded: {zip_path}")
    print(f"[PASS] SHA256: {sha256_file(zip_path)}")


def build_zip(
    workspace_root: Path,
    student_name: str,
    student_id: str,
    report_path: Path,
    video_path: Path | None,
    out_dir: Path,
    dry_run: bool,
) -> Path:
    prefix = f"{student_name}_{student_id}"
    root_folder = f"{prefix}_EX2A"
    src_folder = f"{prefix}_ex2A_src"
    video_filename = f"{prefix}_ex2A_play.mp4"

    if not report_path.exists():
        raise SystemExit(f"ERROR: Report file not found: {report_path}")
    if report_path.suffix.lower() not in (".pdf", ".docx"):
        raise SystemExit(f"ERROR: Report must be .pdf or .docx, got: {report_path.suffix}")
    report_filename = f"{prefix}_ex2A_report{report_path.suffix.lower()}"

    src_root = workspace_root / "challenges"
    if not src_root.exists():
        raise SystemExit(f"ERROR: Challenge directory not found: {src_root}")

    if video_path is None:
        for candidate in (out_dir / video_filename, out_dir / root_folder / video_filename):
            if candidate.exists():
                video_path = candidate
                break

    if video_path is None or not video_path.exists():
        if not dry_run:
            raise SystemExit(
                f"ERROR: Demo video not found ({video_path}). Record {video_filename} first, "
                "or pass --dry-run to run packaging validation with a temporary placeholder."
            )

    out_dir.mkdir(parents=True, exist_ok=True)
    zip_name = f"{root_folder}{'_DRYRUN' if dry_run else ''}.zip"
    zip_path = out_dir / zip_name

    with tempfile.TemporaryDirectory() as tmp:
        stage_root = Path(tmp) / root_folder
        stage_src = stage_root / src_folder
        stage_src.mkdir(parents=True, exist_ok=True)

        # Copy src tree excluding forbidden/temp artifacts
        for item in src_root.rglob("*"):
            rel = item.relative_to(src_root)
            if any(should_skip(Path(p)) for p in rel.parts):
                continue
            dest = stage_src / rel
            if item.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(item, dest)

        # Copy report
        shutil.copy2(report_path, stage_root / report_filename)

        # Copy video (or create minimal placeholder during --dry-run only)
        if video_path is not None and video_path.exists():
            shutil.copy2(video_path, stage_root / video_filename)
        else:
            (stage_root / video_filename).write_bytes(b"DRY_RUN_PLACEHOLDER_NOT_FOR_SUBMISSION")

        # Write unencrypted standard ZIP
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for file_path in sorted(stage_root.rglob("*")):
                if file_path.is_file():
                    arcname = file_path.relative_to(Path(tmp)).as_posix()
                    zf.write(file_path, arcname=arcname)

    print(f"[BUILD] Created ZIP: {zip_path} ({zip_path.stat().st_size} bytes)")
    validate_zip(zip_path, student_name, student_id)
    return zip_path


def main() -> None:
    default_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(description="Build and validate EX2A submission ZIP.")
    parser.add_argument("--name", required=True, help="Student name (姓名)")
    parser.add_argument("--id", required=True, dest="student_id", help="Student ID (学号)")
    parser.add_argument(
        "--report",
        type=Path,
        default=default_root / "deliverables" / "朱首赫_2023K8009906029_ex2A_report.pdf",
        help="Path to final .pdf or .docx report",
    )
    parser.add_argument("--video", type=Path, default=None, help="Path to final ex2A_play.mp4")
    parser.add_argument("--out-dir", type=Path, default=default_root / "deliverables", help="Output directory")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Test packaging & ZIP validation with a temporary placeholder video (do NOT submit dry-run ZIP)",
    )
    parser.add_argument("--check-zip", type=Path, default=None, help="Validate an existing ZIP only")
    args = parser.parse_args()

    if args.check_zip:
        validate_zip(args.check_zip, args.name, args.student_id)
        return

    build_zip(
        workspace_root=default_root,
        student_name=args.name,
        student_id=args.student_id,
        report_path=args.report,
        video_path=args.video,
        out_dir=args.out_dir,
        dry_run=args.dry_run,
    )


if __name__ == "__main__":
    main()
