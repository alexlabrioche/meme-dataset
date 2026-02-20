from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

from db.repo import MemeRepository
from pipeline.analyze import analyze_image
from pipeline.clip_tags import ClipConfig, DEFAULT_CANDIDATE_LABELS
from pipeline.preprocess import normalize_image
from review.quality_rules import RulesConfig
from utils.hashing import sha256_file
from utils.image_io import get_image_metadata, iter_image_files
from utils.path_sanitize import sanitize_dataset_paths

LOGGER = logging.getLogger("meme_dataset")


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


def configure_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    noisy_loggers = (
        "httpx",
        "httpcore",
        "huggingface_hub",
        "filelock",
        "transformers",
        "urllib3",
    )
    for logger_name in noisy_loggers:
        logging.getLogger(logger_name).setLevel(logging.WARNING)


def load_clip_labels(labels_file: str | None) -> tuple[str, ...]:
    if not labels_file:
        return DEFAULT_CANDIDATE_LABELS

    path = Path(labels_file)
    if not path.exists():
        raise FileNotFoundError(f"CLIP labels file not found: {path}")

    if path.suffix.lower() == ".json":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("CLIP labels JSON must be an array of strings")
        labels = [str(item).strip() for item in raw if str(item).strip()]
    else:
        labels = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

    deduped: list[str] = []
    seen: set[str] = set()
    for label in labels:
        lowered = label.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        deduped.append(label)

    if not deduped:
        raise ValueError("CLIP labels file is empty after parsing")

    return tuple(deduped)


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
    normalized = 0
    bytes_before = 0
    bytes_after = 0

    try:
        for file_path in iter_image_files(raw_dir):
            raw_meta = get_image_metadata(file_path)
            processed_meta = {"width": raw_meta["width"], "height": raw_meta["height"]}
            if args.normalize:
                output_path = normalize_image(
                    file_path,
                    raw_dir,
                    processed_dir,
                    max_width=max(1, int(args.max_width)),
                    jpeg_quality=min(max(int(args.jpeg_quality), 1), 100),
                    webp_quality=min(max(int(args.webp_quality), 1), 100),
                )
                processed_meta = get_image_metadata(output_path)
                if output_path.exists():
                    normalized += 1
                    bytes_before += int(raw_meta["file_size"])
                    bytes_after += output_path.stat().st_size

            payload = {
                "file_path": str(file_path.relative_to(root)),
                "sha256": sha256_file(file_path),
                "file_size": int(raw_meta["file_size"]),
                "raw_width": raw_meta["width"],
                "raw_height": raw_meta["height"],
                "processed_width": processed_meta["width"],
                "processed_height": processed_meta["height"],
            }
            result = repo.upsert_image(**payload)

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
    if args.normalize:
        savings = bytes_before - bytes_after
        ratio = (savings / bytes_before) if bytes_before > 0 else 0.0
        print(
            "Processed completed: "
            f"normalized={normalized}, bytes_before={bytes_before}, "
            f"bytes_after={bytes_after}, savings={savings} ({ratio:.1%})"
        )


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
    clip_labels = load_clip_labels(args.clip_labels_file)
    clip_config = ClipConfig(
        model_name=str(args.clip_model),
        score_threshold=float(args.clip_score_threshold),
        top_k=max(1, int(args.clip_top_k)),
        candidate_labels=clip_labels,
    )

    run_id = repo.create_run("analyze", status="running")
    processed = 0
    skipped_missing = 0
    ocr_errors = 0
    total = 0

    try:
        images = repo.list_images_for_analysis(force=args.force, limit=args.limit)
        total = len(images)
        LOGGER.info(
            "Analyze started: total=%d force=%s limit=%s ocr_lang=%s clip_model=%s clip_labels=%d",
            total,
            args.force,
            args.limit,
            args.ocr_lang,
            clip_config.model_name,
            len(clip_config.candidate_labels),
        )
        started_at = time.perf_counter()

        for index, row in enumerate(images, start=1):
            image_path = root / row["file_path"]
            LOGGER.debug("Analyzing [%d/%d]: %s", index, total, row["file_path"])
            if not image_path.exists():
                skipped_missing += 1
                LOGGER.warning("Missing file [%d/%d]: %s", index, total, row["file_path"])
                continue

            item_started_at = time.perf_counter()
            analysis = analyze_image(
                image_path,
                image_height=row["raw_height"],
                rules=rules,
                ocr_lang=args.ocr_lang,
                clip_config=clip_config,
            )
            ocr_engine = str(analysis.get("ocr", {}).get("engine", ""))
            if ocr_engine.startswith("tesseract_error:"):
                ocr_errors += 1
                if ocr_errors <= 3:
                    LOGGER.warning(
                        "OCR failed on %s with lang='%s' (check tesseract language packs)",
                        row["file_path"],
                        args.ocr_lang,
                    )
                elif ocr_errors == 4:
                    LOGGER.warning("Additional OCR errors will be hidden for brevity.")

            repo.store_analysis(int(row["id"]), analysis)
            processed += 1

            if args.verbose:
                LOGGER.debug(
                    "Done [%d/%d] in %.2fs: %s",
                    index,
                    total,
                    time.perf_counter() - item_started_at,
                    row["file_path"],
                )

            should_log_progress = (
                index == 1
                or index == total
                or index % max(1, int(args.log_every)) == 0
            )
            if should_log_progress:
                elapsed = time.perf_counter() - started_at
                rate = processed / elapsed if elapsed > 0 else 0.0
                remaining = max(total - index, 0)
                eta_seconds = (remaining / rate) if rate > 0 else 0.0
                LOGGER.info(
                    "Progress %d/%d | processed=%d | missing=%d | elapsed=%.1fs | eta=%.1fs",
                    index,
                    total,
                    processed,
                    skipped_missing,
                    elapsed,
                    eta_seconds,
                )

        repo.finish_run(
            run_id,
            status="ok",
            notes=f"processed={processed}, missing={skipped_missing}, ocr_errors={ocr_errors}",
        )
    except KeyboardInterrupt:
        repo.finish_run(
            run_id,
            status="cancelled",
            notes=(
                f"processed={processed}, missing={skipped_missing}, "
                f"ocr_errors={ocr_errors}, reason=interrupted"
            ),
        )
        LOGGER.warning(
            "Analyze interrupted by user: processed=%d, missing=%d, ocr_errors=%d, total=%d",
            processed,
            skipped_missing,
            ocr_errors,
            total,
        )
        raise SystemExit(130)
    except Exception as exc:
        repo.finish_run(run_id, status="error", notes=str(exc))
        raise
    finally:
        repo.close()

    print(
        "Analyze completed: "
        f"processed={processed}, missing={skipped_missing}, ocr_errors={ocr_errors}"
    )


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


def cmd_stats(args: argparse.Namespace) -> None:
    root = repo_root()
    paths = default_paths(root)
    ensure_layout(paths)

    db_path = Path(args.db_path or paths["db"])
    repo = MemeRepository(db_path=db_path, schema_path=paths["schema"])
    repo.init_db()
    try:
        stats = repo.stats_summary()
    finally:
        repo.close()

    if args.as_json:
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        return

    images = stats["images"]
    ocr = stats["ocr"]
    qa = stats["qa"]
    tags = stats["tags"]

    print("Dataset stats")
    print(
        f"- images: total={images['total']} analyzed={images['analyzed']} "
        f"pending={images['pending_analysis']}"
    )
    print(
        f"- ocr: images_with_text={ocr['images_with_text']} "
        f"coverage={ocr['coverage']:.1%} avg_confidence={ocr['avg_confidence']:.3f}"
    )
    print(
        f"- qa: open_flags={qa['open_flags']} "
        f"review_candidates={qa['review_candidates']}"
    )
    if tags["top_tags"]:
        top_tags_str = ", ".join(f"{item['tag']}({item['count']})" for item in tags["top_tags"])
        print(f"- top_tags: {top_tags_str}")
    if qa["top_open_flags"]:
        top_flags_str = ", ".join(
            f"{item['flag']}({item['count']})" for item in qa["top_open_flags"]
        )
        print(f"- top_open_flags: {top_flags_str}")


def cmd_sanitize_paths(args: argparse.Namespace) -> None:
    root = repo_root()
    paths = default_paths(root)
    ensure_layout(paths)

    summary = sanitize_dataset_paths(
        raw_root=Path(args.raw_dir or paths["raw"]),
        processed_root=Path(args.processed_dir or paths["processed"]),
        db_path=Path(args.db_path or paths["db"]),
        update_db=not args.no_db_update,
    )

    print(
        "Sanitize completed: "
        f"raw_renamed={summary.raw_renamed}, "
        f"processed_renamed={summary.processed_renamed}, "
        f"db_rows_updated={summary.db_rows_updated}"
    )


def cmd_all(args: argparse.Namespace) -> None:
    cmd_init_db(args)
    cmd_scan(args)
    cmd_analyze(args)
    cmd_export(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Meme dataset builder (phase 1)")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logs")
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
    scan_parser.add_argument(
        "--normalize",
        action="store_true",
        help="Build optimized derivatives in data/processed",
    )
    scan_parser.add_argument(
        "--max-width",
        type=int,
        default=1024,
        help="Resize processed images to max width (default: 1024)",
    )
    scan_parser.add_argument(
        "--jpeg-quality",
        type=int,
        default=82,
        help="JPEG quality for processed images (default: 82)",
    )
    scan_parser.add_argument(
        "--webp-quality",
        type=int,
        default=80,
        help="WEBP quality for processed images (default: 80)",
    )
    scan_parser.set_defaults(func=cmd_scan)

    analyze_parser = subparsers.add_parser("analyze", help="Run automatic analysis")
    analyze_parser.add_argument("--force", action="store_true", help="Re-analyze all images")
    analyze_parser.add_argument("--limit", type=int, default=None, help="Max number of images to analyze")
    analyze_parser.add_argument(
        "--log-every",
        type=int,
        default=25,
        help="Show progress every N images (default: 25)",
    )
    analyze_parser.add_argument(
        "--ocr-lang",
        default="eng",
        help="Tesseract OCR language(s), e.g. 'eng' or 'fra+eng'",
    )
    analyze_parser.add_argument(
        "--clip-model",
        default="openai/clip-vit-base-patch32",
        help="CLIP model identifier (Hugging Face)",
    )
    analyze_parser.add_argument(
        "--clip-top-k",
        type=int,
        default=8,
        help="Max number of semantic CLIP tags per image (default: 8)",
    )
    analyze_parser.add_argument(
        "--clip-score-threshold",
        type=float,
        default=0.2,
        help="Minimum CLIP score to keep a semantic tag (default: 0.2)",
    )
    analyze_parser.add_argument(
        "--clip-labels-file",
        default=None,
        help="Optional newline or JSON file with candidate CLIP labels",
    )
    analyze_parser.add_argument("--ocr-min-confidence", type=float, default=0.6)
    analyze_parser.add_argument("--max-tags", type=int, default=12)
    analyze_parser.set_defaults(func=cmd_analyze)

    export_parser = subparsers.add_parser("export", help="Export dataset and review candidates")
    export_parser.set_defaults(func=cmd_export)

    stats_parser = subparsers.add_parser("stats", help="Show analysis/QA stats from SQLite")
    stats_parser.add_argument("--as-json", action="store_true", help="Print raw stats as JSON")
    stats_parser.set_defaults(func=cmd_stats)

    sanitize_parser = subparsers.add_parser(
        "sanitize-paths",
        help="Rename raw/processed paths to lowercase slug format and update DB file paths",
    )
    sanitize_parser.add_argument(
        "--no-db-update",
        action="store_true",
        help="Rename files/directories without updating SQLite file_path values",
    )
    sanitize_parser.set_defaults(func=cmd_sanitize_paths)

    all_parser = subparsers.add_parser("all", help="init-db -> scan -> analyze -> export")
    all_parser.add_argument("--normalize", action="store_true")
    all_parser.add_argument("--max-width", type=int, default=1024)
    all_parser.add_argument("--jpeg-quality", type=int, default=82)
    all_parser.add_argument("--webp-quality", type=int, default=80)
    all_parser.add_argument("--force", action="store_true")
    all_parser.add_argument("--limit", type=int, default=None)
    all_parser.add_argument("--log-every", type=int, default=25)
    all_parser.add_argument("--ocr-lang", default="eng")
    all_parser.add_argument("--clip-model", default="openai/clip-vit-base-patch32")
    all_parser.add_argument("--clip-top-k", type=int, default=8)
    all_parser.add_argument("--clip-score-threshold", type=float, default=0.2)
    all_parser.add_argument("--clip-labels-file", default=None)
    all_parser.add_argument("--ocr-min-confidence", type=float, default=0.6)
    all_parser.add_argument("--max-tags", type=int, default=12)
    all_parser.set_defaults(func=cmd_all)

    return parser


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_logging(bool(getattr(args, "verbose", False)))
    args.func(args)


if __name__ == "__main__":
    main()
