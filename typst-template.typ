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

#text(fill: brand.muted)[_(content scaffold — sections will be inserted in subsequent tasks)_]
