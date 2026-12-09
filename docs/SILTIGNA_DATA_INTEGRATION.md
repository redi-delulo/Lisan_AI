# Siltigna Data Integration

## Sources received (not committed)

| Source | Contents | Rights |
| --- | --- | --- |
| *Amharic–Silt'e / Silt'e–Amharic Dictionary* (የአማርኛ-ስልጥኛ መዝገበ ቃላት), Hussein M. Musa, in consultation with SIL Ethiopia | About 8,582 Amharic headwords with Silt'e equivalents, part of speech, derived forms and cross-references. Unicode Ethiopic text (Abyssinica SIL), so it can be parsed by machine. **No English glosses.** | © 2014, **all rights reserved** |
| *Silt'e Proverbs* (መህማቾት – የስልጤ ምሳሌያዊ አነጋገሮች), Hussein M. Musa & Awel Mohammed | About 3,080 Silt'e proverbs with Amharic meanings, plus a cultural and historical introduction. Pages are laid out as printed booklet spreads. | Originally 1995; this edition © 2015 |

**These files are not in the repository** (it is public). Nothing from them is published or used by the AI until written permission is recorded.

## Steps to unlock

1. Get written permission from the author (and SIL Ethiopia if needed) for use in a commercial learning app, including AI retrieval.
2. Record the permission (who, scope and date) in the licensing record created in Phase 4.
3. Run the importer. It loads entries with `license_status = pending_permission` and `review_status = unreviewed`.
4. Native-speaker reviewers approve entries. Only `approved` + `licensed` entries are shown or retrieved.

## Phase 4 plan

- Tables `siltigna_dictionary`, `siltigna_review_records`, `translation_reviews` with the fields in master prompt §10: record ID, source, Silt'e text, Amharic meaning, verified English meaning, part of speech, example, dialect, review status, reviewer, review date, license status.
- A parser for the dictionary's entry format (headword · POS abbreviation · numbered senses in `{…}` · `ተመ.` cross-references).
- Review queue for `curriculum_reviewer`, and correction submissions from native speakers.
- RAG over approved entries only, with source attribution and versioning. Siltigna tutoring (`sil`) opens only after this.
- No fine-tuning on unlicensed material.
