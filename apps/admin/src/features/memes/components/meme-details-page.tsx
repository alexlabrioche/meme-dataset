import { useEffect, useRef, useState } from 'react'
import { Link } from '@tanstack/react-router'

import { Switch } from '@/shared/components/ui/switch'
import { useMemeDetailsQuery } from '@/shared/hooks/use-meme-details-query'
import { useMemeImageQuery } from '@/shared/hooks/use-meme-image-query'

interface MemeDetailsPageProps {
  imageId: number
}

function formatDateTime(input: string | null) {
  if (!input) {
    return 'n/a'
  }

  const parsed = new Date(input)
  if (Number.isNaN(parsed.getTime())) {
    return input
  }

  return new Intl.DateTimeFormat('fr-FR', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(parsed)
}

function formatDimensions(width: number | null, height: number | null) {
  if (!width || !height) {
    return 'n/a'
  }

  return `${width} x ${height}`
}

export function MemeDetailsPage({ imageId }: MemeDetailsPageProps) {
  const [showOverlay, setShowOverlay] = useState(true)
  const overlayInitRef = useRef<number | null>(null)
  const { data, isPending, isError, error } = useMemeDetailsQuery(imageId)
  const imageQuery = useMemeImageQuery(imageId)

  if (isPending) {
    return <div className="p-6 text-sm text-slate-600">Loading meme details...</div>
  }

  if (isError) {
    return (
      <div className="p-6">
        <p className="text-red-600 font-medium">Failed to load meme details</p>
        <p className="mt-1 text-sm text-slate-600">{error.message}</p>
      </div>
    )
  }

  if (!data) {
    return (
      <main className="space-y-4 p-6">
        <h1 className="text-2xl font-bold">Meme not found</h1>
        <p className="text-sm text-slate-600">
          Aucun enregistrement avec l&apos;id {imageId}.
        </p>
        <Link
          to="/meme-list"
          className="inline-flex rounded border border-slate-300 px-3 py-2 text-sm font-medium"
        >
          Back to list
        </Link>
      </main>
    )
  }

  const geometryWidth = data.raw_width ?? data.width ?? data.processed_width ?? null
  const geometryHeight =
    data.raw_height ?? data.height ?? data.processed_height ?? null
  const canRenderOverlay = Boolean(
    geometryWidth &&
      geometryHeight &&
      Number.isFinite(geometryWidth) &&
      Number.isFinite(geometryHeight),
  )
  const hasDetectedText = Boolean(data.ocr?.blocks?.length)

  useEffect(() => {
    if (overlayInitRef.current === data.image_id) {
      return
    }

    setShowOverlay(hasDetectedText)
    overlayInitRef.current = data.image_id
  }, [data.image_id, hasDetectedText])

  return (
    <main className="space-y-6 p-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold">Meme #{data.image_id}</h1>
          <p className="mt-1 break-all font-mono text-xs text-slate-600">
            {data.file_path}
          </p>
        </div>
        <Link
          to="/meme-list"
          className="inline-flex rounded border border-slate-300 px-3 py-2 text-sm font-medium"
        >
          Back to list
        </Link>
      </header>

      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <article className="rounded border border-slate-200 bg-white p-4">
          <p className="text-xs uppercase tracking-wide text-slate-500">Raw</p>
          <p className="mt-1 text-sm font-semibold">
            {formatDimensions(data.raw_width ?? data.width, data.raw_height ?? data.height)}
          </p>
        </article>
        <article className="rounded border border-slate-200 bg-white p-4">
          <p className="text-xs uppercase tracking-wide text-slate-500">
            Processed
          </p>
          <p className="mt-1 text-sm font-semibold">
            {formatDimensions(
              data.processed_width ?? data.width,
              data.processed_height ?? data.height,
            )}
          </p>
        </article>
        <article className="rounded border border-slate-200 bg-white p-4">
          <p className="text-xs uppercase tracking-wide text-slate-500">OCR</p>
          <p className="mt-1 text-sm font-semibold">
            {data.ocr?.text?.trim() ? 'has text' : 'no text'}
          </p>
          <p className="mt-1 text-xs text-slate-600">
            avg confidence:{' '}
            {typeof data.ocr?.avg_confidence === 'number'
              ? data.ocr.avg_confidence.toFixed(3)
              : 'n/a'}
          </p>
        </article>
        <article className="rounded border border-slate-200 bg-white p-4">
          <p className="text-xs uppercase tracking-wide text-slate-500">QA</p>
          <p className="mt-1 text-sm font-semibold">
            open flags: {data.qa_flags.filter((flag) => !flag.is_resolved).length}
          </p>
          <p className="mt-1 text-xs text-slate-600">
            safe zones: {data.safe_zones_auto.length}
          </p>
        </article>
      </section>

      <section className="space-y-2 rounded border border-slate-200 bg-white p-4">
        <h2 className="text-lg font-semibold">Image</h2>
        <div className="flex flex-wrap items-center gap-4 rounded border border-slate-200 bg-slate-50 px-3 py-2">
          <label
            htmlFor="overlay-switch"
            className="inline-flex items-center gap-2 text-sm font-medium text-slate-700"
          >
            <Switch
              id="overlay-switch"
              checked={showOverlay}
              onCheckedChange={setShowOverlay}
              disabled={!canRenderOverlay}
            />
            Show overlay
          </label>

          <div className="flex items-center gap-3 text-xs text-slate-600">
            <span className="inline-flex items-center gap-1">
              <span className="size-3 rounded-sm border border-red-500 bg-red-200" />
              OCR text box (red)
            </span>
            <span className="inline-flex items-center gap-1">
              <span className="size-3 rounded-sm border border-green-500 bg-green-200" />
              Safe zone (green)
            </span>
          </div>
        </div>

        {imageQuery.isPending ? (
          <p className="text-sm text-slate-600">Loading image...</p>
        ) : imageQuery.isError ? (
          <p className="text-sm text-red-600">
            Failed to load image: {imageQuery.error.message}
          </p>
        ) : imageQuery.data ? (
          <div className="space-y-2">
            <div className="relative inline-block overflow-hidden rounded border border-slate-200">
              <img
                src={imageQuery.data.data_url}
                alt={`Meme ${data.image_id}`}
                className="block max-h-[70vh] w-auto"
              />
              {showOverlay && canRenderOverlay ? (
                <svg
                  className="pointer-events-none absolute inset-0 h-full w-full"
                  viewBox={`0 0 ${geometryWidth} ${geometryHeight}`}
                >
                  {data.safe_zones_auto.map((zone, index) => (
                    <rect
                      key={`safe-zone-${index}`}
                      x={zone.x}
                      y={zone.y}
                      width={zone.width}
                      height={zone.height}
                      className="fill-green-500/10 stroke-2 stroke-green-500"
                    />
                  ))}
                  {(data.ocr?.blocks ?? []).map((block, index) => (
                    <rect
                      key={`ocr-block-${index}`}
                      x={block.left}
                      y={block.top}
                      width={block.width}
                      height={block.height}
                      className="fill-red-500/10 stroke-2 stroke-red-500"
                    />
                  ))}
                </svg>
              ) : null}
            </div>
            {!canRenderOverlay ? (
              <p className="text-xs text-amber-700">
                Overlay unavailable: missing image geometry in dataset.
              </p>
            ) : null}
            <p className="break-all font-mono text-xs text-slate-500">
              source: {imageQuery.data.source_path}
            </p>
          </div>
        ) : (
          <p className="text-sm text-slate-600">Image file not found.</p>
        )}
      </section>

      <section className="space-y-2 rounded border border-slate-200 bg-white p-4">
        <h2 className="text-lg font-semibold">Tags</h2>
        {data.tags.length === 0 ? (
          <p className="text-sm text-slate-600">No tags.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {data.tags
              .slice()
              .sort((a, b) => b.score - a.score)
              .map((tag) => (
                <span
                  key={`${tag.tag}-${tag.score}`}
                  className="rounded-full border border-slate-300 bg-slate-50 px-2 py-1 text-xs"
                >
                  {tag.tag} ({tag.score.toFixed(3)})
                </span>
              ))}
          </div>
        )}
      </section>

      <section className="grid gap-4 xl:grid-cols-2">
        <article className="space-y-2 rounded border border-slate-200 bg-white p-4">
          <h2 className="text-lg font-semibold">QA flags</h2>
          {data.qa_flags.length === 0 ? (
            <p className="text-sm text-slate-600">No flags.</p>
          ) : (
            <ul className="space-y-2 text-sm">
              {data.qa_flags.map((flag, index) => (
                <li key={`${flag.flag}-${index}`} className="rounded border p-2">
                  <p className="font-medium">
                    {flag.flag} <span className="text-slate-500">({flag.severity})</span>
                  </p>
                  <p className="text-slate-600">{flag.reason}</p>
                  <p className="text-xs text-slate-500">
                    status: {flag.is_resolved ? 'resolved' : 'open'}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </article>

        <article className="space-y-2 rounded border border-slate-200 bg-white p-4">
          <h2 className="text-lg font-semibold">Safe zones (auto)</h2>
          {data.safe_zones_auto.length === 0 ? (
            <p className="text-sm text-slate-600">No safe zones.</p>
          ) : (
            <div className="space-y-2 text-xs">
              {data.safe_zones_auto.map((zone, index) => (
                <div key={index} className="rounded border p-2">
                  <p className="font-medium">
                    #{index + 1} {zone.width}x{zone.height} at ({zone.x}, {zone.y})
                  </p>
                  <p className="text-slate-600">
                    norm: ({zone.x_norm.toFixed(3)}, {zone.y_norm.toFixed(3)}) size (
                    {zone.width_norm.toFixed(3)}, {zone.height_norm.toFixed(3)})
                  </p>
                  <p className="text-slate-600">
                    source: {zone.source}, score: {zone.score.toFixed(3)}
                  </p>
                </div>
              ))}
            </div>
          )}
        </article>
      </section>

      <section className="grid gap-4 xl:grid-cols-2">
        <article className="space-y-2 rounded border border-slate-200 bg-white p-4">
          <h2 className="text-lg font-semibold">OCR text</h2>
          {data.ocr?.text?.trim() ? (
            <pre className="max-h-80 overflow-auto whitespace-pre-wrap rounded border border-slate-200 bg-slate-50 p-3 text-xs">
              {data.ocr.text}
            </pre>
          ) : (
            <p className="text-sm text-slate-600">No OCR text detected.</p>
          )}
        </article>

        <article className="space-y-2 rounded border border-slate-200 bg-white p-4">
          <h2 className="text-lg font-semibold">OCR blocks</h2>
          {data.ocr?.blocks?.length ? (
            <div className="max-h-80 overflow-auto text-xs">
              <table className="min-w-full">
                <thead>
                  <tr className="border-b text-left text-slate-500">
                    <th className="px-2 py-1">text</th>
                    <th className="px-2 py-1">x</th>
                    <th className="px-2 py-1">y</th>
                    <th className="px-2 py-1">w</th>
                    <th className="px-2 py-1">h</th>
                    <th className="px-2 py-1">conf</th>
                  </tr>
                </thead>
                <tbody>
                  {data.ocr.blocks.map((block, index) => (
                    <tr key={index} className="border-b">
                      <td className="px-2 py-1">{block.text || ' '}</td>
                      <td className="px-2 py-1">{block.left}</td>
                      <td className="px-2 py-1">{block.top}</td>
                      <td className="px-2 py-1">{block.width}</td>
                      <td className="px-2 py-1">{block.height}</td>
                      <td className="px-2 py-1">{block.confidence.toFixed(3)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-sm text-slate-600">No OCR blocks.</p>
          )}
        </article>
      </section>

      <footer className="text-xs text-slate-500">
        <p>ingested_at: {formatDateTime(data.ingested_at)}</p>
        <p>last_analyzed_at: {formatDateTime(data.last_analyzed_at)}</p>
        <p className="break-all">sha256: {data.sha256}</p>
      </footer>
    </main>
  )
}
