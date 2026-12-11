import re


def _normalize_url(url):
    url = url.strip()
    if not url.startswith(("http://", "https://", "www.")):
        if "." in url:
            url = "https://" + url
    return url


def resolve_url(query):
    """Convierte una peticion de 'abre X' a una URL razonable."""
    q = query.lower().strip()
    q = re.sub(r"^(abre|abrir|navega a|ve a)\s+", "", q).strip()

    direct = {
        "youtube": "https://www.youtube.com",
        "google": "https://www.google.com",
        "gmail": "https://mail.google.com",
        "gmail.com": "https://mail.google.com",
        "github": "https://github.com",
        "twitter": "https://www.twitter.com",
        "x": "https://www.x.com",
        "facebook": "https://www.facebook.com",
        "instagram": "https://www.instagram.com",
        "youtube.com": "https://www.youtube.com",
    }
    for k, v in direct.items():
        if q == k:
            return v

    if "busca " in q or "buscar " in q:
        term = re.sub(r"^(busca |buscar |en google |google )", "", q).strip()
        return f"https://www.google.com/search?q={term.replace(' ', '+')}"

    if q.startswith("youtube "):
        term = q.replace("youtube", "").strip()
        if term:
            return f"https://www.youtube.com/results?search_query={term.replace(' ', '+')}"
        return direct["youtube"]

    if q.startswith(("busca en youtube ", "buscar en youtube ")):
        term = re.sub(r"^busca\s+en\s+youtube\s+", "", q).strip()
        return f"https://www.youtube.com/results?search_query={term.replace(' ', '+')}"

    # si parece un dominio/url
    if "." in q and " " not in q:
        return _normalize_url(q)

    return None


def _run_page(url, headless, extractor, error_prefix="Error navegando"):
    """Abre `url` en Chromium, aplica `extractor(page)` y devuelve su texto."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return "[Playwright no disponible]"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            page = browser.new_page()
            page.goto(url, timeout=30000, wait_until="domcontentloaded")
            page.wait_for_timeout(1500)
            result = extractor(page)
            browser.close()
            return result
    except Exception as e:
        return f"[{error_prefix}: {e}]"


def extract_content(url, max_chars=1500):
    """Abre la URL en Chromium controlado (headful, visible) y extrae texto."""
    def _extract(page):
        return f"[{page.title()}]\n{page.inner_text('body')[:max_chars]}"

    return _run_page(url, False, _extract)


def web_search(query):
    return extract_content(
        f"https://www.bing.com/search?q={query.replace(' ', '+')}"
    )


def web_definition(query, num_results=3):
    """Busca una definicion y devuelve solo titulos + snippets (no toda la pagina)."""
    def _extract(page):
        items = page.query_selector_all("li.b_algo")
        lines = []
        for item in items[:num_results]:
            h = item.query_selector("h2")
            p = item.query_selector("p")
            title = h.inner_text().strip() if h else ""
            snippet = p.inner_text().strip() if p else ""
            if title:
                line = f"- {title}"
                if snippet:
                    line += f": {snippet[:300]}"
                lines.append(line)
        if lines:
            return "\n".join(lines)
        return "No encontre una definicion clara. Mejora la busqueda."

    return _run_page(
        f"https://www.bing.com/search?q={query.replace(' ', '+')}",
        True,
        _extract,
        "Error buscando definicion",
    )
