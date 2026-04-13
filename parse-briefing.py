#!/usr/bin/env python3
"""Parse perplexity.md into perplexity-brief.qmd with hero + card divs."""

import re
from datetime import date
from urllib.parse import urlparse


def extract_domain(url):
    """Extract short domain from URL for link label."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    host = re.sub(r"^www\.", "", host)
    # Handle country-code TLDs like .com.ph, .gov.ph, .org.sg
    host = re.sub(r"\.(com|gov|org|net|edu|co)\.[a-z]{2}$", "", host)
    # Handle simple TLDs like .com, .org
    host = re.sub(r"\.[a-z]{2,}$", "", host)
    # Take last remaining part
    parts = host.split(".")
    return parts[-1] if parts else host


def split_sentences(text):
    """Split text into sentences, protecting common abbreviations."""
    protected = text
    abbrevs = [
        "U.S.", "e.g.", "i.e.", "etc.", "vs.", "Dr.", "Mr.", "Mrs.",
        "Jr.", "Sr.", "Inc.", "Corp.", "Ltd.", "Gov.", "Rep.", "Sen.",
    ]
    placeholders = {}
    for i, abbr in enumerate(abbrevs):
        ph = f"__ABBR{i}__"
        placeholders[ph] = abbr
        protected = protected.replace(abbr, ph)

    sentences = re.split(r"(?<=\.)\s+(?=[A-Z])", protected)

    result = []
    for s in sentences:
        for ph, abbr in placeholders.items():
            s = s.replace(ph, abbr)
        s = s.strip()
        if s:
            result.append(s)
    return result


def max_sentences(index):
    """Return max sentence count for 1-based item index."""
    if index == 1:
        return 3
    else:
        return 1


def enforce_sentence_limit(summary, max_count):
    """Truncate summary to max_count sentences. Fewer = leave as-is."""
    sentences = split_sentences(summary)
    if len(sentences) <= max_count:
        return summary
    result = "  ".join(sentences[:max_count])
    if not result.rstrip().endswith("."):
        result = result.rstrip() + "."
    return result


def parse_item(text):
    """Parse a single news item block from perplexity.md."""
    headline = ""
    category = ""
    summary_lines = []
    sources = []
    state = "find_headline"

    for line in text.strip().split("\n"):
        stripped = line.strip()

        if state == "find_headline":
            m = re.match(r"^###\s+\*\*(.+?)\*\*\s*$", stripped)
            if m:
                headline = m.group(1).strip()
                state = "find_category"
            continue

        if state == "find_category":
            m = re.match(r"^\*?\*?Category:\*?\*?\s*(.+)$", stripped)
            if m:
                category = m.group(1).strip()
                state = "read_summary"
            continue

        if state == "read_summary":
            if stripped.startswith("**Sources:**"):
                src_text = stripped[len("**Sources:**"):]
                # Markdown links [label](url)
                links = re.findall(r"\[([^\]]*)\]\(([^)]+)\)", src_text)
                for _, url in links:
                    sources.append(url.strip())
                # Bare URLs in brackets [https://...] or plain URLs
                bare = re.findall(r"\[(https?://[^\]]+)\]", src_text)
                sources.extend(u.strip() for u in bare)
                if not links and not bare:
                    sources.extend(re.findall(r"https?://[^\s,\]\)]+", src_text))
                state = "done"
            elif stripped:
                summary_lines.append(stripped)

    summary = "  ".join(summary_lines)

    # If no **Sources:** line, extract inline markdown links as sources
    if not sources:
        inline_links = re.findall(r"\[([^\]]*)\]\(([^)]+)\)", summary)
        for _, url in inline_links:
            sources.append(url.strip())

    # Strip inline markdown links from summary
    summary = re.sub(r"\s*\[[^\]]*\]\([^)]*\)", "", summary)
    summary = summary.strip()

    return {
        "headline": headline,
        "category": category,
        "summary": summary,
        "sources": sources,
    }


def format_source_links(sources):
    """Format source URLs as markdown links with domain labels."""
    seen = set()
    links = []
    for url in sources:
        if url in seen:
            continue
        seen.add(url)
        domain = extract_domain(url)
        links.append(f"[{domain}]({url})")
    return " ".join(links)


def generate_qmd(items):
    """Generate QMD content from parsed items."""
    today = date.today()

    lines = [
        "---",
        'title: "Morning Intelligence Briefing"',
        f'date: "{today.isoformat()}"',
        'date-format: "dddd, MMMM D, YYYY"',
        "format:",
        "  typst:",
        "    template-partials:",
        "      - typst-template.typ",
        "      - typst-show.typ",
        "    font-paths:",
        "      - fonts",
        "filters:",
        "  - grid-cards.lua",
        "---",
        "",
    ]

    for i, item in enumerate(items):
        idx = i + 1
        summary = enforce_sentence_limit(item["summary"], max_sentences(idx))
        source_links = format_source_links(item["sources"])
        paragraph = f"{summary} {source_links}" if source_links else summary

        if idx == 1:
            lines.append(":::{.hero}")
            lines.append(f"#### {item['category']}")
            lines.append(f"# {item['headline']}")
            lines.append("")
            lines.append(paragraph)
            lines.append(":::")
        else:
            lines.append(":::{.card}")
            lines.append(f"#### {item['category']}")
            lines.append(f"## {item['headline']}")
            lines.append("")
            lines.append(paragraph)
            lines.append(":::")

        lines.append("")

    return "\n".join(lines)


def main():
    input_file = "perplexity.md"
    output_file = "perplexity-brief.qmd"

    with open(input_file) as f:
        content = f.read()

    # Split on ### headings — each item starts with ### **...**
    # Keep the delimiter with the chunk that follows it
    chunks = re.split(r"(?=^### \*\*)", content, flags=re.MULTILINE)

    items = []
    for chunk in chunks:
        chunk = chunk.strip()
        if not chunk or not chunk.startswith("### **"):
            continue
        item = parse_item(chunk)
        if item["headline"]:
            items.append(item)

    qmd = generate_qmd(items)

    with open(output_file, "w") as f:
        f.write(qmd)

    print(f"Parsed {len(items)} items -> {output_file}")


if __name__ == "__main__":
    main()
