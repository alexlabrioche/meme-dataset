from __future__ import annotations

import argparse
import json
from pathlib import Path

from db.repo import MemeRepository
from pipeline.analyze import analyze_image
from pipeline.preprocess import normalize_image
from review.quality_rules import RulesConfig
from utils.hashing import sha256_file
from utils.image_io import get_image_metadata, iter_image_files


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_paths(root: Path) -> dict[str, Path]:
    return {
        "raw": root / "data" / "raw",
        "processed": root / "data" / "processed",
        "db": root / "data" / "db" / "memes.sqlite",
        "exports": root / "data" / "exports",
        "schema": root / "python" / "src" / "db" / "schema.sql",
    }


def ensure_layout(paths: dict[str, Path]) -> None:
    paths["raw"].mkdir(parents=True, exist_ok=True)
    paths["processed"].mkdir(parents=True, exist_ok=True)
    paths["db"].parent.mkdir(parents=True, exist_ok=True)
    paths["exports"].mkdir(parents=True, exist_ok=True)


def cmd_init_db(args: argparse.Namespace) -> None:
    root = repo_root()
    paths = default_paths(root)
    ensure_layout(paths)

    repo = MemeRepository(db_path=Path(args.db_path or paths["db"]), schema_path=paths["schema"])
    try:
        repo.init_db()
    finally:
        repo.close()

    print(f"Database initialized at {Path(args.db_path or paths['db'])}")


def cmd_scan(args: argparse.Namespace) -> None:
    root = repo_root()
    paths = default_paths(root)
    ensure_layout(paths)

    db_path = Path(args.db_path or paths["db"])
    raw_dir = Path(args.raw_dir or paths["raw"])
    processed_dir = Path(args.processed_dir or paths["processed"])

    repo = MemeRepository(db_path=db_path, schema_path=paths["schema"])
    repo.init_db()

    inserted = 0
    updated = 0
    unchanged = 0

    try:
        for file_path in iter_image_files(raw_dir):
            meta = get_image_metadata(file_path)
            payload = {
                "file_path": str(file_path.relative_to(root)),
                "sha256": sha256_file(file_path),
                "file_size": int(meta["file_size"]),
                "width": meta["width"],
                "height": meta["height"],
            }
            result = repo.upsert_image(**payload)
            if args.normalize:
                normalize_image(file_path, raw_dir, processed_dir)

            match result["status"]:
                case "inserted":
                    inserted += 1
                case "updated":
                    updated += 1
                case _:
                    unchanged += 1
    finally:
        repo.close()

    print(f"Scan completed: inserted={inserted}, updated={updated}, unchanged={unchanged}")


def cmd_analyze(args: argparse.Namespace) -> None:
    root = repo_root()
    paths = default_paths(root)
    ensure_layout(paths)

    db_path = Path(args.db_path or paths["db"])
    repo = MemeRepository(db_path=db_path, schema_path=paths["schema"])
    repo.init_db()

    rules = RulesConfig(
        ocr_min_confidence=float(args.ocr_min_confidence),
        max_tags=int(args.max_tags),
    )

    run_id = repo.create_run("analyze", status="running")
    processed = 0

    try:
        images = repo.list_images_for_analysis(force=args.force, limit=args.limit)
        for row in images:
            image_path = root / row["file_path"]
            if not image_path.exists():
                continue

            analysis = analyze_image(
                image_path,
                image_height=row["height"],
                rules=rules,
            )
            repo.store_analysis(int(row["id"]), analysis)
            processed += 1

        repo.finish_run(run_id, status="ok", notes=f"processed={processed}")
    except Exception as exc:
        repo.finish_run(run_id, status="error", notes=str(exc))
        raise
    finally:
        repo.close()

    print(f"Analyze completed: processed={processed}")


def cmd_export(args: argparse.Namespace) -> None:
    root = repo_root()
    paths = default_paths(root)
    ensure_layout(paths)

    db_path = Path(args.db_path or paths["db"])
    exports_dir = Path(args.exports_dir or paths["exports"])
    exports_dir.mkdir(parents=True, exist_ok=True)

    dataset_file = exports_dir / "dataset.jsonl"
    review_file = exports_dir / "review_candidates.jsonl"
    vocab_file = exports_dir / "tags_vocab.json"

    repo = MemeRepository(db_path=db_path, schema_path=paths["schema"])
    repo.init_db()

    try:
        records = repo.export_records()
        review = repo.review_candidates()
        vocab = repo.tags_vocab()
    finally:
        repo.close()

    with dataset_file.open("w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    with review_file.open("w", encoding="utf-8") as f:
        for record in review:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    vocab_file.write_text(json.dumps(vocab, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Export completed: {dataset_file}, {review_file}, {vocab_file}")


def cmd_all(args: argparse.Namespace) -> None:
    cmd_init_db(args)
    cmd_scan(args)
    cmd_analyze(args)
    cmd_export(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Meme dataset builder (phase 1)")
    parser.add_argument("--db-path", default=None, help="SQLite path (default: data/db/memes.sqlite)")
    parser.add_argument("--raw-dir", default=None, help="Raw images directory (default: data/raw)")
    parser.add_argument(
        "--processed-dir",
        default=None,
        help="Processed images directory (default: data/processed)",
    )
    parser.add_argument("--exports-dir", default=None, help="Exports directory (default: data/exports)")

    subparsers = parser.add_subparsers(dest="command", required=True)

    init_db_parser = subparsers.add_parser("init-db", help="Initialize SQLite schema")
    init_db_parser.set_defaults(func=cmd_init_db)

    scan_parser = subparsers.add_parser("scan", help="Scan raw images and upsert metadata")
    scan_parser.add_argument("--normalize", action="store_true", help="Copy inputs into data/processed")
    scan_parser.set_defaults(func=cmd_scan)

    analyze_parser = subparsers.add_parser("analyze", help="Run automatic analysis")
    analyze_parser.add_argument("--force", action="store_true", help="Re-analyze all images")
    analyze_parser.add_argument("--limit", type=int, default=None, help="Max number of images to analyze")
    analyze_parser.add_argument("--ocr-min-confidence", type=float, default=0.6)
    analyze_parser.add_argument("--max-tags", type=int, default=12)
    analyze_parser.set_defaults(func=cmd_analyze)

    export_parser = subparsers.add_parser("export", help="Export dataset and review candidates")
    export_parser.set_defaults(func=cmd_export)

    all_parser = subparsers.add_parser("all", help="init-db -> scan -> analyze -> export")
    all_parser.add_argument("--normalize", action="store_true")
    all_parser.add_argument("--force", action="store_true")
    all_parser.add_argument("--limit", type=int, default=None)
    all_parser.add_argument("--ocr-min-confidence", type=float, default=0.6)
    all_parser.add_argument("--max-tags", type=int, default=12)
    all_parser.set_defaults(func=cmd_all)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
