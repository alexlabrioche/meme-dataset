import { createFileRoute } from '@tanstack/react-router'
import { MemeListPage } from '@/features/memes/components/meme-list-page'
import { memeListQueryOptions } from '@/shared/hooks/use-meme-list-query'

export const Route = createFileRoute('/meme-list')({
  loader: ({ context }) =>
    context.queryClient.ensureQueryData(memeListQueryOptions()),
  component: MemeListPage,
})
