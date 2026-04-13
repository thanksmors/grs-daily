// ============================================================
// MORNING INTELLIGENCE — Editorial Minimalist Briefing
// ============================================================

#let brand = (
  ink:        rgb("#111111"),
  paper:      rgb("#ffffff"),
  // Darkened secondary palette for CEO accessibility (was #787774 / #C8C8C8)
  muted:      rgb("#363634"),
  hairline:   rgb("#5A5A58"),
  rule:       rgb("#111111"),
  subcard:    rgb("#FBFBFA"),

  font-serif: ("Newsreader 16pt", "Newsreader", "Source Serif 4", "Georgia"),
  font-sans:  ("Inter Display", "Inter", "Helvetica Neue"),
  font-mono:  ("JetBrainsMono NF", "JetBrainsMono NFM", "JetBrains Mono", "SF Mono", "Menlo"),

  size-body:        10.5pt,
  size-headline:    12pt,
  size-section:     22pt,
  size-masthead:    32pt,
  size-eyebrow-sec: 8pt,
  size-sublabel:    7pt,
  size-mono:        7pt,
  size-table-body:  9pt,
  size-table-name:  9.5pt,
  size-table-loc:   8.5pt,
  size-running:     8pt,

  margin: 1.0cm,
)

#let meta = json("assets/brief-meta.json")
#let p1   = json("assets/p1.json")
#let p2   = json("assets/p2.json")
#let p3   = json("assets/p3.json")
#let p4   = json("assets/p4.json")

// Extract a short domain label from a URL: https://www.cnbc.com/x/y → "CNBC"
#let extract-domain(url) = {
  let s = url
  s = s.replace("https://", "").replace("http://", "")
  s = s.replace("www.", "")
  let host = s.split("/").at(0)
  let parts = host.split(".")
  // Drop trailing TLDs like ".com", ".org", ".net", ".com.ph"
  let kept = parts.filter(p => p not in ("com", "org", "net", "edu", "gov", "co", "io", "ai", "ph", "sg", "vn", "hk", "jp"))
  if kept.len() == 0 { upper(parts.at(0)) } else { upper(kept.at(-1)) }
}

#let format-pubdate(iso) = {
  // "2026-04-13" → "2026·04·13"
  iso.replace("-", "·")
}

#let pad2(n) = if n < 10 { "0" + str(n) } else { str(n) }

// Group news items by category in stable rank order, splitting groups > 4.
// Returns: array of (category: str, items: array) where each items array ≤ 4.
#let group-by-category(items, max-per-group: 4) = {
  let order = ()
  let buckets = (:)
  for it in items {
    let cat = it.category
    if cat not in buckets {
      order.push(cat)
      buckets.insert(cat, ())
    }
    buckets.at(cat).push(it)
  }
  let result = ()
  for c in order {
    let all = buckets.at(c)
    let i = 0
    while i < all.len() {
      let chunk = all.slice(i, calc.min(i + max-per-group, all.len()))
      result.push((category: c, items: chunk))
      i += max-per-group
    }
  }
  result
}

#let render-news-item(item) = block(breakable: false, below: 7pt)[
  #text(
    size:     brand.size-headline,
    font:     brand.font-serif,
    weight:   700,
    tracking: -0.01em,
    fill:     brand.ink,
  )[#item.headline]
  #v(2pt)
  #text(size: brand.size-body, fill: brand.ink)[#item.summary]
  #v(3pt)
  #text(
    size:     brand.size-mono,
    font:     brand.font-mono,
    fill:     brand.muted,
    tracking: 0.05em,
  )[
    #upper(format-pubdate(item.published_date))
    #h(0.5em)
    #text(fill: brand.hairline)[|]
    #h(0.5em)
    #item.sources.map(u => link(u)[#upper(extract-domain(u)) + " ↗"]).join("  ")
  ]
]

#let render-subcard(group) = block(
  breakable: false,
  width:     100%,
  fill:      brand.subcard,
  stroke:    0.5pt + brand.hairline,
  radius:    2pt,
  inset:     8pt,
  below:     10pt,
)[
  #block(
    below: 6pt,
    stroke: (bottom: 0.5pt + brand.hairline),
    inset:  (bottom: 4pt),
  )[
    #text(
      size:     brand.size-sublabel,
      font:     brand.font-sans,
      fill:     brand.muted,
      tracking: 0.16em,
      weight:   600,
    )[#upper(group.category)]
  ]
  #for it in group.items {
    render-news-item(it)
  }
]

#let render-news-section(num, source) = {
  text(
    size:     brand.size-eyebrow-sec,
    font:     brand.font-sans,
    fill:     brand.muted,
    tracking: 0.18em,
  )[#upper("Section " + pad2(num))]
  v(2pt)
  text(
    size:     brand.size-section,
    font:     brand.font-serif,
    weight:   700,
    tracking: -0.02em,
    fill:     brand.ink,
  )[#source.digest_section]
  v(3pt)
  line(length: 100%, stroke: 1.5pt + brand.rule)
  v(8pt)
  let groups = group-by-category(source.news_items)
  columns(3, gutter: 14pt)[
    #for g in groups {
      render-subcard(g)
    }
  ]
  v(0.6cm)
}

#let render-events-table(num, source) = {
  text(
    size:     brand.size-eyebrow-sec,
    font:     brand.font-sans,
    fill:     brand.muted,
    tracking: 0.18em,
  )[#upper("Section " + pad2(num))]
  v(2pt)
  text(
    size:     brand.size-section,
    font:     brand.font-serif,
    weight:   700,
    tracking: -0.02em,
    fill:     brand.ink,
  )[#source.digest_section]
  v(3pt)
  line(length: 100%, stroke: 1.5pt + brand.rule)
  v(8pt)

  let header-cell(label) = text(
    size:     7pt,
    font:     brand.font-sans,
    fill:     brand.muted,
    tracking: 0.16em,
    weight:   600,
  )[#upper(label)]

  table(
    columns: (20%, 42%, 10%, 18%, 10%),
    inset:   (x: 6pt, y: 6pt),
    align:   (left + top, left + top, left + top, left + top, left + top),
    stroke: (x, y) => (
      bottom: if y == 0 { 1.5pt + brand.rule } else { 0.5pt + brand.hairline },
      top:    none,
      left:   none,
      right:  none,
    ),
    header-cell("Event"),
    header-cell("Description"),
    header-cell("Date"),
    header-cell("Location"),
    header-cell("Link"),
    ..source.events_and_opportunities.map(ev => (
      text(size: brand.size-table-name, weight: 700)[#ev.name],
      text(size: brand.size-table-body)[#ev.summary],
      text(
        size:     8pt,
        font:     brand.font-mono,
        fill:     brand.ink,
      )[#format-pubdate(ev.event_date)],
      text(size: brand.size-table-loc)[#ev.location],
      text(
        size:     brand.size-mono,
        font:     brand.font-mono,
        fill:     brand.muted,
        tracking: 0.05em,
      )[#upper(extract-domain(ev.link)) + " ↗"],
    )).flatten()
  )
}

// ── PAGE SETUP ────────────────────────────────────────────────
#set page(
  paper:  "a4",
  fill:   brand.paper,
  margin: brand.margin,
  numbering: none,
)

#set text(
  font:    brand.font-serif,
  size:    brand.size-body,
  fill:    brand.ink,
  weight:  400,
)

#set par(
  justify: true,
  leading: 0.5em,
  spacing: 0.65em,
)

// ── RUNNING HEADER (pages ≥ 2) ────────────────────────────────
#set page(
  header: context {
    let page-num = counter(page).get().at(0)
    if page-num >= 2 {
      grid(
        columns: (1fr, auto, 1fr),
        align: (left + bottom, center + bottom, right + bottom),
        text(
          size: brand.size-running,
          font: brand.font-sans,
          fill: brand.muted,
          tracking: 0.18em,
        )[#upper(meta.date + "  ·  Oak Drive Ventures")],
        text(
          size: 10pt,
          font: brand.font-serif,
          weight: 700,
          fill: brand.ink,
        )[Morning Intelligence],
        text(
          size: brand.size-running,
          font: brand.font-sans,
          fill: brand.muted,
          tracking: 0.18em,
        )[#upper("Page " + str(page-num))],
      )
      v(2pt)
      line(length: 100%, stroke: 0.5pt + brand.hairline)
    }
  },
  footer: context {
    let page-num    = counter(page).get().at(0)
    let total-pages = counter(page).final().at(0)
    if page-num == total-pages {
      line(length: 100%, stroke: 0.5pt + brand.hairline)
      v(2pt)
      align(right)[
        #text(
          size: 7pt,
          font: brand.font-mono,
          fill: brand.muted,
          tracking: 0.16em,
        )[#upper("Powered by Opus & Perplexity")]
      ]
    }
  },
)

// ── MASTHEAD (page 1 only) ────────────────────────────────────
#let masthead(meta) = {
  align(center)[
    #text(
      size: 7pt,
      font: brand.font-sans,
      fill: brand.muted,
      tracking: 0.16em,
    )[#upper[#meta.date  ·  Oak Drive Ventures Inc.  ·  Est. 2014]]

    #v(0.2cm)

    #text(
      size: brand.size-masthead,
      font: brand.font-serif,
      weight: 800,
      fill: brand.ink,
      tracking: -0.02em,
    )[Morning Intelligence]

    #v(0.15cm)
    #line(length: 100%, stroke: 0.5pt + brand.hairline)
    #v(0.08cm)

    #text(
      size: 7pt,
      font: brand.font-sans,
      fill: brand.muted,
      tracking: 0.16em,
    )[#upper[#meta.topics.join("  ·  ")]]

    #v(0.1cm)
    #line(length: 100%, stroke: 1.5pt + brand.rule)
    #v(0.04cm)
    #line(length: 100%, stroke: 0.5pt + brand.hairline)
  ]
  v(0.4cm)
}

// ── DOCUMENT ───────────────────────────────────────────────────
#masthead(meta)

#render-news-section(1, p2)
#render-news-section(2, p3)

#pagebreak()

#render-news-section(3, p1)
#render-events-table(4, p4)
