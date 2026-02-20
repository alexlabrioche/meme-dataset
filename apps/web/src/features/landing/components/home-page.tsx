import { Button } from '@/shared/components/ui/button'

export function HomePage() {
  return (
    <div className="flex h-screen items-center justify-center">
      <div className="text-center">
        <h1 className="text-4xl font-bold mb-4">Welcome to the Home Page</h1>
        <p className="text-lg text-gray-600">
          This is the landing page of our application.
        </p>
        <Button>
          <a href="/create">Get Started</a>
        </Button>
      </div>
    </div>
  )
}
