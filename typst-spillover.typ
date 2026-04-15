// ============================================================
// MORNING INTELLIGENCE — Spillover (overflow items)
// ============================================================
// Renders news items that didn't fit on their section page
// in the main briefing. Natural flow, no fancy layout.
// Only produces pages when there are overflow items.

#import "typst-common.typ": *

#let meta = json("assets/brief-meta.json")
#let p1   = json("assets/p1.json")
#let p2   = json("assets/p2.json")
#let p3   = json("assets/p3.json")

// ── PAGE SETUP (minimal) ─────────────────────────────────────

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

// ── SPILLOVER RENDERING ───────────────────────────────────────

#let render-spillover-section(num, source) = context {
  let (col-groups, overflow) = compute-layout(num, source)
  let _ = col-groups  // spillover only cares about overflow

  if overflow.len() > 0 {
    text(
      size:     brand.size-eyebrow-sec,
      font:     brand.font-sans,
      fill:     brand.muted,
      tracking: 0.16em,
    )[#upper("Section " + pad2(num) + " — continued")]
    v(2pt)
    line(length: 100%, stroke: 0.5pt + brand.hairline)
    v(6pt)
    columns(3, gutter: col-gutter)[
      #for g in overflow {
        render-subcard(g)
      }
    ]
    v(0.4cm)
  }
}

// ── DOCUMENT ───────────────────────────────────────────────────

#render-spillover-section(1, p2)
#render-spillover-section(2, p3)
#render-spillover-section(3, p1)
