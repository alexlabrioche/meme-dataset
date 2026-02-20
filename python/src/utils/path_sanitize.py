from __future__ import annotations

import os
import re
import sqlite3
import unicodedata
import uuid
from dataclasses import dataclass
from pathlib import Path


@dataclass
class SanitizeSummary:
    raw_renamed: int
    processed_renamed: int
    db_rows_updated: int


def _slugify(value: str, *, fallback: str = "item") -> str:
    ascii_value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_value).strip("-").lower()
    return slug or fallback


def _sanitize_name(name: str, *, is_dir: bool) -> str:
    if name.startswith("."):
        return name

    if is_dir:
        return _slugify(name, fallback="dir")

    suffix = Path(name).suffix.lower()
    stem = name[: -len(suffix)] if suffix else name
    stem_slug = _slugify(stem, fallback="file")
    return f"{stem_slug}{suffix}"


def _same_file(path_a: Path, path_b: Path) -> bool:
    try:
        return path_a.exists() and path_b.exists() and os.path.samefile(path_a, path_b)
    except Exception:
        return False


def _choose_target(src: Path, desired_name: str, *, is_dir: bool) -> Path:
    if desired_name == src.name:
        return src

    suffix = "" if is_dir else src.suffix.lower()
    stem = desired_name if is_dir else desired_name[: -len(suffix)] if suffix else desired_name

    candidate = src.with_name(desired_name)
    index = 2
    while candidate.exists() and not _same_file(src, candidate):
        next_name = f"{stem}-{index}{suffix}"
        candidate = src.with_name(next_name)
        index += 1
    return candidate


def _rename_path(src: Path, dst: Path) -> Path:
    if src == dst:
        return src

    if _same_file(src, dst):
        # Case-only rename on case-insensitive file systems.
        tmp = src.with_name(f".tmp-rename-{uuid.uuid4().hex}")
        src.rename(tmp)
        tmp.rename(dst)
        return dst

    src.rename(dst)
    return dst


def _inode_map(root: Path) -> dict[tuple[int, int], str]:
    mapping: dict[tuple[int, int], str] = {}
    if not root.exists():
        return mapping

    for path in root.rglob("*"):
        if not path.is_file():
            continue
        stat = path.stat()
        key = (int(stat.st_dev), int(stat.st_ino))
        mapping[key] = path.relative_to(root).as_posix()
    return mapping


def _rename_tree(root: Path) -> list[tuple[str, str]]:
    if not root.exists():
        return []

    operations: list[tuple[str, str]] = []
    for current_root, dir_names, file_names in os.walk(root, topdown=False):
        current = Path(current_root)

        for file_name in sorted(file_names):
            src = current / file_name
            desired = _sanitize_name(file_name, is_dir=False)
            dst = _choose_target(src, desired, is_dir=False)
            final = _rename_path(src, dst)
            if final != src:
                operations.append(
                    (
                        src.relative_to(root).as_posix(),
                        final.relative_to(root).as_posix(),
                    )
                )

        for dir_name in sorted(dir_names):
            src = current / dir_name
            desired = _sanitize_name(dir_name, is_dir=True)
            dst = _choose_target(src, desired, is_dir=True)
            final = _rename_path(src, dst)
            if final != src:
                operations.append(
                    (
                        src.relative_to(root).as_posix(),
                        final.relative_to(root).as_posix(),
                    )
                )

    return operations


def _build_file_mapping_from_inode(before: dict[tuple[int, int], str], after: dict[tuple[int, int], str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for inode, old_rel in before.items():
        new_rel = after.get(inode)
        if new_rel is None:
            continue
        if old_rel != new_rel:
            mapping[old_rel] = new_rel
    return mapping


def _update_db_paths(db_path: Path, file_mapping: dict[str, str]) -> int:
    if not file_mapping:
        return 0

    conn = sqlite3.connect(str(db_path))
    try:
        updated = 0
        for old_rel, new_rel in file_mapping.items():
            old_repo_path = f"data/raw/{old_rel}"
            new_repo_path = f"data/raw/{new_rel}"
            cursor = conn.execute(
                """
                UPDATE images
                SET file_path = ?, updated_at = CURRENT_TIMESTAMP
                WHERE file_path = ?
                """,
                (new_repo_path, old_repo_path),
            )
            updated += cursor.rowcount
        conn.commit()
        return updated
    finally:
        conn.close()


def sanitize_dataset_paths(
    *,
    raw_root: Path,
    processed_root: Path,
    db_path: Path,
    update_db: bool = True,
) -> SanitizeSummary:
    raw_before = _inode_map(raw_root)
    raw_operations = _rename_tree(raw_root)
    raw_after = _inode_map(raw_root)

    processed_operations = _rename_tree(processed_root)

    raw_file_mapping = _build_file_mapping_from_inode(raw_before, raw_after)
    db_rows_updated = _update_db_paths(db_path, raw_file_mapping) if update_db else 0

    return SanitizeSummary(
        raw_renamed=len(raw_operations),
        processed_renamed=len(processed_operations),
        db_rows_updated=db_rows_updated,
    )
