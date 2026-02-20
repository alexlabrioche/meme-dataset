import { createServerFn } from '@tanstack/react-start'

export interface OcrBlock {
  text: string
  left: number
  top: number
  width: number
  height: number
  confidence: number
}

export interface OcrPayload {
  text: string
  avg_confidence: number
  engine: string
  blocks: OcrBlock[]
}

export interface TagPrediction {
  tag: string
  score: number
}

export interface QaFlag {
  flag: string
  severity: 'info' | 'warning' | 'error'
  reason: string
  is_resolved?: boolean
}

export interface SafeZone {
  x: number
  y: number
  width: number
  height: number
  x_norm: number
  y_norm: number
  width_norm: number
  height_norm: number
  score: number
  source: string
}

export interface MemeRecord {
  image_id: number
  file_path: string
  sha256: string
  width: number | null
  height: number | null
  raw_width: number | null
  raw_height: number | null
  processed_width: number | null
  processed_height: number | null
  scale_x: number | null
  scale_y: number | null
  ingested_at: string
  last_analyzed_at: string | null
  ocr: OcrPayload | null
  tags: TagPrediction[]
  qa_flags: QaFlag[]
  safe_zones_auto: SafeZone[]
}

export interface MemeListItem {
  image_id: number
  file_path: string
  raw_width: number | null
  raw_height: number | null
  processed_width: number | null
  processed_height: number | null
  has_text: boolean
  top_tags: string[]
  qa_flags_count: number
  safe_zones_count: number
  last_analyzed_at: string | null
}

export interface MemeListQueryInput {
  search?: string
  limit?: number
  offset?: number
}

interface MemeListResult {
  total: number
  items: MemeListItem[]
}

export interface MemeImagePayload {
  data_url: string
  mime_type: string
  source_path: string
}

interface DatasetCache {
  datasetPath: string
  mtimeMs: number
  records: MemeRecord[]
}

let datasetCache: DatasetCache | null = null

function parseRecord(rawLine: string): MemeRecord | null {
  try {
    return JSON.parse(rawLine) as MemeRecord
  } catch {
    return null
  }
}

function toListItem(record: MemeRecord): MemeListItem {
  const hasTextTag = record.tags.some((tag) => tag.tag === 'has_text')
  const hasTextContent = Boolean(record.ocr?.text?.trim())
  const topTags = record.tags
    .slice()
    .sort((a, b) => b.score - a.score)
    .map((tag) => tag.tag)
    .slice(0, 6)

  const openFlags = record.qa_flags.filter((flag) => !flag.is_resolved)

  return {
    image_id: record.image_id,
    file_path: record.file_path,
    raw_width: record.raw_width ?? record.width,
    raw_height: record.raw_height ?? record.height,
    processed_width: record.processed_width ?? record.width,
    processed_height: record.processed_height ?? record.height,
    has_text: hasTextTag || hasTextContent,
    top_tags: topTags,
    qa_flags_count: openFlags.length,
    safe_zones_count: record.safe_zones_auto?.length ?? 0,
    last_analyzed_at: record.last_analyzed_at,
  }
}

async function resolveDatasetPath() {
  const [{ access }, path] = await Promise.all([
    import('node:fs/promises'),
    import('node:path'),
  ])

  const explicit = process.env.MEME_DATASET_JSONL
  const candidates = [
    explicit,
    path.resolve(process.cwd(), 'data/exports/dataset.jsonl'),
    path.resolve(process.cwd(), '../../data/exports/dataset.jsonl'),
  ].filter((value): value is string => Boolean(value))

  for (const candidate of candidates) {
    try {
      await access(candidate)
      return candidate
    } catch {
      continue
    }
  }

  throw new Error(
    'Impossible de trouver dataset.jsonl. Défini MEME_DATASET_JSONL ou place le fichier dans data/exports/.',
  )
}

async function loadDatasetRecords() {
  const [{ readFile, stat }, path] = await Promise.all([
    import('node:fs/promises'),
    import('node:path'),
  ])
  const datasetPath = await resolveDatasetPath()
  const metadata = await stat(datasetPath)

  if (
    datasetCache &&
    datasetCache.datasetPath === datasetPath &&
    datasetCache.mtimeMs === metadata.mtimeMs
  ) {
    return datasetCache.records
  }

  const content = await readFile(path.resolve(datasetPath), 'utf-8')
  const records = content
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .map(parseRecord)
    .filter((record): record is MemeRecord => record !== null)

  datasetCache = {
    datasetPath,
    mtimeMs: metadata.mtimeMs,
    records,
  }

  return records
}

function normalizeListInput(input: unknown): MemeListQueryInput {
  if (!input || typeof input !== 'object') {
    return {}
  }

  const maybeInput = input as Partial<MemeListQueryInput>

  return {
    search: typeof maybeInput.search === 'string' ? maybeInput.search : undefined,
    limit: typeof maybeInput.limit === 'number' ? maybeInput.limit : undefined,
    offset:
      typeof maybeInput.offset === 'number' ? maybeInput.offset : undefined,
  }
}

function normalizeDetailsInput(input: unknown): { image_id: number } {
  if (!input || typeof input !== 'object') {
    throw new Error('image_id est requis')
  }

  const maybeInput = input as { image_id?: unknown }
  if (typeof maybeInput.image_id !== 'number') {
    throw new Error('image_id doit être un nombre')
  }

  return {
    image_id: maybeInput.image_id,
  }
}

function inferMimeType(filePath: string) {
  const lower = filePath.toLowerCase()

  if (lower.endsWith('.jpg') || lower.endsWith('.jpeg')) {
    return 'image/jpeg'
  }
  if (lower.endsWith('.png')) {
    return 'image/png'
  }
  if (lower.endsWith('.webp')) {
    return 'image/webp'
  }
  if (lower.endsWith('.gif')) {
    return 'image/gif'
  }
  if (lower.endsWith('.avif')) {
    return 'image/avif'
  }

  return 'application/octet-stream'
}

async function resolveImageAbsolutePath(filePath: string) {
  const [{ access }, path] = await Promise.all([
    import('node:fs/promises'),
    import('node:path'),
  ])

  const datasetPath = await resolveDatasetPath()
  const repoFromDataset = path.resolve(datasetPath, '../../..')
  const roots = [process.cwd(), path.resolve(process.cwd(), '../../'), repoFromDataset]

  const candidateRelatives = filePath.startsWith('data/raw/')
    ? [filePath.replace(/^data\/raw\//, 'data/processed/'), filePath]
    : [filePath]

  for (const relativePath of candidateRelatives) {
    if (path.isAbsolute(relativePath)) {
      try {
        await access(relativePath)
        return relativePath
      } catch {
        continue
      }
    }

    for (const root of roots) {
      const absolutePath = path.resolve(root, relativePath)
      try {
        await access(absolutePath)
        return absolutePath
      } catch {
        continue
      }
    }
  }

  return null
}

export const getMemeList = createServerFn({ method: 'GET' })
  .inputValidator((input) => normalizeListInput(input))
  .handler(async ({ data }): Promise<MemeListResult> => {
    const input = data
    const records = await loadDatasetRecords()
    const loweredSearch = input.search?.trim().toLowerCase()

    const filtered = loweredSearch
      ? records.filter((record) => {
          const tags = record.tags.map((tag) => tag.tag).join(' ')
          const text = record.ocr?.text ?? ''

          return (
            record.file_path.toLowerCase().includes(loweredSearch) ||
            tags.toLowerCase().includes(loweredSearch) ||
            text.toLowerCase().includes(loweredSearch)
          )
        })
      : records

    const offset = Math.max(0, input.offset ?? 0)
    const limit = input.limit ? Math.max(1, input.limit) : filtered.length
    const items = filtered.slice(offset, offset + limit).map(toListItem)

    return {
      total: filtered.length,
      items,
    }
  })

export const getMemeDetails = createServerFn({ method: 'GET' })
  .inputValidator((input) => normalizeDetailsInput(input))
  .handler(async ({ data }): Promise<MemeRecord | null> => {
    const records = await loadDatasetRecords()
    const record = records.find((item) => item.image_id === data.image_id)

    return record ?? null
  })

export const getMemeImageDataUrl = createServerFn({ method: 'GET' })
  .inputValidator((input) => normalizeDetailsInput(input))
  .handler(async ({ data }): Promise<MemeImagePayload | null> => {
    const [{ readFile }, path] = await Promise.all([
      import('node:fs/promises'),
      import('node:path'),
    ])

    const records = await loadDatasetRecords()
    const record = records.find((item) => item.image_id === data.image_id)

    if (!record) {
      return null
    }

    const absolutePath = await resolveImageAbsolutePath(record.file_path)
    if (!absolutePath) {
      return null
    }

    const fileBuffer = await readFile(absolutePath)
    const mimeType = inferMimeType(absolutePath)
    const dataUrl = `data:${mimeType};base64,${fileBuffer.toString('base64')}`

    return {
      data_url: dataUrl,
      mime_type: mimeType,
      source_path: path.relative(process.cwd(), absolutePath),
    }
  })
