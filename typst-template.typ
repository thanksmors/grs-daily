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

#let render-news-section(num, source, avail-fraction: 1.0) = context {
  let (col-groups, overflow) = compute-layout(num, source, avail-fraction: avail-fraction)

  section-header-content(num, source)
  grid(
    columns: (1fr, 1fr, 1fr),
    column-gutter: col-gutter,
    ..col-groups.map(col => block[
      #for g in col {
        render-subcard(g)
      }
    ]),
  )
}

// ── EVENTS TABLE ──────────────────────────────────────────────

#let render-events-table(num, source) = {
  text(
    size:     brand.size-section,
    font:     brand.font-serif,
    weight:   500,
    tracking: -0.02em,
    fill:     brand.ink,
  )[#source.digest_section]
  v(6pt)

  let header-cell(label) = text(
    size:     7pt,
    font:     brand.font-sans,
    fill:     brand.muted,
    tracking: 0.16em,
    weight:   400,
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
        #text(size: brand.size-table-name)[#strong(ev.name)]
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
  weight:  300,
)
#set strong(delta: 100)

#set par(
  justify: true,
  leading: 0.5em,
  spacing: 0.65em,
)

// ── RUNNING HEADER ────────────────────────────────────────────

#set page(
  header: context {
    text(
      size: brand.size-running,
      font: brand.font-sans,
      fill: brand.muted,
      tracking: 0.18em,
    )[#upper(meta.date + "  ·  MORNING INTELLIGENCE BRIEFING")]
    v(2pt)
    line(length: 100%, stroke: 0.5pt + brand.hairline)
  },
  footer: context {
    line(length: 100%, stroke: 0.5pt + brand.hairline)
    v(2pt)
    align(right)[
      #text(
        size: 7pt,
        font: brand.font-mono,
        fill: brand.muted,
        tracking: 0.16em,
      )[#upper("Powered by Claude & Perplexity")]
    ]
  },
)

// ── DOCUMENT ───────────────────────────────────────────────────

#render-news-section(1, p2, avail-fraction: 0.32)
#v(0.6cm)
#render-news-section(2, p3, avail-fraction: 0.32)
#pagebreak()

#render-news-section(3, p1, avail-fraction: 0.32)
#v(0.6cm)
#render-events-table(4, p4)
