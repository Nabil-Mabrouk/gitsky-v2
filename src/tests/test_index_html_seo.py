"""HTML de base du frontend (index.html) et SEO — audit du 2026-12-07.

Les robots sans JavaScript (Bing, aperçus de partage) ne voient QUE ce fichier.
Avant l'audit, son <title> était le nom technique du projet (« 0-hl »,
« st-h2o ») et il n'avait ni description ni Open Graph.
"""

import re

import pytest

from helpers import projet_genere  # noqa: E402


def _index(**project) -> str:
    with projet_genere("pain-scraper", project={"name": "pain-scraper", **project}) as dst:
        return (dst / "frontend" / "index.html").read_text(encoding="utf-8")


def _meta(html: str, attr: str, key: str) -> str | None:
    m = re.search(rf'<meta {attr}="{re.escape(key)}" content="([^"]*)"', html)
    return m.group(1) if m else None


def test_title_description_and_open_graph_come_from_the_project():
    html = _index(title="Pain Scraper", tagline="Les irritants du marché",
                  description="Repérez les irritants clients avant vos concurrents.")
    assert "<title>Pain Scraper — Les irritants du marché</title>" in html
    assert _meta(html, "name", "application-name") == "Pain Scraper"
    assert _meta(html, "name", "description") == "Repérez les irritants clients avant vos concurrents."
    assert _meta(html, "property", "og:title") == "Pain Scraper — Les irritants du marché"
    assert _meta(html, "property", "og:description") == "Repérez les irritants clients avant vos concurrents."
    assert _meta(html, "property", "og:site_name") == "Pain Scraper"
    assert _meta(html, "name", "twitter:card") == "summary"


def test_special_characters_are_escaped():
    html = _index(title='L\'atelier "A&B"', description="<script>alert(1)</script>")
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html
    assert '"A&B"' not in html  # guillemets et & échappés dans les attributs


def test_relative_share_image_becomes_absolute_on_the_project_domain():
    html = _index(og_image="/og.png", domain="pain-scraper.com")
    assert _meta(html, "property", "og:image") == "https://pain-scraper.com/og.png"
    assert _meta(html, "name", "twitter:card") == "summary_large_image"


def test_invalid_share_image_is_refused():
    with pytest.raises(Exception, match="og_image"):
        _index(og_image="javascript:alert(1)")


def test_without_project_title_falls_back_to_the_technical_name_without_description():
    html = _index()
    assert "<title>pain-scraper</title>" in html
    assert _meta(html, "name", "description") is None


def test_no_static_canonical():
    # Une canonical dans le HTML de base vaudrait pour TOUTES les pages de la
    # SPA et les rabattrait sur l'accueil : elle est posée page par page.
    assert 'rel="canonical"' not in _index(title="X")


def test_html_lang_follows_the_project_language():
    assert '<html lang="fr">' in _index()
    assert '<html lang="en">' in _index(lang="en")
    with pytest.raises(Exception, match="project.lang"):
        _index(lang='en" onload="x')
