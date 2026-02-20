import { queryOptions, useQuery } from '@tanstack/react-query'

import { getMemeImageDataUrl } from '@/features/memes/services/meme-dataset.service'

export function memeImageQueryOptions(imageId: number) {
  return queryOptions({
    queryKey: ['meme-image', imageId],
    queryFn: () =>
      getMemeImageDataUrl({
        data: { image_id: imageId },
      }),
  })
}

export function useMemeImageQuery(imageId: number) {
  return useQuery({
    ...memeImageQueryOptions(imageId),
    enabled: Number.isFinite(imageId) && imageId > 0,
  })
}
