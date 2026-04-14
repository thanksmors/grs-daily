// ============================================================
// Shared types, helpers, layout logic, and rendering
// ============================================================

#let brand = (
  ink:        rgb("#111111"),
  paper:      rgb("#ffffff"),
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
  size-eyebrow-sec: 8pt,
  size-sublabel:    7pt,
  size-mono:        7pt,
  size-table-body:  9pt,
  size-table-name:  9.5pt,
  size-table-loc:   8.5pt,
  size-running:     8pt,

  margin: 1.0cm,
)

// ── PAGE GEOMETRY (A4, matching main template's #set page) ─────

#let page-h = 297mm
#let page-w = 210mm
#let m-top = 1.5cm   // brand.margin + 0.5cm
#let m-bot = 1.5cm
#let m-left = 1.0cm
#let m-right = 1.0cm
#let col-gutter = 14pt

#let content-h = page-h - m-top - m-bot
#let content-w = page-w - m-left - m-right
#let col-w = (content-w - 2 * col-gutter) / 3

// Approximate running-header height (text + spacing + rule)
#let running-h = 22pt

// ── HELPERS ────────────────────────────────────────────────────

#let extract-domain(url) = {
  let s = url
  s = s.replace("https://", "").replace("http://", "")
  s = s.replace("www.", "")
  let host = s.split("/").at(0)
  let parts = host.split(".")
  let kept = parts.filter(p => p not in ("com", "org", "net", "edu", "gov", "co", "io", "ai", "ph", "sg", "vn", "hk", "jp"))
  if kept.len() == 0 { upper(parts.at(0)) } else { upper(kept.at(-1)) }
}

#let format-pubdate(iso) = {
  iso.replace("-", "·")
}

#let pad2(n) = if n < 10 { "0" + str(n) } else { str(n) }

// Group news items by category in stable rank order, splitting groups > 4.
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

// Sort subcard groups in alternating order:
// longest, shortest, 2nd-longest, 2nd-shortest, …
#let alternating-sort(groups) = {
  let sorted = groups.sorted(key: g => g.items.len())
  let result = ()
  let lo = 0
  let hi = sorted.len() - 1
  while hi >= lo {
    result.push(sorted.at(hi))
    hi -= 1
    if hi >= lo {
      result.push(sorted.at(lo))
      lo += 1
    }
  }
  result
}

// ── SECTION HEADER (shared for measurement) ───────────────────

#let section-header-content(num, source) = block(width: content-w)[
  #text(
    size:     brand.size-eyebrow-sec,
    font:     brand.font-sans,
    fill:     brand.muted,
    tracking: 0.18em,
  )[#upper("Section " + pad2(num))]
  #v(2pt)
  #text(
    size:     brand.size-section,
    font:     brand.font-serif,
    weight:   700,
    tracking: -0.02em,
    fill:     brand.ink,
  )[#source.digest_section]
  #v(3pt)
  #line(length: 100%, stroke: 1.5pt + brand.rule)
  #v(8pt)
]

// ── RENDERING ──────────────────────────────────────────────────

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
    #item.sources.map(u => link(u)[#upper(extract-domain(u)) ↗]).join("  ")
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

// ── MEASUREMENT & PACKING ──────────────────────────────────────
// Must be called from within a context { … } block.

// Measure a single subcard's height at column width.
#let measure-subcard(group) = {
  measure(block(width: col-w, render-subcard(group))).height + 10pt  // +10pt for below spacing
}

// Pack subcard groups into 3 columns using sequential fill
// (matching Typst's columns() flow: col 1 → col 2 → col 3).
// Returns (fitted, overflow) arrays.
#let pack-groups(groups, avail-h) = {
  let col = 0
  let col-used = 0pt
  let fitted = ()
  let overflow = ()
  for g in groups {
    let h = measure-subcard(g) + 2pt  // safety margin for measurement drift
    if col-used + h <= avail-h {
      fitted.push(g)
      col-used += h
    } else {
      // Move to next column
      col += 1
      col-used = 0pt
      if col < 3 and h <= avail-h {
        fitted.push(g)
        col-used = h
      } else {
        overflow.push(g)
      }
    }
  }
  (fitted, overflow)
}

// Full layout computation for a news section.
// Returns (fitted, overflow) arrays of subcard groups.
#let compute-layout(num, source) = {
  let header = section-header-content(num, source)
  let header-h = measure(header).height
  // Subtract running header + section header + safety margin (measurement drift)
  let avail-h = content-h - running-h - header-h - 80pt

  let groups = group-by-category(source.news_items)
  groups = alternating-sort(groups)
  pack-groups(groups, avail-h)
}
