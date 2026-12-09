# Siltigna Data Integration

## Sources received (not in the repository)

| Source | What the importer finds | Rights |
| --- | --- | --- |
| *Amharic–Silt'e / Silt'e–Amharic Dictionary* (የአማርኛ-ስልጥኛ መዝገበ ቃላት), Hussein M. Musa, in consultation with SIL Ethiopia | **8,574 headwords** (the book states 8,582), 13,285 sense and sub-entry records, 93 example-sentence pairs, 2,955 "see also" links, parts of speech | © 2014, all rights reserved |
| *Silt'e Proverbs* (መህማቾት – የስልጤ ምሳሌያዊ አነጋገሮች), Hussein M. Musa & Awel Mohammed | **3,080 proverbs** (exactly the number the book states) with Amharic meanings; 683 with explanatory notes | 1995; this edition © 2015 |

The repository is public. **Never commit the PDFs or any extracted text.** The tests use synthetic fixtures with Latin placeholders.

## The publish gate

A learner, or the AI, sees an entry only when **both** are true:

1. Its **source** has `license_status` = `licensed`, `public_domain` or `own_content`.
2. The **entry** itself has `review_status = approved`.

This is enforced in one place, `app/siltigna/service.py::published()`. Every learner endpoint and the AI retrieval go through it.

## Workflow

```
Importer ──▶ entries: UNREVIEWED · source: PENDING_PERMISSION        (invisible)
                │
Admin records written permission (content:license, 2-step + password)  ──▶ source: LICENSED
                │
Reviewers: Approve / Edit / Needs changes / Reject (content:review)    ──▶ entry: APPROVED
                │
Visible in Siltigna page, dictionary search, quiz, and AI tutor (with citations)
```

- **Importing** (on the server, from a file you have):
  ```bash
  python -m app.siltigna.importer lexicon  /path/Amharic_Silte_Lexicon.pdf
  python -m app.siltigna.importer proverbs /path/Silte_Proverbs.pdf
  ```
  Imports are idempotent: re-running skips entries that are already there. The importer never sets a licence.
- **Recording a licence:** Review → Sources & licences. Marking a source `licensed` requires a written-permission reference (who, date, reference). Only admins can do it; it needs 2-step verification and a recent password, and it is audited (`content.license_changed`).
- **Reviewing:** Review → Review queue, filtered by status, type and search. Rejecting or requesting changes needs a comment. Editing approved content sends it back to `unreviewed`. Every action is stored in `siltigna_review_records` with the before and after values and a version number.
- **Verified English:** the dictionary has no English. A reviewer adding `english_text` is the verification.
- **Native-speaker suggestions:** students, parents, teachers and contributors can suggest corrections or new words, if they agree that Lisan may use them (30 per day). Child accounts cannot submit. A reviewer accepts or rejects:
  - Accepted corrections go back into the queue for approval.
  - New words go into the "Community contributions" source (`own_content`) as unreviewed.

## Record fields (master prompt §10)

| Prompt field | Column |
| --- | --- |
| Record ID | `siltigna_entries.id` |
| Source | `source_id` → `content_sources` (title, author, year, licence) + `source_ref` (page) |
| Original Siltigna text | `siltigna_text` (variants joined with ፥) |
| Amharic meaning | `amharic_text` |
| English meaning (if verified) | `english_text` (reviewer only) |
| Part of speech | `part_of_speech` (from the dictionary's abbreviations ስ ግ ቅ ተወ መፃ መዋ ተስ ረግ ቀአ) |
| Example sentence | `example_siltigna`, `example_amharic` |
| Dialect/variant | `dialect` |
| Review status, reviewer, date | `review_status`, `reviewed_by`, `reviewed_at` + history table |
| License status | `content_sources.license_status`, `permission_reference` |
| Version | `version` (+1 per edit) |

## Search

Ethiopic letters that sound the same (ሀ/ሐ/ኀ, ሰ/ሠ, አ/ዐ, ጸ/ፀ) are folded together, and punctuation is removed, so "ሐሰት" finds "ሀሰት". Exact matches come first. This is lexical search; pgvector semantic search can come later.

## AI tutor (RAG)

- Siltigna conversations (`sil`) can only be started once at least one entry is published.
- Retrieval runs when the conversation uses Siltigna or the message mentions Siltigna or Silt'e (ስልጥኛ/ስልጤ). Up to 6 approved, licensed entries are put in the prompt as `[S1] Siltigna: … | Amharic: …`.
- The model must use only those entries and list the labels it used in `sources`. **Labels that weren't supplied are dropped.** The chat shows the cited entries and their page references.
- If nothing matches, the model is told there is no approved reference and must say it doesn't know.
- No fine-tuning on unlicensed material.

## Before launch

- Get written permission from Hussein M. Musa (and SIL Ethiopia, if needed) for both books, then record it.
- Recruit native-speaker reviewers (`curriculum_reviewer` role) and plan review effort: about 16,000 entries.
- Spot-check imported entries against the printed pages. A few entries break across pages and may need editing.
