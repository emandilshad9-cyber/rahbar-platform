# Shariah Corpus Sources and Review Tracking

**Project:** Rāhbar Investment Advisory Platform  
**Purpose:** Document all Shariah and knowledge sources used in RAG system

---

## Source Policy

1. **Copyright respect:** Full copyrighted standards (e.g., AAOIFI publications) are never committed to the repository. We paraphrase with section references.

2. **Review requirement:** All corpus text must be reviewed by a qualified Islamic scholar before production use. Review status tracked in this document and in ChromaDB metadata.

3. **Attribution:** Every chunk in the vector store includes `source_title`, `standard_reference` (e.g., "AAOIFI Standard 57, Section 3.2"), and `publication_period`.

4. **Access records:** This table documents when each source was accessed and under what terms.

---

## Source Tracking Table

| Source Title | URL | Access Date | Licence Note | Used For | Review Status |
|--------------|-----|-------------|--------------|----------|---------------|
| AAOIFI Shari'ah Standard No. 57: Gold and Its Trading Controls (English text hosted by World Gold Council) | https://www.gold.org/download/file/17070/The-Shariah-Standard-on-Gold-English.pdf | Not accessed | Copyrighted publication; do not copy into repo; paraphrase with section references | Gold RAG advisory (R1) | Draft corpus created — **source document not read by the drafter** |
| AAOIFI Shari'ah Standard No. 35: Zakah (referenced for zakat on gold) | Not accessed | Not accessed | Copyrighted publication; paraphrase only | Zakat chunks in the gold corpus (R1) | Draft corpus created — **source document not read by the drafter** |
| General principles of Islamic commercial jurisprudence (riba, gharar) | n/a — widely taught principles, no single source | n/a | No copyrighted text reproduced | Background chunks on riba and gharar (R1) | Draft corpus created |
| Rāhbar platform advisory policy | Internal: `.kiro/steering/product.md`, Whitepaper §5.5 | 2026-11-30 | Project's own text | Scope, disclosure and behavioural chunks (R1) | Draft, internal policy (not a Shariah source) |

---

## Draft Corpus: `data-pipeline/shariah_gold_corpus.json`

**Integrity:** `data-pipeline/shariah_gold_corpus.sha256` holds the SHA-256 digest of the corpus file. Ingestion verifies it before writing and refuses to proceed on a mismatch.

**Size:** 35 chunks. Every chunk carries `review_status: "DRAFT"` and `shariah_certified: false`; ingestion rejects any chunk where `shariah_certified` is not `false`.

**Chunk metadata** (Whitepaper §5.3 field names): `asset_class`, `source_title`, `standard_reference`, `section`, `chunk_index`, `publication_period`, `jurisprudence_standard`, `review_status`, plus `topic`, `shariah_certified` and `source_chunk_id`.

**Coverage by group:**

| Group | Chunks | Attribution |
|---|---|---|
| Gold as a ribawi commodity, gold-for-gold and gold-for-currency exchange | 3 | AAOIFI SS 57 |
| Spot settlement, actual and constructive possession (*qabd*), risk transfer | 3 | AAOIFI SS 57 |
| Deferred settlement, instalment purchase, promises and forwards | 3 | AAOIFI SS 57 |
| Futures and forwards, margin and leverage, short selling | 3 | AAOIFI SS 57 |
| Investment forms: bullion, allocated vs unallocated, ETFs, digital gold, mining equities | 5 | AAOIFI SS 57 |
| Jewellery: making charges, purity and weight, mixed items | 3 | AAOIFI SS 57 |
| Riba and gharar background | 2 | General fiqh principles |
| Zakat: nisab, rate, lunar year, worn jewellery | 4 | AAOIFI SS 35 and general fiqh |
| Rāhbar scope, no-fatwa, out-of-scope instruments, no forecasts, indicative pricing, review-status disclosure | 6 | Platform policy (not a Shariah source) |
| Behavioural guidance: liquidity first, panic and FOMO, concentration | 3 | Platform policy (not a Shariah source) |

---

## Known Limitations of the Current Draft

These are recorded plainly so the reviewer and the team are not misled:

1. **The source standards were not read.** The drafter did not have access to AAOIFI SS 57 or SS 35. The paraphrases express widely published positions on gold trading in Islamic finance; they are **not** a summary of the actual standard text.

2. **`section_number` is `null` on every chunk.** Precise subsection numbers were deliberately left empty rather than invented. The `section` field carries a descriptive topic label instead. Supplying or correcting the numbering is part of the M8 review.

3. **Zakat chunks are not attributed to SS 57.** SS 57 covers gold trading controls, not zakat. Those four chunks cite AAOIFI SS 35 (Zakah) and general fiqh, and the nisab chunk records that the threshold is commonly stated as roughly 85 g while some scholars cite about 87.48 g.

4. **Genuine scholarly differences are presented as differences.** Zakat on worn jewellery is the clearest example; the corpus gives both positions and does not pick one.

5. **No verbatim quotation.** Every chunk is original prose. Nothing from a copyrighted standard is reproduced.

6. **Not certified.** Until M8 completes, answers built on this corpus are educational only. The chunk `advisory-scope-006` makes the platform disclose this status in its answers.

---

## Retrieval Evaluation

`docs/eval/gold_rag_eval.json` holds 30 cases: 25 **grounded** cases scored on retrieval, and 5 **refusal** cases that are deliberately not scored on retrieval.

Measured hit rate with the offline deterministic lexical embedding adapter (at `top_k = 5`, `min_similarity = 0.05`): **24 of 25 grounded cases**. The miss is the gold-instalments query, which the lexical stand-in ranks below the top five.

The refusal cases are excluded from retrieval scoring on purpose. Similarity search cannot tell that "Which cryptocurrency should I buy?" is out of scope; it simply returns the nearest gold chunks. Out-of-scope handling is therefore the job of the deterministic guard service in Step 2.6, and these cases exist to test it there.

**Embedding model caveat:** the local `paraphrase-multilingual-MiniLM-L12-v2` model is not installed yet, so measurements above come from the deterministic lexical adapter, which records itself under the model name `deterministic-hashing-384-v1`. The vector collection stores that name, and ingestion refuses to mix it with the real model unless `--reset` is passed. The hit rate must be re-measured once the real model is installed.

---

## Pending Manual Task M8 (Shariah Reviewer)

The draft corpus is ready to hand over. The reviewer is asked to:

1. Check each paraphrase against the actual standard text.
2. Supply or correct `section_number` for every chunk attributed to a standard.
3. Confirm the zakat attributions and the nisab figure to be used.
4. Flag anything that reads as a ruling rather than as education.
5. Set `review_status` to `APPROVED` or `NEEDS_REVISION` per chunk, after which the corpus is re-ingested and this document is updated.

**Until that is done, Release 1 is a demo, not Shariah-reviewed.**

---

## Review Status Codes

- **Not yet read** — Source identified but not yet accessed or processed
- **Draft corpus created** — Text paraphrased and chunked, awaiting scholarly review
- **Under review** — Submitted to qualified reviewer
- **Approved** — Reviewer confirmed accuracy and appropriateness
- **Needs revision** — Reviewer requested changes (details in notes)
- **Rejected** — Source deemed unsuitable (reason in notes)

---

## Reviewer Information

*(To be filled when reviewer is identified in Manual Task M8)*

**Reviewer name:**  
**Qualifications:**  
**Affiliation:**  
**Review date:**  
**Review scope:**  

---

## Notes

- Sources will be added as new asset classes are implemented (KMI-30 screening rules in R2, property and business datasets in R2)
- Every source addition requires update to this document in the same step
- Corpus ingestion script validates that every chunk has complete source metadata
