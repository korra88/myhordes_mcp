"""`search_knowledge`: one search over the advisor's notes (knowledge/, curated.py) and the
scraped wiki (wiki.py). The bot called search_knowledge and search_wiki (the old wiki tool) together in 12 of
the 31 eval turns that searched (2026-11-21): one tool, notes first, then the wiki.
"""

from . import curated, wiki

SOURCES = ("", "notes", "wiki")


def note_sections() -> list[str]:
    return sorted(d.name for d in curated.KNOWLEDGE_DIR.iterdir() if d.is_dir() and not d.name.startswith("."))


def catalogue() -> str:
    """What can be searched: the notes' sections and the wiki's categories."""
    lines = ["Advisor notes, sections: " + ", ".join(note_sections()) + "."]
    cats = wiki.format_categories().split("\n")
    lines += [""] + cats
    return "\n".join(lines).strip()


def search(query: str, source: str = "", category: str = "", limit: int = 5) -> str:
    source, category = (source or "").strip().lower(), (category or "").strip().lower()
    if source not in SOURCES:
        return "Error: source must be '' (notes and wiki), 'notes' or 'wiki'."
    if not query.strip():
        return catalogue()
    sections = note_sections()
    cats = [c.lower() for c in wiki.get_categories()] if wiki.is_loaded() else []
    if category and category not in sections and category not in cats:
        return (f"Error: category '{category}' is neither a notes section ({', '.join(sections)}) "
                f"nor a wiki category ({', '.join(cats)}).")
    parts = []
    if source in ("", "notes"):
        # a category the notes do not have (a wiki category) searches all the notes
        parts += ["# Advisor notes", curated.search(query, section=category if category in sections else "")]
    if source in ("", "wiki"):
        parts += ["# Wiki (en.mhwiki.org)", wiki.format_search(query, category=category if category in cats else "",
                                                               limit=limit)]
    return "\n\n".join(parts)
