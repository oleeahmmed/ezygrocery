"""Fetch and parse product listings from chaldal.com category pages."""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Iterable

USER_AGENT = (
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
    'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
)

# Extra URLs to try when the primary category.json URL fails (slug -> alternates)
CATEGORY_URL_FALLBACKS: dict[str, list[str]] = {
    'fresh-fruits': ['https://chaldal.com/fresh-fruit'],
    'skin-care': ['https://chaldal.com/skincare'],
    'womens-care': ['https://chaldal.com/feminine-care'],
    'bird-other-pet-food': ['https://chaldal.com/bird-food'],
    'herbal-digestive-aids': ['https://chaldal.com/herbal-products'],
    'mouthwashes-inhaler-balm': ['https://chaldal.com/mouthwash-others'],
    'baking': ['https://chaldal.com/baking-ingredients', 'https://chaldal.com/baking-tools'],
    'frozen-canned': ['https://chaldal.com/frozen-parathas-roti'],
}


@dataclass(frozen=True)
class ChaldalProduct:
    variant_id: int
    name: str
    slug: str
    mrp: int
    price: int
    image_url: str
    weight: str
    description: str


def _decode_json_string(value: str) -> str:
    if not value:
        return ''
    try:
        return json.loads(f'"{value}"')
    except json.JSONDecodeError:
        return value.replace('\\n', '\n').replace('\\r', '\r').replace('\\"', '"')


def fetch_category_html(url: str, timeout: int = 30) -> str:
    request = urllib.request.Request(url, headers={'User-Agent': USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode('utf-8', errors='ignore')


def parse_products(html: str, limit: int = 0) -> list[ChaldalProduct]:
    """Extract product variants embedded in a Chaldal category page.

    limit=0 imports every product found on the page.
    """
    parts = html.split('"ProductVariantId":')
    results: list[ChaldalProduct] = []
    seen: set[int] = set()
    max_items = limit if limit > 0 else None

    for part in parts[1:]:
        if max_items is not None and len(results) >= max_items:
            break

        try:
            variant_id = int(part.split(',', 1)[0])
        except (ValueError, IndexError):
            continue

        if variant_id in seen:
            continue
        seen.add(variant_id)

        image_match = re.search(r'"PictureUrls":\["([^"]+)"', part)
        if not image_match:
            continue

        name_short = _decode_json_string(
            _match_group(part, r'"NameWithoutSubText":"((?:[^"\\]|\\.)*)"')
        )
        sub_text = _decode_json_string(_match_group(part, r'"SubText":"((?:[^"\\]|\\.)*)"'))
        if name_short:
            name = f'{name_short} {sub_text}'.strip()
        else:
            name = _decode_json_string(_match_group(part, r'"Name":"((?:[^"\\]|\\.)*)"'))

        slug = _match_group(part, r'"Slug":"([^"]+)"')
        mrp = int(_match_group(part, r'"Price":\{"Lo":(\d+)') or 0)
        price = int(_match_group(part, r'"DiscountedPrice":\{"Lo":(\d+)') or mrp)
        description = _decode_json_string(
            _match_group(part, r'"LongDescription":"((?:[^"\\]|\\.)*)"')
        )[:1000]

        if not name or not slug:
            continue

        results.append(
            ChaldalProduct(
                variant_id=variant_id,
                name=name,
                slug=slug,
                mrp=mrp,
                price=price,
                image_url=image_match.group(1),
                weight=sub_text,
                description=description or name,
            )
        )

    return results


def _match_group(text: str, pattern: str) -> str:
    match = re.search(pattern, text)
    return match.group(1) if match else ''


def fetch_category_products(
    url: str,
    *,
    limit: int = 0,
    delay_seconds: float = 0.0,
    retries: int = 2,
) -> list[ChaldalProduct]:
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            html = fetch_category_html(url)
            return parse_products(html, limit=limit)
        except (urllib.error.URLError, TimeoutError, urllib.error.HTTPError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f'Failed to fetch {url}: {last_error}')


def urls_for_category(json_slug: str, primary_url: str) -> list[str]:
    """Primary URL plus configured fallbacks, deduplicated."""
    urls = [primary_url]
    urls.extend(CATEGORY_URL_FALLBACKS.get(json_slug, []))
    seen: set[str] = set()
    out: list[str] = []
    for u in urls:
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


def fetch_category_products_multi(
    json_slug: str,
    primary_url: str,
    *,
    limit: int = 0,
    delay_seconds: float = 0.0,
    retries: int = 2,
) -> tuple[list[ChaldalProduct], str | None]:
    """Try primary + fallback URLs; merge products by variant_id."""
    merged: dict[int, ChaldalProduct] = {}
    used_url: str | None = None
    errors: list[str] = []

    for url in urls_for_category(json_slug, primary_url):
        if delay_seconds:
            time.sleep(delay_seconds)
        try:
            batch = fetch_category_products(url, limit=limit, delay_seconds=0, retries=retries)
        except RuntimeError as exc:
            errors.append(str(exc))
            continue
        if batch:
            used_url = url
            for product in batch:
                merged[product.variant_id] = product
            if limit > 0 and len(merged) >= limit:
                break

    products = list(merged.values())
    if limit > 0:
        products = products[:limit]
    if not products and errors:
        raise RuntimeError(errors[-1])
    return products, used_url


def iter_category_targets(categories: Iterable[dict]) -> list[dict]:
    """
    Walk the category tree and return import targets with DB slugs.
    Uses the same slug rules as import_categories.
    """
    used_slugs: set[str] = set()
    targets: list[dict] = []

    def unique_slug(base_slug: str, parent_slug: str | None = None) -> str:
        slug = base_slug
        if slug not in used_slugs:
            used_slugs.add(slug)
            return slug
        prefix = f'{parent_slug}-' if parent_slug else ''
        candidate = f'{prefix}{base_slug}'
        counter = 2
        while candidate in used_slugs:
            candidate = f'{prefix}{base_slug}-{counter}'
            counter += 1
        used_slugs.add(candidate)
        return candidate

    def walk(nodes: Iterable[dict], parent_db_slug: str | None = None) -> None:
        for node in nodes:
            db_slug = unique_slug(node['slug'], parent_db_slug)
            children = node.get('subcategories') or []
            if children:
                walk(children, db_slug)
            elif node.get('url'):
                targets.append({
                    'json_slug': node['slug'],
                    'db_slug': db_slug,
                    'name': node['name'],
                    'url': node['url'],
                })

    walk(categories)
    return targets


def build_db_slug_map(categories: Iterable[dict]) -> dict[str, str]:
    """Map category JSON slug -> DB slug (last wins if JSON slug repeats)."""
    return {target['json_slug']: target['db_slug'] for target in iter_category_targets(categories)}


def iter_category_leaves(categories: Iterable[dict]) -> list[dict]:
    """Return leaf category nodes that have a Chaldal URL."""
    leaves: list[dict] = []

    def walk(nodes: Iterable[dict]) -> None:
        for node in nodes:
            children = node.get('subcategories') or []
            if children:
                walk(children)
            elif node.get('url'):
                leaves.append(node)

    walk(categories)
    return leaves

