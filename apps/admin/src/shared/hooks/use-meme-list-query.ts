import { queryOptions, useQuery } from '@tanstack/react-query'

import {
  getMemeList,
  type MemeListQueryInput,
} from '@/features/memes/services/meme-dataset.service'

export function memeListQueryOptions(input: MemeListQueryInput = {}) {
  const normalizedInput = {
    search: input.search?.trim() || undefined,
    limit: input.limit ?? undefined,
    offset: input.offset ?? undefined,
  }

  return queryOptions({
    queryKey: [
      'meme-list',
      normalizedInput.search ?? '',
      normalizedInput.limit ?? null,
      normalizedInput.offset ?? null,
    ],
    queryFn: () => getMemeList({ data: normalizedInput }),
  })
}

export function useMemeListQuery(input: MemeListQueryInput = {}) {
  return useQuery(memeListQueryOptions(input))
}
