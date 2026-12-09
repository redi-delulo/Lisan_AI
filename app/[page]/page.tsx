import { notFound } from "next/navigation"
import { Suspense } from "react"

import { LanguageTutorComponent } from "@/components/language-tutor"
import { isScreen } from "@/lib/routes"

export default async function AppScreen({ params }: { params: Promise<{ page: string }> }) {
  const { page } = await params
  if (!isScreen(page)) notFound()
  return (
    <Suspense>
      <LanguageTutorComponent screen={page} />
    </Suspense>
  )
}
