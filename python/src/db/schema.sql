PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS images (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  file_path TEXT NOT NULL UNIQUE,
  sha256 TEXT NOT NULL,
  file_size INTEGER NOT NULL,
  raw_width INTEGER,
  raw_height INTEGER,
  processed_width INTEGER,
  processed_height INTEGER,
  scale_x REAL,
  scale_y REAL,
  -- Legacy fields kept for backward compatibility in existing tools.
  width INTEGER,
  height INTEGER,
  analyzed_sha256 TEXT,
  ingested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  last_analyzed_at TEXT,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_type TEXT NOT NULL,
  status TEXT NOT NULL,
  started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  finished_at TEXT,
  notes TEXT
);

CREATE TABLE IF NOT EXISTS ocr_results (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  image_id INTEGER NOT NULL,
  source TEXT NOT NULL CHECK(source IN ('auto', 'manual')),
  is_accepted INTEGER NOT NULL DEFAULT 1,
  text TEXT NOT NULL,
  avg_confidence REAL NOT NULL,
  engine TEXT,
  blocks_json TEXT NOT NULL,
  review_note TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(image_id) REFERENCES images(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS face_detections (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  image_id INTEGER NOT NULL,
  source TEXT NOT NULL CHECK(source IN ('auto', 'manual')),
  is_accepted INTEGER NOT NULL DEFAULT 1,
  left_px INTEGER NOT NULL,
  top_px INTEGER NOT NULL,
  width_px INTEGER NOT NULL,
  height_px INTEGER NOT NULL,
  confidence REAL NOT NULL,
  identity TEXT,
  review_note TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(image_id) REFERENCES images(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tag_predictions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  image_id INTEGER NOT NULL,
  source TEXT NOT NULL CHECK(source IN ('auto', 'manual')),
  is_accepted INTEGER NOT NULL DEFAULT 1,
  tag TEXT NOT NULL,
  score REAL NOT NULL,
  review_note TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(image_id) REFERENCES images(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS qa_flags (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  image_id INTEGER NOT NULL,
  flag TEXT NOT NULL,
  severity TEXT NOT NULL CHECK(severity IN ('info', 'warning', 'error')),
  reason TEXT NOT NULL,
  is_resolved INTEGER NOT NULL DEFAULT 0,
  resolution_note TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  resolved_at TEXT,
  FOREIGN KEY(image_id) REFERENCES images(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_images_sha256 ON images(sha256);
CREATE INDEX IF NOT EXISTS idx_images_analyzed_sha256 ON images(analyzed_sha256);
CREATE INDEX IF NOT EXISTS idx_ocr_results_image_id ON ocr_results(image_id);
CREATE INDEX IF NOT EXISTS idx_face_detections_image_id ON face_detections(image_id);
CREATE INDEX IF NOT EXISTS idx_tag_predictions_image_id ON tag_predictions(image_id);
CREATE INDEX IF NOT EXISTS idx_qa_flags_image_id ON qa_flags(image_id);
