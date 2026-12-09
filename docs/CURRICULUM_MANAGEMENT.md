# Curriculum and textbook management (Phase 5)

## Structure

Curriculum → Grade (1–12) → GradeSubject → Textbook → TextbookVersion → Chapter → Lesson.
Each version's text is split into page-tagged passages (`document_chunks`).

Migration 0006 seeds one curriculum (`et-general-education`), Grades 1–12 and 13 subjects.
**No subject is linked to any grade automatically.** An administrator (`curriculum:manage`) adds subjects to grades
on the Content → Curriculum tab after checking the official Ministry of Education curriculum.

## Workflow

1. **Create textbook** (`content:create`): grade + subject, display title, language, source (title, author/publisher, year),
   and whether the licence allows student downloads. A source record is created with licence status `pending_permission`.
2. **Upload a file** (PDF, DOCX or TXT, max `MAX_UPLOAD_MB`). The server checks the file signature, rejects PDFs with
   JavaScript/launch actions and DOCX files with macros, optionally scans with ClamAV, and stores it under a random key.
3. **Processing** (background): text is extracted page by page, chapters are proposed from headings
   (`Unit 1`, `Chapter 1`, `ምዕራፍ 1`, `ክፍል 1`; table-of-contents lines are skipped) and passages are attached to chapters.
   Scanned PDFs without a text layer fail with a clear message (OCR is not included).
4. **Review** (`content:review`): fix chapter titles and page ranges, add missing chapters, approve or reject each one.
5. **Licence** (`content:license`): Review → Sources & licences. Set `licensed` (or `public_domain` / `own_content`) with a reference.
6. **Publish** (`content:publish`): needs a valid licence and at least one approved chapter. The previously published version is archived.
7. **Lessons**: teachers write lessons per chapter, submit them, and a different reviewer approves or asks for changes. Editing an approved lesson sends it back to draft.

## What students see

Only published versions of licensed books, only approved chapters, only approved lessons.
"Ask the AI" answers use passages from the chapter; textbook facts carry a page label and are shown separately from the AI's own explanation.
Labels the model invents are dropped. The file itself is downloadable only when the licence allows it.

## Not included yet

OCR for scanned books; vector (semantic) search — retrieval is lexical for now; bulk import.
