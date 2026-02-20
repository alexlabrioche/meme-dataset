export type QaSeverity = "info" | "warning" | "error";

export interface OcrBlock {
  text: string;
  left: number;
  top: number;
  width: number;
  height: number;
  confidence: number;
}

export interface OcrPayload {
  text: string;
  avg_confidence: number;
  engine: string;
  blocks: OcrBlock[];
}

export interface TagPrediction {
  tag: string;
  score: number;
  source?: "auto" | "manual";
}

export interface QaFlag {
  flag: string;
  severity: QaSeverity;
  reason: string;
  is_resolved?: boolean;
}

export interface SafeZone {
  x: number;
  y: number;
  width: number;
  height: number;
  x_norm: number;
  y_norm: number;
  width_norm: number;
  height_norm: number;
  score: number;
  source: string;
}

export interface MemeRecord {
  image_id: number;
  file_path: string;
  sha256: string;
  width: number | null;
  height: number | null;
  raw_width: number | null;
  raw_height: number | null;
  processed_width: number | null;
  processed_height: number | null;
  scale_x: number | null;
  scale_y: number | null;
  ingested_at: string;
  last_analyzed_at: string | null;
  ocr: OcrPayload | null;
  tags: TagPrediction[];
  qa_flags: QaFlag[];
  safe_zones_auto: SafeZone[];
}
