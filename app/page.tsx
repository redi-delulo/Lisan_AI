import { Suspense } from "react"

import { LanguageTutorComponent } from "@/components/language-tutor"

export default function Home() {
  return (
    <Suspense>
      <LanguageTutorComponent screen="" />
    </Suspense>
  )
}
