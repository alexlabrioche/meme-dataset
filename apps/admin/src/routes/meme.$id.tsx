import { createFileRoute, notFound } from '@tanstack/react-router'

import { MemeDetailsPage } from '@/features/memes/components/meme-details-page'
import { memeDetailsQueryOptions } from '@/shared/hooks/use-meme-details-query'

function parseImageId(idParam: string) {
  const imageId = Number.parseInt(idParam, 10)

  if (!Number.isFinite(imageId) || imageId <= 0) {
    throw notFound()
  }

  return imageId
}

export const Route = createFileRoute('/meme/$id')({
  loader: async ({ context, params }) => {
    const imageId = parseImageId(params.id)
    const meme = await context.queryClient.ensureQueryData(
      memeDetailsQueryOptions(imageId),
    )

    if (!meme) {
      throw notFound()
    }

    return { imageId }
  },
  component: MemeDetailsRouteComponent,
})

function MemeDetailsRouteComponent() {
  const { imageId } = Route.useLoaderData()
  return <MemeDetailsPage imageId={imageId} />
}
