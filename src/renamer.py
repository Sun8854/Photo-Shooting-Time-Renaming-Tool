"""Core logic for photo EXIF-based renaming."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Iterable
import re

import exifread
from PIL import ExifTags, Image


EXIF_DATETIME_TAG = {v: k for k, v in ExifTags.TAGS.items()}.get("DateTimeOriginal")


@dataclass
class RenamePlan:
    source: Path
    target: Path
    taken_at: Optional[datetime]
    reason: str
    will_rename: bool

def read_exif_datetime(path: Path) -> Optional[datetime]:
    """Return DateTimeOriginal from EXIF if present."""

    # 1. Try Pillow (fastest for JPG/TIFF)
    if EXIF_DATETIME_TAG is not None:
        try:
            with Image.open(path) as img:
                exif = img.getexif()
                if exif:
                    raw_value = exif.get(EXIF_DATETIME_TAG)
                    if raw_value:
                        return datetime.strptime(str(raw_value), "%Y:%m:%d %H:%M:%S")
        except Exception:
            pass

    # 2. Try ExifRead (better for RAW files like CR3)
    try:
        with open(path, "rb") as f:
            tags = exifread.process_file(f, details=False, stop_tag="DateTimeOriginal")
            
            # Try standard EXIF tag
            raw_value = tags.get("EXIF DateTimeOriginal")
            if not raw_value:
                # Fallback to Image tag
                raw_value = tags.get("Image DateTime")
            if raw_value:
                return datetime.strptime(str(raw_value), "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass

    # 3. Fallback: Regex search in binary data (works for many RAW formats including CR3)
    try:
        with open(path, "rb") as f:
            # Read first 2MB, usually enough for metadata
            header = f.read(2 * 1024 * 1024)
            # Look for standard EXIF date format: YYYY:MM:DD HH:MM:SS
            match = re.search(br"(\d{4}:\d{2}:\d{2} \d{2}:\d{2}:\d{2})", header)
            if match:
                date_str = match.group(1).decode("ascii")
                return datetime.strptime(date_str, "%Y:%m:%d %H:%M:%S")
    except Exception:
        pass

    return None
    return None


def build_target_name(taken_at: datetime, extension: str, duplicate_counter: int) -> str:
    """Create a timestamp-based filename with optional numeric suffix."""

    base = taken_at.strftime("%Y%m%d_%H%M%S")
    suffix = f"_{duplicate_counter}" if duplicate_counter else ""
    return f"{base}{suffix}{extension.lower()}"


def plan_files(paths: Iterable[Path]) -> List[RenamePlan]:
    """Plan renames for a list of files."""

    plans: List[RenamePlan] = []
    duplicates: Dict[str, int] = {}

    for path in sorted(paths):
        if not path.is_file():
            continue

        extension = path.suffix.lower()
        if extension not in {".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff", ".cr3"}:
            plans.append(
                RenamePlan(
                    source=path,
                    target=path,
                    taken_at=None,
                    reason="跳过：不支持的文件格式",
                    will_rename=False,
                )
            )
            continue

        taken_at = read_exif_datetime(path)
        if not taken_at:
            plans.append(
                RenamePlan(
                    source=path,
                    target=path,
                    taken_at=None,
                    reason="缺少拍摄时间（EXIF）",
                    will_rename=False,
                )
            )
            continue

        duplicates_key = taken_at.strftime("%Y%m%d_%H%M%S")
        duplicates[duplicates_key] = duplicates.get(duplicates_key, 0)
        candidate_name = build_target_name(taken_at, extension, duplicates[duplicates_key])
        duplicates[duplicates_key] += 1

        target = path.with_name(candidate_name)
        if target.exists() and target.resolve() != path.resolve():
            plans.append(
                RenamePlan(
                    source=path,
                    target=target,
                    taken_at=taken_at,
                    reason="跳过：目标文件名已存在",
                    will_rename=False,
                )
            )
            continue

        plans.append(
            RenamePlan(
                source=path,
                target=target,
                taken_at=taken_at,
                reason="准备重新命名",
                will_rename=True,
            )
        )

    return plans


def plan_directory(directory: Path) -> List[RenamePlan]:
    """Plan renames for all image files in a directory."""
    return plan_files(directory.iterdir())


def apply_renames(plans: List[RenamePlan]) -> List[RenamePlan]:
    """Rename files based on prepared plans and return updated results."""

    results: List[RenamePlan] = []

    for plan in plans:
        if not plan.will_rename:
            results.append(plan)
            continue

        try:
            plan.source.rename(plan.target)
            results.append(
                RenamePlan(
                    source=plan.source,
                    target=plan.target,
                    taken_at=plan.taken_at,
                    reason="已完成重新命名",
                    will_rename=False,
                )
            )
        except Exception as exc:  # pragma: no cover - OS errors vary
            results.append(
                RenamePlan(
                    source=plan.source,
                    target=plan.target,
                    taken_at=plan.taken_at,
                    reason=f"失败：{exc}",
                    will_rename=False,
                )
            )

    return results
