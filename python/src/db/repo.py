from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class MemeRepository:
    def __init__(self, db_path: Path, schema_path: Path) -> None:
        self.db_path = db_path
        self.schema_path = schema_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")

    def close(self) -> None:
        self.conn.close()

    def init_db(self) -> None:
        sql = self.schema_path.read_text(encoding="utf-8")
        self.conn.executescript(sql)
        self.conn.commit()

    def create_run(self, run_type: str, status: str = "running", notes: str | None = None) -> int:
        cursor = self.conn.execute(
            """
            INSERT INTO runs (run_type, status, notes)
            VALUES (?, ?, ?)
            """,
            (run_type, status, notes),
        )
        self.conn.commit()
        return int(cursor.lastrowid)

    def finish_run(self, run_id: int, status: str, notes: str | None = None) -> None:
        self.conn.execute(
            """
            UPDATE runs
            SET status = ?, notes = ?, finished_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (status, notes, run_id),
        )
        self.conn.commit()

    def upsert_image(
        self,
        *,
        file_path: str,
        sha256: str,
        file_size: int,
        width: int | None,
        height: int | None,
    ) -> dict[str, Any]:
        existing = self.conn.execute(
            """
            SELECT id, sha256, file_size, width, height
            FROM images
            WHERE file_path = ?
            """,
            (file_path,),
        ).fetchone()

        if existing is None:
            cursor = self.conn.execute(
                """
                INSERT INTO images (file_path, sha256, file_size, width, height)
                VALUES (?, ?, ?, ?, ?)
                """,
                (file_path, sha256, file_size, width, height),
            )
            self.conn.commit()
            return {
                "image_id": int(cursor.lastrowid),
                "status": "inserted",
                "hash_changed": True,
            }

        hash_changed = existing["sha256"] != sha256
        size_changed = existing["file_size"] != file_size
        dims_changed = existing["width"] != width or existing["height"] != height

        if hash_changed or size_changed or dims_changed:
            self.conn.execute(
                """
                UPDATE images
                SET sha256 = ?, file_size = ?, width = ?, height = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (sha256, file_size, width, height, int(existing["id"])),
            )
            self.conn.commit()
            status = "updated"
        else:
            status = "unchanged"

        return {
            "image_id": int(existing["id"]),
            "status": status,
            "hash_changed": hash_changed,
        }

    def list_images_for_analysis(self, *, force: bool = False, limit: int | None = None) -> list[sqlite3.Row]:
        conditions = []
        params: list[Any] = []

        if not force:
            conditions.append("(analyzed_sha256 IS NULL OR analyzed_sha256 != sha256)")

        where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
        limit_clause = ""
        if limit is not None:
            limit_clause = "LIMIT ?"
            params.append(limit)

        query = f"""
            SELECT id, file_path, sha256, width, height
            FROM images
            {where_clause}
            ORDER BY id ASC
            {limit_clause}
        """
        return list(self.conn.execute(query, tuple(params)).fetchall())

    def store_analysis(self, image_id: int, result: dict[str, Any]) -> None:
        ocr = result["ocr"]
        faces = result["faces"]
        tags = result["tags"]
        qa_flags = result["qa_flags"]

        self.conn.execute(
            "DELETE FROM ocr_results WHERE image_id = ? AND source = 'auto'",
            (image_id,),
        )
        self.conn.execute(
            """
            INSERT INTO ocr_results (image_id, source, text, avg_confidence, engine, blocks_json)
            VALUES (?, 'auto', ?, ?, ?, ?)
            """,
            (
                image_id,
                str(ocr.get("text", "")),
                float(ocr.get("avg_confidence", 0.0)),
                str(ocr.get("engine", "none")),
                json.dumps(ocr.get("blocks", []), ensure_ascii=False),
            ),
        )

        self.conn.execute(
            "DELETE FROM face_detections WHERE image_id = ? AND source = 'auto'",
            (image_id,),
        )
        for face in faces:
            self.conn.execute(
                """
                INSERT INTO face_detections (
                    image_id, source, left_px, top_px, width_px, height_px, confidence, identity
                )
                VALUES (?, 'auto', ?, ?, ?, ?, ?, ?)
                """,
                (
                    image_id,
                    int(face.get("left", 0)),
                    int(face.get("top", 0)),
                    int(face.get("width", 0)),
                    int(face.get("height", 0)),
                    float(face.get("confidence", 0.0)),
                    face.get("identity"),
                ),
            )

        self.conn.execute(
            "DELETE FROM tag_predictions WHERE image_id = ? AND source = 'auto'",
            (image_id,),
        )
        for tag in tags:
            self.conn.execute(
                """
                INSERT INTO tag_predictions (image_id, source, tag, score)
                VALUES (?, 'auto', ?, ?)
                """,
                (
                    image_id,
                    str(tag.get("tag", "")),
                    float(tag.get("score", 0.0)),
                ),
            )

        self.conn.execute(
            "DELETE FROM qa_flags WHERE image_id = ? AND is_resolved = 0",
            (image_id,),
        )
        for flag in qa_flags:
            self.conn.execute(
                """
                INSERT INTO qa_flags (image_id, flag, severity, reason)
                VALUES (?, ?, ?, ?)
                """,
                (
                    image_id,
                    str(flag.get("flag", "unknown")),
                    str(flag.get("severity", "info")),
                    str(flag.get("reason", "")),
                ),
            )

        self.conn.execute(
            """
            UPDATE images
            SET analyzed_sha256 = sha256,
                last_analyzed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (image_id,),
        )

        self.conn.commit()

    def _pick_best_ocr(self, image_id: int) -> dict[str, Any] | None:
        row = self.conn.execute(
            """
            SELECT text, avg_confidence, engine, blocks_json
            FROM ocr_results
            WHERE image_id = ? AND is_accepted = 1
            ORDER BY CASE source WHEN 'manual' THEN 0 ELSE 1 END, id DESC
            LIMIT 1
            """,
            (image_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "text": row["text"],
            "avg_confidence": row["avg_confidence"],
            "engine": row["engine"],
            "blocks": json.loads(row["blocks_json"] or "[]"),
        }

    def _list_faces(self, image_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT left_px, top_px, width_px, height_px, confidence, identity, source
            FROM face_detections
            WHERE image_id = ? AND is_accepted = 1
            ORDER BY CASE source WHEN 'manual' THEN 0 ELSE 1 END, id ASC
            """,
            (image_id,),
        ).fetchall()
        return [
            {
                "left": row["left_px"],
                "top": row["top_px"],
                "width": row["width_px"],
                "height": row["height_px"],
                "confidence": row["confidence"],
                "identity": row["identity"],
                "source": row["source"],
            }
            for row in rows
        ]

    def _list_tags(self, image_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT tag, score, source
            FROM tag_predictions
            WHERE image_id = ? AND is_accepted = 1
            ORDER BY CASE source WHEN 'manual' THEN 0 ELSE 1 END, score DESC, tag ASC
            """,
            (image_id,),
        ).fetchall()
        return [{"tag": row["tag"], "score": row["score"], "source": row["source"]} for row in rows]

    def _list_qa_flags(self, image_id: int) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT flag, severity, reason, is_resolved
            FROM qa_flags
            WHERE image_id = ?
            ORDER BY is_resolved ASC, id ASC
            """,
            (image_id,),
        ).fetchall()
        return [
            {
                "flag": row["flag"],
                "severity": row["severity"],
                "reason": row["reason"],
                "is_resolved": bool(row["is_resolved"]),
            }
            for row in rows
        ]

    def export_records(self) -> list[dict[str, Any]]:
        images = self.conn.execute(
            """
            SELECT id, file_path, sha256, width, height, ingested_at, last_analyzed_at
            FROM images
            ORDER BY id ASC
            """
        ).fetchall()

        records: list[dict[str, Any]] = []
        for row in images:
            image_id = int(row["id"])
            record = {
                "image_id": image_id,
                "file_path": row["file_path"],
                "sha256": row["sha256"],
                "width": row["width"],
                "height": row["height"],
                "ingested_at": row["ingested_at"],
                "last_analyzed_at": row["last_analyzed_at"],
                "ocr": self._pick_best_ocr(image_id),
                "faces": self._list_faces(image_id),
                "tags": self._list_tags(image_id),
                "qa_flags": self._list_qa_flags(image_id),
                "bubbles": [],
                "bubble_candidate": "unknown",
            }
            records.append(record)

        return records

    def review_candidates(self) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT DISTINCT i.id, i.file_path, i.sha256
            FROM images i
            JOIN qa_flags q ON q.image_id = i.id
            WHERE q.is_resolved = 0
              AND q.severity IN ('warning', 'error')
            ORDER BY i.id ASC
            """
        ).fetchall()

        candidates: list[dict[str, Any]] = []
        for row in rows:
            image_id = int(row["id"])
            candidates.append(
                {
                    "image_id": image_id,
                    "file_path": row["file_path"],
                    "sha256": row["sha256"],
                    "qa_flags": [
                        flag
                        for flag in self._list_qa_flags(image_id)
                        if not flag["is_resolved"] and flag["severity"] in {"warning", "error"}
                    ],
                }
            )

        return candidates

    def tags_vocab(self) -> list[str]:
        rows = self.conn.execute(
            """
            SELECT DISTINCT tag
            FROM tag_predictions
            WHERE is_accepted = 1
            ORDER BY tag ASC
            """
        ).fetchall()
        return [str(row["tag"]) for row in rows]
