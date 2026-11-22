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
| AAOIFI Shari'ah Standard No. 57: Gold and Its Trading Controls (English text hosted by World Gold Council) | https://www.gold.org/download/file/17070/The-Shariah-Standard-on-Gold-English.pdf | | Copyrighted publication; do not copy into repo; paraphrase with section references | Gold RAG advisory (R1) | Not yet read |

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
