"""Exact Food-Name Matching with Normalization, Singular/Plural & Explicit Aliases.

Replaces unsafe bidirectional substring matching (which caused false matches
such as 'Ice' -> 'Basmati Rice'). Never performs partial substring containment.
"""

import re
from typing import Iterable
from app.models.food import FoodCommodity


def normalize_food_name(raw: str) -> str:
    cleaned = (raw or "").strip().lower()
    cleaned = re.sub(r"[/_,-]+", " ", cleaned)
    cleaned = re.sub(r"[^a-z0-9\s()]+", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def _singular_plural_variants(name: str) -> set[str]:
    """Generate exact whole-string singular/plural variants (no substring matching)."""
    variants = {name}
    words = name.split()
    if not words:
        return variants

    last = words[-1]
    prefix = " ".join(words[:-1])

    def add_last(alt: str) -> None:
        variants.add(f"{prefix} {alt}".strip())

    # Plural -> Singular
    if len(last) > 4 and last.endswith("ies"):
        add_last(last[:-3] + "y")
    elif len(last) > 4 and last.endswith("oes"):
        add_last(last[:-2])
    elif len(last) > 4 and last.endswith(("ches", "shes", "sses", "xes")):
        add_last(last[:-2])
    elif len(last) > 3 and last.endswith("s") and not last.endswith("ss"):
        add_last(last[:-1])

    # Singular -> Plural
    if len(last) > 2 and last.endswith("y") and last[-2] not in "aeiou":
        add_last(last[:-1] + "ies")
    elif last.endswith(("o", "ch", "sh", "x")):
        add_last(last + "es")
    elif not last.endswith("s"):
        add_last(last + "s")

    return variants


# Explicit curated aliases mapping normalized user terms -> exact normalized seeded commodity name
FOOD_ALIASES: dict[str, str] = {
    "strawberry": "strawberries",
    "fresh strawberry": "strawberries",
    "fresh strawberries": "strawberries",
    "apple": "apples",
    "fresh apple": "apples",
    "fresh apples": "apples",
    "gala apple": "apples",
    "fuji apple": "apples",
    "mango": "mangoes",
    "fresh mango": "mangoes",
    "fresh mangoes": "mangoes",
    "raisin": "dried raisins",
    "raisins": "dried raisins",
    "spinach": "baby spinach",
    "fresh spinach": "baby spinach",
    "broccoli": "fresh broccoli",
    "broccoli florets": "fresh broccoli",
    "tomato": "tomatoes",
    "fresh tomato": "tomatoes",
    "fresh tomatoes": "tomatoes",
    "green peas": "frozen green peas",
    "frozen peas": "frozen green peas",
    "whole milk": "whole milk (pasteurized)",
    "pasteurized milk": "whole milk (pasteurized)",
    "cow milk": "whole milk (pasteurized)",
    "fluid milk": "whole milk (pasteurized)",
    "cheddar": "cheddar cheese block",
    "cheddar cheese": "cheddar cheese block",
    "milk powder": "whole milk powder",
    "spray dried milk": "whole milk powder",
    "chicken breast": "fresh chicken breast",
    "raw chicken breast": "fresh chicken breast",
    "beef steak": "frozen beef steaks",
    "beef steaks": "frozen beef steaks",
    "frozen beef": "frozen beef steaks",
    "salmon": "atlantic salmon fillet",
    "salmon fillet": "atlantic salmon fillet",
    "fresh salmon": "atlantic salmon fillet",
    "canned tuna": "canned tuna in oil",
    "tuna in oil": "canned tuna in oil",
    "white bread": "sandwich bread loaf",
    "sandwich bread": "sandwich bread loaf",
    "bread loaf": "sandwich bread loaf",
    "butter biscuit": "butter biscuits crackers",
    "butter biscuits": "butter biscuits crackers",
    "cracker": "butter biscuits crackers",
    "crackers": "butter biscuits crackers",
    "rice": "basmati rice",
    "wheat flour": "whole wheat flour",
    "almond": "roasted almonds",
    "almonds": "roasted almonds",
    "walnut": "walnut halves",
    "walnuts": "walnut halves",
    "potato chip": "potato chips crisps",
    "potato chips": "potato chips crisps",
    "crisps": "potato chips crisps",
    "coffee": "roasted ground coffee",
    "ground coffee": "roasted ground coffee",
    "roasted coffee": "roasted ground coffee",
    "pasta sauce": "tomato pasta sauce",
    "tomato sauce": "tomato pasta sauce",
    "orange juice": "orange juice (not from concentrate)",
    "chilled orange juice": "orange juice (not from concentrate)",
    "soft drink": "carbonated soft drink",
    "soda": "carbonated soft drink",
    "sparkling beverage": "carbonated soft drink",
}


def match_food_commodity(
    food_name: str,
    commodities: Iterable[FoodCommodity],
) -> FoodCommodity | None:
    """Match a user-supplied food name strictly by exact name, alias, or singular/plural.

    Never uses substring containment.
    """
    norm_input = normalize_food_name(food_name)
    if not norm_input:
        return None

    commodity_list = list(commodities)
    exact_index: dict[str, FoodCommodity] = {}
    for c in commodity_list:
        key = normalize_food_name(c.name)
        exact_index[key] = c
        # Also index bare name without parenthetical modifier if unambiguous (e.g. 'whole milk')
        bare = re.sub(r"\s*\([^)]*\)\s*", " ", key).strip()
        bare = re.sub(r"\s+", " ", bare)
        if bare and bare not in exact_index:
            exact_index[bare] = c

    candidates = _singular_plural_variants(norm_input)

    # 1. Exact or singular/plural match against catalog names
    for cand in candidates:
        if cand in exact_index:
            return exact_index[cand]

    # 2. Explicit alias lookup
    for cand in candidates:
        target = FOOD_ALIASES.get(cand)
        if target and target in exact_index:
            return exact_index[target]

    return None
