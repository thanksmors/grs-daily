// ============================================================
// MORNING INTELLIGENCE — Editorial Minimalist Briefing (main)
// ============================================================

#import "typst-common.typ": *

#let meta = json("assets/brief-meta.json")
#let p1   = json("assets/p1.json")
#let p2   = json("assets/p2.json")
#let p3   = json("assets/p3.json")
#let p4   = json("assets/p4.json")

// ── NEWS SECTION (dynamic overflow) ───────────────────────────

#let render-news-section(num, source) = context {
  let (fitted, overflow) = compute-layout(num, source)

  section-header-content(num, source)
  columns(3, gutter: col-gutter)[
    #for g in fitted {
      render-subcard(g)
    }
  ]
}

// ── EVENTS TABLE ──────────────────────────────────────────────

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

  let events = source.events_and_opportunities

  table(
    columns: (5%, 11%, 22%, 43%, 19%),
    inset:   (x: 6pt, y: 6pt),
    align:   (left + top, left + top, left + top, left + top, left + top),
    stroke: (x, y) => (
      bottom: if y == 0 { 1.5pt + brand.rule } else { 0.5pt + brand.hairline },
      top:    none,
      left:   none,
      right:  none,
    ),
    header-cell("#"),
    header-cell("Date"),
    header-cell("Event"),
    header-cell("Description"),
    header-cell("Location"),
    ..events.enumerate().map(((i, ev)) => (
      text(
        size:     brand.size-mono,
        font:     brand.font-mono,
        fill:     brand.muted,
      )[#{ i + 1 }],
      text(
        size:     8pt,
        font:     brand.font-mono,
        fill:     brand.ink,
      )[#format-pubdate(ev.event_date)],
      block[
        #text(size: brand.size-table-name, weight: 700)[#ev.name]
        #v(2pt)
        #text(
          size:     brand.size-mono,
          font:     brand.font-mono,
          fill:     brand.muted,
          tracking: 0.05em,
        )[#link(ev.link)[#upper(extract-domain(ev.link)) ↗]]
      ],
      text(size: brand.size-table-body)[#ev.summary],
      text(size: brand.size-table-loc)[#ev.location],
    )).flatten()
  )
}

// ── PAGE SETUP ────────────────────────────────────────────────

#set page(
  paper:  "a4",
  fill:   brand.paper,
  margin: (top: m-top, bottom: m-bot, left: m-left, right: m-right),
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

// ── RUNNING HEADER ────────────────────────────────────────────

#set page(
  header: context {
    let page-num = counter(page).get().at(0)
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

// ── DOCUMENT ───────────────────────────────────────────────────

#render-news-section(1, p2)
#pagebreak()

#render-news-section(2, p3)
#pagebreak()

#render-news-section(3, p1)
#pagebreak()

#render-events-table(4, p4)
