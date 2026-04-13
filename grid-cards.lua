-- grid-cards.lua
-- Wraps the hero block + cartoon image in a 2-column top row,
-- then collects .card divs into a Typst grid(columns: 3) below.

-- Read cartoon caption from brief-meta.json at filter time.
local function read_caption()
  local f = io.open("assets/brief-meta.json", "r")
  if not f then return "" end
  local content = f:read("*a")
  f:close()
  local caption = content:match('"caption"%s*:%s*"([^"]*)"') or ""
  caption = caption:gsub("\\", "\\\\"):gsub('"', '\\"'):gsub("%$", "\\$")
  return caption
end

local function read_quote()
  local f = io.open("assets/brief-meta.json", "r")
  if not f then return {content = "", author = ""} end
  local data = f:read("*a")
  f:close()
  -- Match nested: "quote": { "content": "...", "author": "..." }
  local content = data:match('"quote"%s*:%s*{[^}]-"content"%s*:%s*"([^"]*)"') or ""
  local author = data:match('"quote"%s*:%s*{[^}]-"author"%s*:%s*"([^"]*)"') or ""
  -- Escape for Typst string literals inside content blocks
  local function esc(s)
    return s:gsub("\\", "\\\\"):gsub('"', '\\"'):gsub("%$", "\\$")
  end
  return {content = esc(content), author = esc(author)}
end

function Pandoc(doc)
  local before_hero = pandoc.List()
  local hero = nil
  local cards = pandoc.List()
  local phase = "before"

  for _, block in ipairs(doc.blocks) do
    if block.t == "Div" and block.classes:includes("hero") then
      hero = block
      phase = "after_hero"
    elseif block.t == "Div" and block.classes:includes("card") then
      cards:insert(block)
      phase = "after_hero"
    elseif phase == "before" then
      before_hero:insert(block)
    end
  end

  local caption = read_caption()

  local result = pandoc.List()
  result:extend(before_hero)

  if hero then
    -- Capture hero content as a named block so we can measure it
    result:insert(pandoc.RawBlock("typst", "#let _hb = [\n#set text(size: 12pt)\n"))
    result:extend(hero.content)
    result:insert(pandoc.RawBlock("typst", "]\n"))

    -- Use layout() + measure() to compute cartoon column width that matches hero height
    result:insert(pandoc.RawBlock("typst",
      "#layout(_sz => {\n" ..
      "  let _gap = 16pt\n" ..
      "  let _init = 5.5cm\n" ..
      "  let _hw = _sz.width - _init - _gap\n" ..
      "  let _hh = measure(block(width: _hw, _hb)).height\n" ..
      "  let _cw = calc.max(3cm, calc.min(5cm, _hh * (4.0 / 3.0)))\n" ..
      "  grid(columns: (1fr, _cw), column-gutter: _gap,\n" ..
      "    _hb,\n" ..
      "    [\n" ..
      "      #block(fill: rgb(\"#ffffff\"), stroke: 0.5pt + rgb(\"#C8C8C8\"), inset: 0pt)[\n" ..
      "        #image(\"assets/cartoon-current.png\", width: 100%, height: _cw * (3.0/4.0), fit: \"contain\")\n" ..
      "        #block(width: 100%, inset: (x: 8pt, y: 5pt), stroke: (top: 0.5pt + rgb(\"#C8C8C8\")))[\n" ..
      "          #align(center)[#text(size: 7pt, font: \"Special Elite\", style: \"italic\", fill: rgb(\"#787774\"))[\"" .. caption .. "\"]]\n" ..
      "        ]\n" ..
      "      ]\n" ..
      "    ],\n" ..
      "  )\n" ..
      "})\n" ..
      "#v(0.3cm)\n#line(length: 100%, stroke: 0.4pt + rgb(\"#C8C8C8\"))\n#v(0.3cm)"))
  end

  if #cards > 0 then
    result:insert(pandoc.RawBlock("typst",
      "#grid(columns: (1fr, 1fr, 1fr), column-gutter: 16pt, row-gutter: 16pt,"))
    for _, card in ipairs(cards) do
      result:insert(pandoc.RawBlock("typst", "["))
      result:extend(card.content)
      result:insert(pandoc.RawBlock("typst",
        "#v(0.3em)\n#line(length: 100%, stroke: 0.4pt + rgb(\"#C8C8C8\"))"))
      result:insert(pandoc.RawBlock("typst", "],"))
    end
    result:insert(pandoc.RawBlock("typst", ")"))
  end

  -- Minimalist footer: single rule + quote left + powered-by right
  local quote = read_quote()
  result:insert(pandoc.RawBlock("typst",
    "\n#v(1fr)\n" ..  -- push footer toward bottom of page
    "#line(length: 100%, stroke: 0.5pt + rgb(\"#C8C8C8\"))\n" ..
    "#v(0.35cm)\n" ..
    "#grid(columns: (1fr, auto), column-gutter: 24pt, align: (left + bottom, right + bottom),\n" ..
    "  [\n" ..
    "    #grid(columns: (auto, 1fr), column-gutter: 10pt, align: (top, top),\n" ..
    "      text(size: 32pt, font: \"Playfair Display\", style: \"italic\", fill: rgb(\"#787774\").transparentize(45%))[\"],\n" ..
    "      [\n" ..
    "        #text(size: 9pt, font: \"Playfair Display\", style: \"italic\", fill: rgb(\"#787774\"))[\"" .. quote.content .. "\"]\n" ..
    "        #v(0.1cm)\n" ..
    "        #text(size: 7pt, font: \"Source Serif 4\", fill: rgb(\"#787774\"), tracking: 0.12em)[#upper[— " .. quote.author .. "]]\n" ..
    "      ],\n" ..
    "    )\n" ..
    "  ],\n" ..
    "  [\n" ..
    "    #text(size: 7pt, font: \"Special Elite\", fill: rgb(\"#787774\"), tracking: 0.12em)[#upper[Powered by Gemini, Opus & Perplexity]]\n" ..
    "  ],\n" ..
    ")\n" ..
    "#v(0.3cm)"))

  return pandoc.Pandoc(result, doc.meta)
end
