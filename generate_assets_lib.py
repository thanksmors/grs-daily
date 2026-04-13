"""Pure helpers for generate-assets.py. Keep network/IO-free — testable."""

from __future__ import annotations

import hashlib
import json
import random
import re
from typing import TypedDict


class TopStory(TypedDict):
    headline: str
    category: str
    deck: str
    urls: list[str]


HERO_BLOCK_RE = re.compile(r":::\{\.hero\}(.*?):::", re.DOTALL)
H1_RE = re.compile(r"^\#\s+(.+?)$", re.MULTILINE)
H4_RE = re.compile(r"^\#{4}\s+(.+?)$", re.MULTILINE)
MD_LINK_RE = re.compile(r"\[([^\]]*)\]\((https?://[^)]+)\)")


def extract_top_story(qmd_text: str) -> TopStory:
    m = HERO_BLOCK_RE.search(qmd_text)
    if not m:
        raise ValueError("no .hero block found in QMD")
    block = m.group(1)

    h1 = H1_RE.search(block)
    h4 = H4_RE.search(block)
    if not h1 or not h4:
        raise ValueError("hero block missing H1 or H4")

    headline = h1.group(1).strip()
    category = h4.group(1).strip()

    links = MD_LINK_RE.findall(block)
    urls = [url for _, url in links]

    deck = re.sub(r"^\#{1,6}\s+.+$", "", block, flags=re.MULTILINE)
    deck = MD_LINK_RE.sub("", deck)
    deck = re.sub(r"\s+", " ", deck).strip()

    return {
        "headline": headline,
        "category": category,
        "deck": deck,
        "urls": urls,
    }


def headline_hash(headline: str) -> str:
    normalized = headline.strip().encode("utf-8")
    return hashlib.sha256(normalized).hexdigest()[:12]


def cache_paths(base_dir, date: str, hash_: str) -> dict:
    from pathlib import Path
    base = Path(base_dir)
    dir_ = base / date
    return {
        "dir": dir_,
        "png": dir_ / f"{hash_}.png",
        "json": dir_ / f"{hash_}.json",
    }


STATIC_TOPICS = [
    "World",
    "Philippine Macro",
    "Real Estate",
    "Export",
    "Technology",
    "Regulations",
    "Tourism",
]

TOPIC_MIN_COUNT = 6

_CATEGORY_RE = re.compile(r"^\#{4}\s+(.+?)$", re.MULTILINE)


def collect_topics(qmd_text: str) -> list[str]:
    seen: list[str] = []
    for match in _CATEGORY_RE.finditer(qmd_text):
        cat = match.group(1).strip()
        if cat not in seen:
            seen.append(cat)
    if len(seen) < TOPIC_MIN_COUNT:
        return list(STATIC_TOPICS)
    return seen


FALLBACK_CONCEPT = {
    "image_prompt": (
        "A single-panel editorial cartoon in scratchy pen-and-ink style with "
        "muted sepia and slate palette and one bright red action color. A tiny "
        "figure in an ill-fitting suit with an exaggerated big head stands on a "
        "tightrope over a bottomless pit labeled 'UNCERTAINTY', holding a "
        "ticking clock. Crosshatched shadows. Short labels only. No caption "
        "text inside the image."
    ),
    "caption": "Another day, another deadline nobody planned for.",
    "theme_keyword": "leadership",
}

REQUIRED_CONCEPT_FIELDS = ("image_prompt", "caption", "theme_keyword")


def parse_concept_json(raw: str) -> dict:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        return dict(FALLBACK_CONCEPT)
    if not isinstance(parsed, dict):
        return dict(FALLBACK_CONCEPT)
    for field in REQUIRED_CONCEPT_FIELDS:
        if field not in parsed or not isinstance(parsed[field], str) or not parsed[field].strip():
            return dict(FALLBACK_CONCEPT)
    return {k: parsed[k].strip() for k in REQUIRED_CONCEPT_FIELDS}


def generate_concept(
    story: TopStory,
    prompt_md_path: str,
    api_key: str,
) -> dict:
    """Call Gemini 2.5 Flash with URL context tool, return parsed concept dict.

    On any exception, returns FALLBACK_CONCEPT.
    """
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        return dict(FALLBACK_CONCEPT)

    try:
        with open(prompt_md_path) as f:
            system_prompt = f.read()

        urls_block = "\n".join(f"- {u}" for u in story["urls"]) or "(no URLs)"
        user_message = (
            f"HEADLINE: {story['headline']}\n"
            f"CATEGORY: {story['category']}\n"
            f"DECK: {story['deck']}\n\n"
            f"SOURCE URLS (read these via URL context tool):\n{urls_block}\n\n"
            f"Return ONLY the JSON object per the schema."
        )

        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[user_message],
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                tools=[types.Tool(url_context=types.UrlContext())],
            ),
        )
        return parse_concept_json(response.text or "")
    except Exception as e:
        print(f"[generate_concept] fallback due to: {e}")
        return dict(FALLBACK_CONCEPT)


def generate_image(
    image_prompt: str,
    out_png_path,
    api_key: str,
    placeholder_path: str = "assets/cartoon-placeholder.png",
) -> bool:
    """Call Nano Banana, save PNG to out_png_path.

    Returns True on success, False if it fell back to placeholder.
    """
    from pathlib import Path
    import shutil
    out_png_path = Path(out_png_path)
    out_png_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        from google import genai
    except ImportError:
        shutil.copy(placeholder_path, out_png_path)
        return False

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash-image",
            contents=[image_prompt],
        )
        for part in response.candidates[0].content.parts:
            if getattr(part, "inline_data", None) and part.inline_data.data:
                with open(out_png_path, "wb") as f:
                    f.write(part.inline_data.data)
                return True
        raise RuntimeError("no inline_data in Nano Banana response")
    except Exception as e:
        print(f"[generate_image] fallback due to: {e}")
        shutil.copy(placeholder_path, out_png_path)
        return False


HARDCODED_QUOTES = [
    {"content": "In the middle of difficulty lies opportunity.", "author": "Albert Einstein"},
    {"content": "The pessimist complains about the wind; the optimist expects it to change; the realist adjusts the sails.", "author": "William Arthur Ward"},
    {"content": "It is not the strongest of the species that survives, but the one most responsive to change.", "author": "Charles Darwin"},
    {"content": "Risk comes from not knowing what you're doing.", "author": "Warren Buffett"},
    {"content": "In times of crisis, the wise build bridges while the foolish build barriers.", "author": "Anonymous"},
    {"content": "The secret of change is to focus all of your energy not on fighting the old, but on building the new.", "author": "Socrates"},
]


def pick_hardcoded_quote(theme: str = "", seed: int | None = None) -> dict:
    rng = random.Random(seed) if seed is not None else random.Random()
    return dict(rng.choice(HARDCODED_QUOTES))


def fetch_quote(theme_keyword: str, api_key: str = "") -> dict:
    """Return {content, author, theme} using Gemini. Falls back to hardcoded list."""
    if api_key:
        result = _fetch_quote_gemini(theme_keyword, api_key)
        if result:
            return {**result, "theme": theme_keyword}
    return {**pick_hardcoded_quote(theme_keyword), "theme": theme_keyword}


def _fetch_quote_gemini(theme_keyword: str, api_key: str) -> dict | None:
    try:
        from google import genai
    except ImportError:
        return None

    try:
        client = genai.Client(api_key=api_key)
        prompt = (
            f"Give me one real, well-known quote related to the theme: '{theme_keyword}'. "
            f"The quote must be from a real named person (not Anonymous). "
            f"Max 140 characters. "
            f'Respond with ONLY a JSON object: {{"content": "...", "author": "Full Name"}}'
        )
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[prompt],
        )
        raw = (response.text or "").strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
        parsed = json.loads(raw)
        if (
            isinstance(parsed, dict)
            and isinstance(parsed.get("content"), str)
            and isinstance(parsed.get("author"), str)
            and parsed["content"].strip()
            and parsed["author"].strip()
        ):
            return {"content": parsed["content"].strip(), "author": parsed["author"].strip()}
    except Exception as e:
        print(f"[fetch_quote] gemini failed: {e}")
    return None
