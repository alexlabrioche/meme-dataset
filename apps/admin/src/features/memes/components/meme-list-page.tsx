import { useMemo, useState } from 'react'
import { useNavigate } from '@tanstack/react-router'
import {
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  useReactTable,
} from '@tanstack/react-table'
import type { ColumnDef, SortingState } from '@tanstack/react-table'

import { useMemeListQuery } from '@/shared/hooks/use-meme-list-query'
import type { MemeListItem } from '@/features/memes/services/meme-dataset.service'

const columns: ColumnDef<MemeListItem>[] = [
  {
    accessorKey: 'image_id',
    header: 'ID',
    cell: ({ row }) => (
      <span className="font-medium">{row.original.image_id}</span>
    ),
  },
  {
    accessorKey: 'file_path',
    header: 'File',
    size: 480,
    cell: ({ row }) => (
      <span className="block w-120 overflow-hidden text-ellipsis font-mono text-xs whitespace-nowrap">
        {row.original.file_path.replace(/^data\/raw\//, '')}
      </span>
    ),
  },
  {
    id: 'raw_dimensions',
    header: 'Size',
    accessorFn: (row) => `${row.raw_width ?? '?'} x ${row.raw_height ?? '?'}`,
    cell: ({ row }) => (
      <span className="whitespace-nowrap tabular-nums">
        {row.original.raw_width ?? '?'} x {row.original.raw_height ?? '?'}
      </span>
    ),
  },
  {
    accessorKey: 'has_text',
    header: 'Text',
    cell: ({ row }) => (row.original.has_text ? 'yes' : 'no'),
  },
  {
    accessorKey: 'qa_flags_count',
    header: 'QA',
  },
  {
    accessorKey: 'safe_zones_count',
    header: 'Safe',
  },
  {
    id: 'top_tags',
    header: 'Tags',
    accessorFn: (row) => row.top_tags.join(', '),
    cell: ({ row }) => (
      <span className="text-xs text-slate-600">
        {row.original.top_tags.join(', ')}
      </span>
    ),
  },
]

export function MemeListPage() {
  const navigate = useNavigate()
  const [search, setSearch] = useState('')
  const [sorting, setSorting] = useState<SortingState>([
    { id: 'image_id', desc: false },
  ])

  const { data, isPending, isError, error } = useMemeListQuery({
    search,
  })

  const tableData = useMemo(() => data?.items ?? [], [data?.items])

  const table = useReactTable({
    data: tableData,
    columns,
    state: {
      sorting,
    },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: {
      pagination: {
        pageSize: 100,
      },
    },
  })

  if (isPending) {
    return (
      <div className="p-6 text-sm text-slate-600">Loading meme list...</div>
    )
  }

  if (isError) {
    return (
      <div className="p-6">
        <p className="text-red-600 font-medium">Failed to load meme list</p>
        <p className="text-sm text-slate-600 mt-1">{error.message}</p>
      </div>
    )
  }

  return (
    <main className="p-6 space-y-4">
      <header className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold">Memes List</h1>
          <p className="text-sm text-slate-600">
            {data.total} items in dataset {search ? `(filtered)` : ''}
          </p>
        </div>
        <input
          type="search"
          value={search}
          onChange={(event) => {
            table.setPageIndex(0)
            setSearch(event.target.value)
          }}
          placeholder="Search by file path, tags, OCR text..."
          className="w-full sm:w-96 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm focus:border-slate-500 focus:outline-none"
        />
      </header>

      <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="min-w-full text-sm">
          <thead className="bg-slate-50">
            {table.getHeaderGroups().map((headerGroup) => (
              <tr key={headerGroup.id}>
                {headerGroup.headers.map((header) => (
                  <th
                    key={header.id}
                    className="px-3 py-2 text-left font-semibold text-slate-700"
                    style={{
                      width: header.getSize(),
                    }}
                  >
                    {header.isPlaceholder ? null : (
                      <button
                        type="button"
                        onClick={header.column.getToggleSortingHandler()}
                        className="inline-flex items-center gap-1 rounded px-1 py-0.5 hover:bg-slate-100"
                      >
                        {flexRender(
                          header.column.columnDef.header,
                          header.getContext(),
                        )}
                        {{
                          asc: '▲',
                          desc: '▼',
                        }[header.column.getIsSorted() as string] ?? null}
                      </button>
                    )}
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.length === 0 ? (
              <tr>
                <td
                  colSpan={columns.length}
                  className="px-3 py-6 text-center text-slate-500"
                >
                  No memes found for this search.
                </td>
              </tr>
            ) : (
              table.getRowModel().rows.map((row) => (
                <tr
                  key={row.id}
                  role="link"
                  tabIndex={0}
                  className="cursor-pointer border-t border-slate-100 transition-colors hover:bg-slate-50 focus-visible:bg-slate-50 focus-visible:outline-none"
                  onClick={() => {
                    navigate({
                      to: '/meme/$id',
                      params: { id: String(row.original.image_id) },
                    })
                  }}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault()
                      navigate({
                        to: '/meme/$id',
                        params: { id: String(row.original.image_id) },
                      })
                    }
                  }}
                >
                  {row.getVisibleCells().map((cell) => (
                    <td
                      key={cell.id}
                      className="px-3 py-2 align-top"
                      style={{
                        width: cell.column.getSize(),
                      }}
                    >
                      {flexRender(
                        cell.column.columnDef.cell,
                        cell.getContext(),
                      )}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <footer className="flex items-center justify-between text-sm">
        <p className="text-slate-600">
          Page {table.getState().pagination.pageIndex + 1} /{' '}
          {table.getPageCount() || 1}
        </p>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => table.previousPage()}
            disabled={!table.getCanPreviousPage()}
            className="rounded border px-3 py-1 disabled:opacity-50"
          >
            Previous
          </button>
          <button
            type="button"
            onClick={() => table.nextPage()}
            disabled={!table.getCanNextPage()}
            className="rounded border px-3 py-1 disabled:opacity-50"
          >
            Next
          </button>
        </div>
      </footer>
    </main>
  )
}
