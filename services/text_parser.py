"""
Simple rule-based parsing of OCR text into recipe fields.

Does not use AI. When section headers are unclear, the full text is kept
in notes for manual editing rather than guessing incorrectly.
"""

import re
from dataclasses import dataclass


SECTION_HEADERS = {
    "ingredients": ("ingredients", "ingredient"),
    "instructions": ("instructions", "instruction", "method", "directions", "steps", "preparation"),
    "notes": ("notes", "note", "tips", "serves", "servings"),
}


@dataclass
class ParsedRecipeText:
    name: str
    description: str
    ingredients: str
    instructions: str
    notes: str


def _is_section_header(line: str) -> tuple[str, str] | None:
    """Return (section_key, remainder) if line looks like a section header."""
    stripped = line.strip().rstrip(":")
    if not stripped:
        return None

    lower = stripped.lower()
    for section, keywords in SECTION_HEADERS.items():
        for keyword in keywords:
            if lower == keyword:
                return section, ""
            if lower.startswith(keyword + " ") or lower.startswith(keyword + ":"):
                remainder = re.sub(rf"^{re.escape(keyword)}\s*:?\s*", "", stripped, flags=re.I)
                return section, remainder.strip()
    return None


def parse_ocr_text(text: str) -> ParsedRecipeText:
    """
    Best-effort split of OCR text into recipe fields.

    Falls back to placing the full text in notes when sections cannot
    be identified reliably.
    """
    text = text.strip()
    if not text:
        return ParsedRecipeText(
            name="Scanned Recipe (please rename)",
            description="",
            ingredients="",
            instructions="",
            notes="",
        )

    lines = text.splitlines()
    sections: dict[str, list[str]] = {
        "ingredients": [],
        "instructions": [],
        "notes": [],
    }
    current_section: str | None = None
    preamble: list[str] = []

    for line in lines:
        header = _is_section_header(line)
        if header:
            section_key, remainder = header
            current_section = section_key
            if remainder:
                sections[section_key].append(remainder)
        elif current_section:
            sections[current_section].append(line)
        else:
            preamble.append(line)

    name = ""
    description = ""

    if preamble:
        name = preamble[0].strip()
        if len(name) > 120:
            name = name[:120].strip()
        if len(preamble) > 1:
            description = "\n".join(preamble[1:]).strip()

    ingredients = "\n".join(sections["ingredients"]).strip()
    instructions = "\n".join(sections["instructions"]).strip()
    notes = "\n".join(sections["notes"]).strip()

    # If we couldn't find clear sections, keep everything in notes for manual editing.
    if not ingredients and not instructions:
        return ParsedRecipeText(
            name=name or "Scanned Recipe (please rename)",
            description=description,
            ingredients="",
            instructions="",
            notes=f"Extracted recipe text:\n\n{text}",
        )

    if not name:
        name = "Scanned Recipe (please rename)"

    return ParsedRecipeText(
        name=name,
        description=description,
        ingredients=ingredients,
        instructions=instructions,
        notes=notes,
    )
