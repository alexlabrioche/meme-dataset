import { HomePage } from '@/features/landing/components/home-page'
import { createFileRoute } from '@tanstack/react-router'

export const Route = createFileRoute('/')({ component: HomePage })
