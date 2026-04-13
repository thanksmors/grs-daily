// ============================================================
// MORNING INTELLIGENCE — Newspaper Masthead
// ============================================================

#let brand = (
  paper:       rgb("#ffffff"),
  ink:         rgb("#2F3437"),
  aged:        rgb("#EAEAEA"),
  rule:        rgb("#C8C8C8"),
  accent:      rgb("#787774"),
  faint:       rgb("#EAEAEA"),
  muted:       rgb("#787774"),

  font-black:  "UnifrakturMaguntia",
  font-serif:  "Playfair Display",
  font-sans:   "Source Serif 4",
  font-mono:   "Special Elite",

  size-base:   9pt,
  size-sm:     8pt,
  size-xs:     7pt,
  size-title:  32pt,

  margin-x:    1.0cm,
  margin-y:    1.0cm,
)

#let col-gap = 16pt

// ============================================================
// CONF
// ============================================================

#let conf(
  title:          none,
  subtitle:       none,
  authors:        (),
  date:           none,
  lang:           "en",
  region:         "US",
  abstract:       none,
  abstract-title: none,
  thanks:         none,
  keywords:       (),
  margin:         (:),
  paper:          "a4",
  font:           (),
  mathfont:       (),
  codefont:       (),
  fontsize:       10.5pt,
  linestretch:    1,
  sectionnumbering: none,
  pagenumbering:  none,
  linkcolor:      none,
  citecolor:      none,
  filecolor:      none,
  cols:           1,
  doc,
) = {

  let author-name = if authors.len() > 0 {
    if type(authors.first()) == dictionary {
      authors.first().name
    } else {
      authors.first()
    }
  } else { "" }

  let meta = json("assets/brief-meta.json")

  // ── DOCUMENT PAGES ───────────────────────────────────────

  set page(
    fill:      brand.paper,
    paper:     paper,
    numbering: none,
    margin: (
      top:    brand.margin-y,
      bottom: brand.margin-y,
      left:   brand.margin-x,
      right:  brand.margin-x,
    ),
  )

  set text(
    font:   brand.font-sans,
    size:   brand.size-base,
    fill:   brand.ink,
    weight: 400,
    lang:   lang,
  )

  set par(
    justify:           true,
    leading:           0.5em,
    spacing:           0.65em,
    first-line-indent: 0em,
  )

  show heading.where(level: 1): it => {
    text(
      size:   12pt,
      font:   brand.font-serif,
      weight: 900,
      fill:   brand.muted,
    )[#it.body]
    v(0.2em)
  }

  show heading.where(level: 2): it => {
    text(
      size:   9pt,
      font:   brand.font-serif,
      weight: 900,
      fill:   brand.muted,
    )[#it.body]
    v(0.12em)
  }

  show heading.where(level: 3): it => {
    text(
      size:   brand.size-base,
      font:   brand.font-serif,
      weight: 700,
      fill:   rgb("#4a4a4a"),
    )[#it.body]
    v(0.1em)
  }

  show heading.where(level: 4): it => {
    text(
      size:     6pt,
      font:     brand.font-sans,
      weight:   300,
      fill:     brand.accent,
      tracking: 0.2em,
    )[#upper(it.body)]
    v(0.05em)
  }

  set list(
    indent:  1em,
    spacing: 0.2em,
    marker:  text(fill: brand.muted)[–],
  )

  show raw.where(block: false): it => {
    box(
      fill:     brand.aged,
      inset:    (x: 4pt, y: 2pt),
      baseline: 2pt,
    )[
      #text(font: brand.font-mono, size: brand.size-xs, fill: brand.muted)[#it]
    ]
  }

  show raw.where(block: true): it => {
    block(
      fill:   brand.aged,
      inset:  (x: 12pt, y: 8pt),
      width:  100%,
    )[
      #text(font: brand.font-mono, size: brand.size-xs, fill: brand.muted)[#it]
    ]
  }

  // ── LINKS: styled with arrow ─────────────────────────────
  show link: it => {
    set text(
      font: brand.font-mono,
      size: brand.size-xs,
      fill: brand.muted,
      weight: 400,
    )
    upper(it)
    text(size: brand.size-xs, fill: brand.muted)[ ↗]
  }

  // ── MASTHEAD ──────────────────────────────────────────────
  align(center)[
    #text(
      size: 7pt,
      font: brand.font-sans,
      fill: brand.muted,
      tracking: 0.12em,
    )[#upper[#date  ·  Oak Drive Ventures Inc.  ·  Est. 2014]]

    #v(0.2cm)

    #text(
      size: brand.size-title,
      font: brand.font-black,
      fill: brand.ink,
    )[Morning Intelligence]

    #v(0.15cm)
    #line(length: 100%, stroke: 0.5pt + brand.rule)
    #v(0.08cm)

    #text(
      size: brand.size-xs,
      font: brand.font-sans,
      fill: brand.muted,
      tracking: 0.12em,
    )[#upper[#meta.topics.join("  ·  ")]]

    #v(0.1cm)
    #line(length: 100%, stroke: 2pt + brand.rule)
    #v(0.04cm)
    #line(length: 100%, stroke: 0.5pt + brand.rule)
  ]

  v(0.4cm)

  // ── BODY ───────────────────────────────────────────────

  doc
}
