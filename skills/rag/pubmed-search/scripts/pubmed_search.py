#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "httpx>=0.24.1",
#     "rich>=13.8.1",
# ]
# ///
"""
PubMed E-utilities Search and Retrieval CLI
Queries NCBI Entrez E-utilities API to search literature, retrieve metadata,
and extract abstracts. Supports `uv run` with httpx & rich, with automatic
fallback to Python standard library urllib if third-party packages are unavailable.
"""

import argparse
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional

# Optional third-party imports
try:
    import httpx
    HAS_HTTPX = True
except ImportError:
    import urllib.error
    import urllib.parse
    import urllib.request
    HAS_HTTPX = False

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text
    HAS_RICH = True
except ImportError:
    HAS_RICH = False

NCBI_ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
NCBI_EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
DEFAULT_TOOL_NAME = "antigravity-pubmed-search"


def _http_get_with_retry(
    url: str,
    params: Dict[str, str],
    max_retries: int = 3,
    delay: float = 0.35,
) -> str:
    """Send an HTTP GET request with retry backoff and rate limit delay."""
    time.sleep(delay)
    email = params.get("email", "agent@example.com")
    headers = {
        "User-Agent": f"{DEFAULT_TOOL_NAME}/1.0 (mailto:{email})"
    }

    backoff = 1.0

    if HAS_HTTPX:
        client = httpx.Client(timeout=20.0, headers=headers, follow_redirects=True)
        try:
            for attempt in range(max_retries):
                try:
                    resp = client.get(url, params=params)
                    if resp.status_code == 429 or resp.status_code >= 500:
                        if attempt == max_retries - 1:
                            resp.raise_for_status()
                        time.sleep(backoff)
                        backoff *= 2
                        continue
                    resp.raise_for_status()
                    return resp.text
                except (httpx.HTTPError, httpx.TimeoutException) as e:
                    if attempt == max_retries - 1:
                        raise RuntimeError(f"HTTP request to {url} failed: {e}")
                    time.sleep(backoff)
                    backoff *= 2
        finally:
            client.close()
    else:
        # Fallback to urllib
        encoded_params = urllib.parse.urlencode(params)
        full_url = f"{url}?{encoded_params}"
        req = urllib.request.Request(full_url, headers=headers)
        for attempt in range(max_retries):
            try:
                with urllib.request.urlopen(req, timeout=20) as resp:
                    return resp.read().decode("utf-8", errors="replace")
            except urllib.error.HTTPError as e:
                if e.code == 429 or e.code >= 500:
                    if attempt == max_retries - 1:
                        raise
                    time.sleep(backoff)
                    backoff *= 2
                else:
                    raise
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == max_retries - 1:
                    raise
                time.sleep(backoff)
                backoff *= 2

    raise RuntimeError(f"Failed to fetch {url} after {max_retries} attempts.")


def search_pubmed_pmids(
    query: str,
    retmax: int = 10,
    sort: str = "relevance",
    min_date: Optional[str] = None,
    max_date: Optional[str] = None,
    api_key: Optional[str] = None,
    email: Optional[str] = None,
) -> Dict[str, Any]:
    """Search PubMed and return matched PMIDs and query metadata."""
    params = {
        "db": "pubmed",
        "term": query,
        "retmax": str(retmax),
        "retmode": "json",
        "sort": sort,
        "tool": DEFAULT_TOOL_NAME,
        "email": email or os.environ.get("NCBI_EMAIL", "agent@example.com"),
    }
    if api_key:
        params["api_key"] = api_key
    if min_date:
        params["mindate"] = min_date
        params["datetype"] = "pdat"
    if max_date:
        params["maxdate"] = max_date
        params["datetype"] = "pdat"

    delay = 0.12 if api_key else 0.35
    raw_json = _http_get_with_retry(NCBI_ESEARCH_URL, params, delay=delay)
    try:
        data = json.loads(raw_json)
        result = data.get("esearchresult", {})
        return {
            "count": int(result.get("count", 0)),
            "retmax": int(result.get("retmax", 0)),
            "idlist": result.get("idlist", []),
            "query_translation": result.get("querytranslation", ""),
        }
    except Exception as e:
        raise ValueError(f"Failed to parse ESearch JSON response: {e}\nRaw: {raw_json[:200]}")


def fetch_pubmed_details(
    pmids: List[str],
    api_key: Optional[str] = None,
    email: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Fetch article details (XML) for a list of PMIDs."""
    if not pmids:
        return []

    params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
        "tool": DEFAULT_TOOL_NAME,
        "email": email or os.environ.get("NCBI_EMAIL", "agent@example.com"),
    }
    if api_key:
        params["api_key"] = api_key

    delay = 0.12 if api_key else 0.35
    xml_data = _http_get_with_retry(NCBI_EFETCH_URL, params, delay=delay)
    return parse_pubmed_xml(xml_data)


def parse_pubmed_xml(xml_string: str) -> List[Dict[str, Any]]:
    """Parse PubMed XML into structured article dictionaries."""
    try:
        root = ET.fromstring(xml_string)
    except ET.ParseError as e:
        raise ValueError(f"XML parsing error: {e}")

    articles = []

    for article_elem in root.findall(".//PubmedArticle"):
        pmid_elem = article_elem.find(".//MedlineCitation/PMID")
        pmid = pmid_elem.text.strip() if pmid_elem is not None and pmid_elem.text else ""

        # Title
        title_elem = article_elem.find(".//MedlineCitation/Article/ArticleTitle")
        title = "".join(title_elem.itertext()).strip() if title_elem is not None else "No Title"

        # Journal & Year
        journal_elem = article_elem.find(".//MedlineCitation/Article/Journal/Title")
        journal_iso = article_elem.find(".//MedlineCitation/Article/Journal/ISOAbbreviation")
        journal = ""
        if journal_iso is not None and journal_iso.text:
            journal = journal_iso.text.strip()
        elif journal_elem is not None and journal_elem.text:
            journal = journal_elem.text.strip()

        pub_year = ""
        pub_date_elem = article_elem.find(".//MedlineCitation/Article/Journal/JournalIssue/PubDate")
        if pub_date_elem is not None:
            year_elem = pub_date_elem.find("Year")
            if year_elem is not None and year_elem.text:
                pub_year = year_elem.text.strip()
            else:
                medline_date = pub_date_elem.find("MedlineDate")
                if medline_date is not None and medline_date.text:
                    match = re.search(r"\b(19\d\d|20\d\d)\b", medline_date.text)
                    if match:
                        pub_year = match.group(1)
        if not pub_year:
            art_year = article_elem.find(".//MedlineCitation/Article/ArticleDate/Year")
            if art_year is not None and art_year.text:
                pub_year = art_year.text.strip()

        # Authors
        authors = []
        for author_elem in article_elem.findall(".//MedlineCitation/Article/AuthorList/Author"):
            last_name = author_elem.find("LastName")
            fore_name = author_elem.find("ForeName")
            initials = author_elem.find("Initials")
            collab = author_elem.find("CollectiveName")

            if collab is not None and collab.text:
                authors.append(collab.text.strip())
            elif last_name is not None and last_name.text:
                name_parts = [last_name.text.strip()]
                if fore_name is not None and fore_name.text:
                    name_parts.append(fore_name.text.strip())
                elif initials is not None and initials.text:
                    name_parts.append(initials.text.strip())
                authors.append(" ".join(name_parts))

        # DOI
        doi = ""
        for article_id in article_elem.findall(".//PubmedData/ArticleIdList/ArticleId"):
            if article_id.get("IdType") == "doi" and article_id.text:
                doi = article_id.text.strip()
                break

        # Abstract
        abstract_parts = []
        abstract_elem = article_elem.find(".//MedlineCitation/Article/Abstract")
        if abstract_elem is not None:
            for text_elem in abstract_elem.findall("AbstractText"):
                label = text_elem.get("Label")
                content = "".join(text_elem.itertext()).strip()
                if label:
                    abstract_parts.append(f"**{label.capitalize()}**: {content}")
                else:
                    abstract_parts.append(content)
        abstract = "\n\n".join(abstract_parts) if abstract_parts else "No abstract available."

        # Publication Types
        pub_types = []
        for pt_elem in article_elem.findall(".//MedlineCitation/Article/PublicationTypeList/PublicationType"):
            if pt_elem.text:
                pub_types.append(pt_elem.text.strip())

        articles.append({
            "pmid": pmid,
            "title": title,
            "authors": authors,
            "journal": journal,
            "year": pub_year,
            "doi": doi,
            "abstract": abstract,
            "pub_types": pub_types,
            "pubmed_url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "",
            "doi_url": f"https://doi.org/{doi}" if doi else "",
        })

    return articles


def format_markdown(articles: List[Dict[str, Any]], query_meta: Dict[str, Any]) -> str:
    """Render articles as clean, structured Markdown."""
    lines = []
    lines.append("# PubMed Literature Search Results")
    lines.append(f"**Total Hits**: {query_meta.get('count', len(articles))} | **Returned**: {len(articles)}")
    if query_meta.get("query_translation"):
        lines.append(f"**NCBI Query Translation**: `{query_meta['query_translation']}`")
    lines.append("")

    if not articles:
        lines.append("*No matching publications found.*")
        return "\n".join(lines)

    for idx, art in enumerate(articles, 1):
        lines.append(f"### {idx}. {art['title']}")
        author_str = ", ".join(art["authors"][:5])
        if len(art["authors"]) > 5:
            author_str += f" et al. ({len(art['authors'])} total)"
        lines.append(f"- **Authors**: {author_str or 'Not specified'}")
        lines.append(f"- **Journal**: *{art['journal']}* ({art['year'] or 'Unknown Year'})")
        
        links = []
        if art["pmid"]:
            links.append(f"PMID: [{art['pmid']}]({art['pubmed_url']})")
        if art["doi"]:
            links.append(f"DOI: [{art['doi']}]({art['doi_url']})")
        lines.append(f"- **Identifiers**: {' | '.join(links) if links else 'None'}")
        
        if art.get("pub_types"):
            lines.append(f"- **Publication Type**: {', '.join(art['pub_types'])}")
        
        lines.append("")
        lines.append("**Abstract**:")
        lines.append(art["abstract"])
        lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def render_rich(articles: List[Dict[str, Any]], query_meta: Dict[str, Any]):
    """Render articles using Rich panels for terminal display."""
    if not HAS_RICH:
        print(format_markdown(articles, query_meta))
        return

    console = Console()
    console.print(
        Panel.fit(
            f"[bold cyan]PubMed Literature Search[/bold cyan]\n"
            f"[dim]Hits:[/dim] {query_meta.get('count', len(articles))} | "
            f"[dim]Returned:[/dim] {len(articles)}\n"
            f"[dim]Query Translation:[/dim] {query_meta.get('query_translation', 'N/A')}",
            border_style="cyan",
        )
    )

    for idx, art in enumerate(articles, 1):
        author_str = ", ".join(art["authors"][:4])
        if len(art["authors"]) > 4:
            author_str += f" et al. ({len(art['authors'])} total)"

        meta_table = Table.grid(padding=(0, 1))
        meta_table.add_column(style="bold cyan", justify="right")
        meta_table.add_column(style="white")

        meta_table.add_row("Authors:", author_str or "Not specified")
        meta_table.add_row("Journal:", f"[italic]{art['journal']}[/italic] ({art['year'] or 'Unknown'})")
        meta_table.add_row("PMID:", f"[link={art['pubmed_url']}]{art['pmid']}[/link]")
        if art["doi"]:
            meta_table.add_row("DOI:", f"[link={art['doi_url']}]{art['doi']}[/link]")

        console.print(
            Panel(
                Text.assemble(
                    (f"#{idx} ", "bold magenta"),
                    (art["title"], "bold white"),
                ),
                subtitle=f"PMID: {art['pmid']}",
                border_style="blue",
            )
        )
        console.print(meta_table)
        console.print("\n[bold yellow]Abstract:[/bold yellow]")
        console.print(art["abstract"])
        console.print("-" * 60)


def format_bibtex(articles: List[Dict[str, Any]]) -> str:
    """Render articles in BibTeX format."""
    entries = []
    for art in articles:
        if not art["pmid"]:
            continue
        first_author = "Unknown"
        if art["authors"]:
            first_author = art["authors"][0].split()[0]
            first_author = re.sub(r"\W+", "", first_author)
        year = art["year"] or "XXXX"
        cite_key = f"{first_author}{year}_{art['pmid']}"

        authors_bib = " and ".join(art["authors"]) if art["authors"] else "Unknown"
        title_escaped = art["title"].replace("{", "\\{").replace("}", "\\}")

        entry_lines = [
            f"@article{{{cite_key},",
            f"  title = {{{{{title_escaped}}}}},",
            f"  author = {{{authors_bib}}},",
            f"  journal = {{{art['journal']}}},",
            f"  year = {{{year}}},",
            f"  pmid = {{{art['pmid']}}},",
        ]
        if art["doi"]:
            entry_lines.append(f"  doi = {{{art['doi']}}},")
            entry_lines.append(f"  url = {{{art['doi_url']}}},")
        entry_lines.append("}")
        entries.append("\n".join(entry_lines))

    return "\n\n".join(entries)


def main():
    parser = argparse.ArgumentParser(
        description="Search PubMed literature and retrieve abstracts via NCBI E-utilities API."
    )
    parser.add_argument(
        "-q", "--query", required=True, help="Search query (supports PubMed syntax and MeSH terms)"
    )
    parser.add_argument(
        "-n", "--max-results", type=int, default=5, help="Maximum number of articles to retrieve (default: 5)"
    )
    parser.add_argument(
        "-s", "--sort", choices=["relevance", "pub_date"], default="relevance", help="Sort order (default: relevance)"
    )
    parser.add_argument(
        "--min-date", help="Earliest publication date (YYYY or YYYY/MM/DD)"
    )
    parser.add_argument(
        "--max-date", help="Latest publication date (YYYY or YYYY/MM/DD)"
    )
    parser.add_argument(
        "--format", choices=["markdown", "rich", "json", "bibtex"], default="markdown", help="Output format (default: markdown)"
    )
    parser.add_argument(
        "-o", "--output", help="Write output to specified file path instead of stdout only"
    )
    parser.add_argument(
        "--api-key", default=os.environ.get("NCBI_API_KEY"), help="NCBI API key for higher rate limits"
    )

    args = parser.parse_args()

    # Step 1: ESearch
    search_meta = search_pubmed_pmids(
        query=args.query,
        retmax=args.max_results,
        sort=args.sort,
        min_date=args.min_date,
        max_date=args.max_date,
        api_key=args.api_key,
    )

    pmids = search_meta.get("idlist", [])
    if not pmids:
        out_text = f"# PubMed Search Results\nNo articles found for query: `{args.query}`"
        if args.format == "json":
            out_text = json.dumps({"count": 0, "articles": [], "query": args.query}, indent=2)
        elif args.format == "bibtex":
            out_text = "% No entries found."
        
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(out_text)
            print(f"Empty results saved to {args.output}")
        else:
            print(out_text)
        return

    # Step 2: EFetch details
    articles = fetch_pubmed_details(pmids, api_key=args.api_key)

    # Step 3: Format and deliver output
    if args.format == "rich" and not args.output:
        render_rich(articles, search_meta)
        return

    if args.format == "json":
        payload = {
            "search_meta": search_meta,
            "articles": articles,
        }
        rendered = json.dumps(payload, ensure_ascii=False, indent=2)
    elif args.format == "bibtex":
        rendered = format_bibtex(articles)
    else:
        rendered = format_markdown(articles, search_meta)

    if args.output:
        out_dir = os.path.dirname(os.path.abspath(args.output))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(rendered)
        print(f"Successfully retrieved {len(articles)} articles and saved to {args.output}")
    else:
        print(rendered)


if __name__ == "__main__":
    main()
