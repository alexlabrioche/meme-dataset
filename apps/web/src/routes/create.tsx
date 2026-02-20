import { MemeCreatorPage } from '@/features/meme-creator/components/meme-creator-page'
import { createFileRoute } from '@tanstack/react-router'

export const Route = createFileRoute('/create')({ component: MemeCreatorPage })
