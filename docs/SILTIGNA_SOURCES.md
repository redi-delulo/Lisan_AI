# Siltigna sources — what we can use, and how

Siltigna (Silt'e, ስልጥኘ) has very little free, openly licensed learning material.
This page lists every source we found, its licence, and what Lisan does with it.
Rule: nothing goes to learners unless the licence allows it **and** a native-speaker reviewer approves it.

Last checked: 2026-12-09.

## In use now

| Source | Licence | What we use | Where |
|---|---|---|---|
| Wikipedia, "Silt'e language" | CC BY-SA 4.0 | General facts: where it is spoken, script, 10 vowels vs 7 letter forms, example words that show long/short vowels | `backend/app/siltigna/guide.py` → `GET /siltigna/guide`, website and app "Sounds & spelling" |
| Native-speaker suggestions | Contributor agrees to publication (`agree_to_license`) | New words and corrections, after reviewer approval | `POST /siltigna/suggestions`, admin review queue |

The AI tutor receives only the **sound and spelling rules** from the guide (`ai_notes()`), never words.
It still may not give any Siltigna word that is not in the reviewed, published data.

## Found but not used yet

| Source | Licence | Why not yet | Next step |
|---|---|---|---|
| Gutt & Hussein Mohammed (1997), *Silt'e–Amharic–English Dictionary* (AAU Press), and the SIL/Hussein Mohammed Musa lexicon export (2014) | © All rights reserved | Needs written permission. We hold a parsed copy (13,285 records, 3,080 proverbs) **outside the repo**; it stays unpublished | Send the permission request letter to SIL Ethiopia and Hussein Mohammed Musa |
| *Silt'e Proverbs* (2015) | © All rights reserved | Needs written permission | Same letter |
| PanLex (panlex.org) | CC0 (public domain) | Download hosts are blocked from our build machine; vocab.panlex.org refuses automated reads | Allow `db.panlex.org` (or a Hugging Face mirror) and import as **unreviewed** drafts only |
| ASJP database (Gutt 1983 word list) | CC BY 4.0 | About 40 words in a phonetic code, not Ethiopic letters; too small and hard for learners | Use only as a reviewer cross-check |
| Gutt, *Concise grammar of Silt'e* (1997); Leslau (1979) *Etymological Dictionary of Gurage*; Hussein Mohammed Musa, AAU MA thesis (2010) | © | Reference reading for reviewers only | Libraries / authors |

## Rules for any new source

1. Record the licence and a link in this file before importing anything.
2. Import as **draft**; only reviewers can approve (`content:review`) and publish (`content:publish`).
3. Keep `source_title` and `source_ref` on every entry; the app shows the source under each word.
4. Never commit copyrighted text to this public repository.
