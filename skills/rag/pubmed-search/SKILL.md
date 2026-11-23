---
name: pubmed-search
description: Search biomedical literature, clinical studies, and molecular biology papers on PubMed via NCBI E-utilities. Use when searching PubMed, finding biomedical research papers, retrieving abstracts by PMID, or verifying scientific claims with peer-reviewed medical publications.
---

Search and retrieve biomedical literature from PubMed using NCBI E-utilities API (`esearch` and `efetch`), parse full abstracts and citation metadata, and deliver structured summaries or reference files.

Resolve `<skill_dir>` to the directory containing this file. The runnable CLI script is `<skill_dir>/scripts/pubmed_search.py`. It is configured with `pyproject.toml` and PEP 723 inline script metadata for `uv`. Run with `uv run "<skill_dir>/scripts/pubmed_search.py" --help` (or fall back to `python3`).

## Workflow

1. **Formulate the query**:
   Convert the user's research topic into targeted PubMed search syntax:
   - Use double quotes for exact phrases (e.g., `"chimeric antigen receptor"`).
   - Use standard boolean operators (`AND`, `OR`, `NOT`) in uppercase.
   - Restrict fields when precision is needed: `[tiab]` (title/abstract), `[mesh]` (MeSH terms), `[au]` (author), `[ta]` (journal title).
   - If looking for foundational knowledge or overview, append `AND review[Publication Type]`.

2. **Execute retrieval via CLI**:
   Run `<skill_dir>/scripts/pubmed_search.py` using `uv run` (or `python3`):
   - **Basic search**:
     ```bash
     uv run "<skill_dir>/scripts/pubmed_search.py" -q "query" -n 5
     ```
   - **Date-bounded search** (e.g. past 3 years):
     ```bash
     uv run "<skill_dir>/scripts/pubmed_search.py" -q "query" -n 10 --min-date 2023
     ```
   - **Sort by latest publication date** (default is `relevance`):
     ```bash
     uv run "<skill_dir>/scripts/pubmed_search.py" -q "query" -s pub_date -n 5
     ```
   - **Rich terminal visualization** (panels, colored tags for interactive terminal inspection):
     ```bash
     uv run "<skill_dir>/scripts/pubmed_search.py" -q "query" -n 3 --format rich
     ```
   - **Export to BibTeX or JSON file** (when user asks for file artifact):
     ```bash
     uv run "<skill_dir>/scripts/pubmed_search.py" -q "query" --format bibtex -o references.bib
     uv run "<skill_dir>/scripts/pubmed_search.py" -q "query" --format json -o papers.json
     ```

3. **Synthesize and deliver**:
   - For in-chat responses, synthesize the key findings from the retrieved abstracts to answer the user's underlying question, rather than dumping raw abstracts.
   - Reference literature with title, first author, year, journal, and clickable links for PMID (`https://pubmed.ncbi.nlm.nih.gov/<pmid>/`) and DOI (`https://doi.org/<doi>`).
   - If an output file was generated with `-o`, provide the clickable file link in the workspace.

## Reference

### Query Syntax Quick Guide

| Target | Syntax Example | Notes |
| :--- | :--- | :--- |
| Title/Abstract | `"solid tumor"[tiab]` | Matches title or abstract words |
| MeSH Major Topic | `"Neoplasms"[majr]` | Focused on primary subject heading |
| Review Articles | `review[pt]` or `review[Publication Type]` | Limits to reviews |
| Author Search | `Zhang F[au]` | Last name + initials |
| Journal Filter | `Nature[ta]` or `Cell[ta]` | Match specific journal title |

### Handling Edge Cases

- **Zero hits returned**: Check for overly specific phrasing or misspelled terms. Drop strict field tags (change `[tiab]` to unconstrained terms) and retry with broader MeSH terms.
- **Large volume of hits (>1,000)**: Narrow query using `AND` operators, date filters (`--min-date`), or restrict focus to reviews (`AND review[pt]`).
- **Rate limit (429 HTTP error)**: The script handles automatic exponential backoff. For heavy query batches, set the environment variable `NCBI_API_KEY` or pass `--api-key <key>` to lift rate limit from 3 req/s to 10 req/s.

## Completion

Verify that:
1. The retrieved papers directly answer the scientific question with verified PMIDs and DOIs.
2. If an export file was requested, the target file (`.bib`, `.md`, or `.json`) exists locally and contains valid entries.
