# DairyMitra Trusted Dairy Knowledge Corpus

This directory stores curated, educational dairy extension reference documents kept strictly separate from application code and MongoDB operational data.

## Categories Covered
- `nutrition_and_fodder`: Balanced rations, green/dry fodder, mineral mixtures, clean water, seasonal feed planning.
- `milk_hygiene_and_quality`: Clean milk production, Fat/SNF testing, 4°C cold-chain storage, equipment sanitization.
- `animal_health_awareness`: Preventive hygiene, mastitis warning signs, heat stress management, veterinary consultation boundaries.
- `cooperative_operations_and_finance`: Shift-wise milk recording, feed inventory/advances, cash/bank working capital discipline.
- `hygiene_nutrition_health` (`hi`, `mr`): Hindi and Marathi extension summaries.

## Source & Metadata Policy
- Metadata for each document is tracked in `manifest.json` (`title`, `author_institution`, `source_origin`, `publication_date`, `category`, `language`).
- No copyrighted third-party textbooks or fabricated URLs/authors/dates are included.
- To add official ICAR, NDDB, or government TXT extension bulletins later, place the file in `knowledge_base/docs/`, add its verified metadata entry to `manifest.json`, and reload the in-memory `TfidfVectorizer (char_wb 3–5 n-grams)` + keyword index from the Admin Knowledge Base section (`reload_knowledge_base`). *(FAISS is not used; retrieval runs fully offline in memory.)*
