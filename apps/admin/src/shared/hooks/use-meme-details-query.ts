import { queryOptions, useQuery } from '@tanstack/react-query'

import { getMemeDetails } from '@/features/memes/services/meme-dataset.service'

export function memeDetailsQueryOptions(imageId: number) {
  return queryOptions({
    queryKey: ['meme-details', imageId],
    queryFn: () =>
      getMemeDetails({
        data: { image_id: imageId },
      }),
  })
}

export function useMemeDetailsQuery(imageId: number) {
  return useQuery({
    ...memeDetailsQueryOptions(imageId),
    enabled: Number.isFinite(imageId) && imageId > 0,
  })
}
