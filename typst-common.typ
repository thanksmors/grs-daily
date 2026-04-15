// ============================================================
// Shared types, helpers, layout logic, and rendering
// ============================================================

#let brand = (
  ink:         rgb("#111111"),
  paper:       rgb("#ffffff"),
  muted:       rgb("#363634"),
  hairline:    rgb("#5A5A58"),
  rule:        rgb("#111111"),
  subcard:     rgb("#FFFFFF"),
  card-border: rgb("#D0D0D0"),

  font-serif: ("Poppins", "Inter", "Helvetica Neue"),
  font-sans:  ("Inter Display", "Inter", "Helvetica Neue"),
  font-mono:  ("JetBrainsMono NF", "JetBrainsMono NFM", "JetBrains Mono", "SF Mono", "Menlo"),

  size-body:        8pt,
  size-headline:    11pt,
  size-section:     12pt,
  size-eyebrow-sec: 7pt,
  size-sublabel:    6pt,
  size-mono:        6pt,
  size-table-body:  8pt,
  size-table-name:  8pt,
  size-table-loc:   7.5pt,
  size-running:     7pt,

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

// Convert **bold** markdown in a string to Typst [*bold*] syntax.
// Splits on ** markers, wraps alternating segments in [*...*].
#let highlight-text(s) = {
  let parts = s.split("**")
  let is-bold = false
  let result = ()
  for p in parts {
    if p != "" {
      if is-bold {
        result.push(strong(p))
      } else {
        result.push(p)
      }
    }
    is-bold = not is-bold
  }
  result.join("")
}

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

// Group news items by category in stable rank order, splitting groups > 3.
#let group-by-category(items, max-per-group: 3) = {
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

// ── SECTION HEADER (shared for measurement) ───────────────────

#let section-header-content(num, source) = block(width: content-w)[
  #text(
    size:     brand.size-section,
    font:     brand.font-serif,
    weight:   500,
    tracking: -0.02em,
    fill:     brand.ink,
  )[#source.digest_section]
  #v(6pt)
]

// ── RENDERING ──────────────────────────────────────────────────

#let render-news-item(item) = block(breakable: false, below: 7pt)[
  #v(0pt)
  #text(size: brand.size-body, fill: brand.ink)[#highlight-text(item.summary)]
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
  stroke:    0.5pt + brand.card-border,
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
      weight:   400,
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

// Pack subcard groups into 3 columns using Longest-Processing-Time (LPT).
// 1. Measure every group's rendered height at col-w.
// 2. Sort by height descending.
// 3. Enforce per-category cap (max 2 subcards of the same category per page).
// 4. For each group, place it in the column with the least used height
//    that still has room; overflow if none fit.
// Returns (fitted, overflow) where `fitted` is ordered column-by-column
// (col 0 first, then col 1, then col 2) so Typst's columns(3) layout
// matches the computed packing.
#let pack-groups-lpt(groups, avail-h) = {
  // 1. Measure each group once.
  let measured = groups.map(g => (group: g, h: measure-subcard(g) + 2pt))

  // 2. Sort by height descending.
  let sorted = measured.sorted(key: m => m.h).rev()

  // 3. LPT placement with per-category cap.
  let col-heights = (0pt, 0pt, 0pt)
  let col-groups = ((), (), ())
  let overflow = ()
  let cat-counts = (:)
  for m in sorted {
    let cat = m.group.category
    let cat-used = cat-counts.at(cat, default: 0)
    if cat-used >= 2 {
      // Category cap reached for this page — defer remaining chunks.
      overflow.push(m.group)
      continue
    }
    // Find column indices sorted by current used height ascending.
    let idx = (0, 1, 2).sorted(key: i => col-heights.at(i))
    let placed = false
    for i in idx {
      if col-heights.at(i) + m.h <= avail-h {
        col-heights.at(i) += m.h
        col-groups.at(i).push(m.group)
        cat-counts.insert(cat, cat-used + 1)
        placed = true
        break
      }
    }
    if not placed {
      overflow.push(m.group)
    }
  }

  // Return per-column assignments so the template can place each column
  // via `grid`, guaranteeing distribution across all 3 columns regardless
  // of Typst's column-flow behavior.
  (col-groups, overflow)
}

// Full layout computation for a news section.
// Returns (fitted, overflow) arrays of subcard groups.
#let compute-layout(num, source, avail-fraction: 1.0) = {
  let header = section-header-content(num, source)
  let header-h = measure(header).height
  // Subtract running header + section header + safety margin (measurement drift),
  // then scale by avail-fraction for multi-section pages (0.5 = half page).
  let avail-h = (content-h - running-h - header-h - 30pt) * avail-fraction

  let groups = group-by-category(source.news_items)
  pack-groups-lpt(groups, avail-h)
}
