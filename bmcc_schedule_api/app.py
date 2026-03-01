from fastapi import FastAPI, HTTPException, Query
import html as html_lib
import json
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

SCHEDULE_BASE_URL = "https://bmcconline.com/schedule"
CATALOG_BASE_URL = "https://catalog.bluecc.edu"
CATALOG_PROGRAMS = {
    "aaot": "/preview_program.php?catoid=13&poid=1734&print",
    "asot-cs": "/preview_program.php?catoid=13&poid=1739&print",
    "ast-business": "/preview_program.php?catoid=13&poid=1769&print",
}
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/121.0.0.0 Safari/537.36"
)

app = FastAPI(
    title="BMCC Schedule API",
    version="0.2.0",
    description="Fetches BMCC live schedule and catalog data for planning agents.",
)


def fetch_html(url: str) -> str:
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to fetch source: {url}",
        ) from exc
    return resp.text


def parse_terms(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    select = soup.select_one("#term-select select")
    if not select:
        raise HTTPException(status_code=502, detail="Term selector not found.")
    terms = []
    for option in select.find_all("option"):
        value = option.get("value")
        label = option.get_text(strip=True)
        if not value or value == "all-terms":
            continue
        terms.append({"id": value, "label": label})
    if not terms:
        raise HTTPException(status_code=502, detail="No terms found in schedule.")
    return terms


def parse_term_label(soup: BeautifulSoup) -> str:
    title = soup.select_one("#title")
    return title.get_text(strip=True) if title else ""


def parse_sessions(cell) -> list:
    raw = cell.get("data-sessions")
    if not raw:
        return []
    try:
        return json.loads(html_lib.unescape(raw))
    except json.JSONDecodeError:
        return []


def normalize_delivery(value: str) -> str:
    return value.strip().lower()


def parse_delivery_filter(value: str) -> set[str]:
    normalized = value.lower()
    normalized = normalized.replace("on ground", "onground")
    normalized = normalized.replace("on-ground", "onground")
    normalized = normalized.replace("hy flex", "hyflex")
    normalized = normalized.replace("hy-flex", "hyflex")
    normalized = normalized.replace("/", ",")
    normalized = normalized.replace("|", ",")
    normalized = normalized.replace(";", ",")
    normalized = normalized.replace(" or ", ",")
    normalized = normalized.replace(" and ", ",")
    parts: list[str] = []
    for part in normalized.split(","):
        part = part.strip()
        if not part:
            continue
        parts.extend(part.split())
    return {token.strip() for token in parts if token.strip()}


def find_catalog_content(soup: BeautifulSoup):
    selectors = [
        "td.block_content",
        ".block_content",
        "#content",
        ".content",
    ]
    for selector in selectors:
        node = soup.select_one(selector)
        if node:
            return node
    return soup.body or soup


def extract_catalog(html: str, source_url: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    title = ""
    if soup.title:
        title = soup.title.get_text(strip=True)
    if not title:
        heading = soup.find(["h1", "h2"])
        if heading:
            title = heading.get_text(strip=True)

    content = find_catalog_content(soup)
    text = content.get_text("\n", strip=True)
    text = "\n".join(line for line in text.splitlines() if line.strip())

    links = []
    for anchor in content.find_all("a", href=True):
        href = urljoin(CATALOG_BASE_URL, anchor["href"])
        if href not in links:
            links.append(href)
        if len(links) >= 200:
            break

    return {
        "source_url": source_url,
        "title": title,
        "text": text,
        "links": links,
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/terms")
def terms() -> dict:
    html = fetch_html(SCHEDULE_BASE_URL)
    return {"source_url": SCHEDULE_BASE_URL, "terms": parse_terms(html)}


@app.get("/schedule/{term_id}")
def schedule(
    term_id: str,
    delivery: str | None = Query(
        default=None,
        description="Comma-separated delivery filters (Online, Hybrid, Zoom, HYFLEX, Flex, Onground).",
    ),
    q: str | None = Query(
        default=None,
        description="Case-insensitive substring match on course code or name.",
    ),
    limit: int | None = Query(
        default=None,
        ge=1,
        description="Maximum number of courses to return.",
    ),
) -> dict:
    term_url = f"{SCHEDULE_BASE_URL}/session/{term_id}"
    html = fetch_html(term_url)
    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one("#courses-table")
    if not table:
        raise HTTPException(status_code=502, detail="Course table not found.")

    delivery_filter = parse_delivery_filter(delivery) if delivery else None

    results = []
    rows = table.select("tbody tr.course-row")
    for row in rows:
        cells = [td.get_text(" ", strip=True) for td in row.find_all("td")]
        if len(cells) < 9:
            continue

        delivery_raw = cells[4]
        delivery_value = delivery_raw.split()[0] if delivery_raw else ""
        delivery_norm = normalize_delivery(delivery_value)

        if delivery_filter and delivery_norm not in delivery_filter:
            continue

        code = cells[2]
        name = cells[5]
        if q:
            needle = q.strip().lower()
            if needle and needle not in code.lower() and needle not in name.lower():
                continue

        sessions_cell = row.find("td", class_="sessions")
        sessions = parse_sessions(sessions_cell) if sessions_cell else []

        results.append(
            {
                "course_id": row.get("data-course-id"),
                "open_seats": cells[1],
                "code": code,
                "section": cells[3],
                "delivery": delivery_value,
                "delivery_raw": delivery_raw,
                "name": name,
                "credits": cells[6],
                "instructor": cells[7],
                "times": cells[8],
                "sessions": sessions,
                "no_cost": row.get("data-nocost") == "true",
                "low_cost": row.get("data-lowcost") == "true",
            }
        )
        if limit and len(results) >= limit:
            break

    return {
        "term_id": term_id,
        "term_label": parse_term_label(soup),
        "source_url": term_url,
        "filters": {"delivery": delivery_filter, "q": q, "limit": limit},
        "count": len(results),
        "courses": results,
    }


@app.get("/catalog/aaot")
def catalog_aaot() -> dict:
    path = CATALOG_PROGRAMS["aaot"]
    url = urljoin(CATALOG_BASE_URL, path)
    html = fetch_html(url)
    return extract_catalog(html, url)


@app.get("/catalog/asot-cs")
def catalog_asot_cs() -> dict:
    path = CATALOG_PROGRAMS["asot-cs"]
    url = urljoin(CATALOG_BASE_URL, path)
    html = fetch_html(url)
    return extract_catalog(html, url)


@app.get("/catalog/ast-business")
def catalog_ast_business() -> dict:
    path = CATALOG_PROGRAMS["ast-business"]
    url = urljoin(CATALOG_BASE_URL, path)
    html = fetch_html(url)
    return extract_catalog(html, url)


@app.get("/catalog/program/{poid}")
def catalog_program(
    poid: str,
    catoid: int = Query(default=13, ge=1),
    print_view: bool = Query(default=True),
) -> dict:
    suffix = f"/preview_program.php?catoid={catoid}&poid={poid}"
    if print_view:
        suffix += "&print"
    url = urljoin(CATALOG_BASE_URL, suffix)
    html = fetch_html(url)
    return extract_catalog(html, url)
