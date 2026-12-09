# Exam preparation (Phase 6)

## What students get

- **Quizzes and mock exams** published by teachers, filtered by grade (School → Exam practice).
- **Chapter practice**: up to 5 random approved questions linked to one chapter, from the chapter page.
- **Results**: score, pass/fail, correct answers and explanations (if the exam allows it), and the textbook page for questions drafted from a book.
- **My results**: real numbers from finished attempts only — attempts, questions answered, % correct, average and last score per subject.
- Parents see a linked child's results in Family → child → Exam results (scores only).

## Question bank

Types: multiple choice (2–6 options, one correct), true/false, short answer (list of accepted answers).
Short answers are marked by exact match after normalising case, spaces, punctuation and Ethiopic letter variants (ሀ/ሐ/ኀ, ሰ/ሠ, አ/ዐ, ጸ/ፀ). There is no AI marking.

Workflow: draft → submit → **another person** approves (or asks for changes) → approved. Any edit sends it back to draft.
A question used in an attempt or a published exam is **locked**; retire it and write a new one so past results stay correct.

### AI drafts

On an approved chapter of a licensed textbook, “Draft questions with AI” asks the configured provider for questions using only that chapter's text.
Each draft must cite one of the excerpt labels we sent; drafts with invented pages or broken answers are thrown away and counted as rejected.
Drafts are saved with the source page and stay invisible to students until a reviewer approves them. Provider calls are adults-only (staff), rate-limited (20/hour) and recorded in usage.

## Exams (assessments)

Settings: title, quiz or mock exam, instructions, time limit (optional, 1–300 min), pass mark, whether to show answers afterwards.
Questions must come from the exam's grade and subject. Publishing (`content:publish`) needs at least one question and **every** question approved.
Published exams can't be edited; archive and create a new one.

## Rules enforced on the server

- Answers and explanations are never sent before an attempt is closed.
- One open attempt per exam: starting again resumes it.
- Timer: `due_at` is set on the server; answers after `due_at + 30 s` are refused and the attempt is marked with what was saved. The browser counts down using the server's clock.
- Students can only see their own attempts (other IDs return 404). 30 starts per hour per student.

## Not included yet

Essay questions and teacher marking; question images and maths formulas; past national exam (ESSLCE) papers — these need a licence first; class/teacher dashboards; re-linking questions when a new textbook version replaces chapter IDs.
