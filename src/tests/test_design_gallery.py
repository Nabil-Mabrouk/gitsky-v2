"""Catalogue et aperçu sans effet de bord, puis même design transmis à Copier."""
import json
from pathlib import Path

import pytest

from test_fleet_create_project import client, _auth, SEED, generator_client
from helpers import projet_genere

GENERATOR = Path(__file__).resolve().parents[1] / "generator"


@pytest.fixture(autouse=True)
def configured_generator(monkeypatch):
    monkeypatch.setenv("GITSKY_GENERATOR_PATH", str(GENERATOR))


def test_catalog_requires_admin_and_comes_from_registry():
    assert client.get("/api/fleet/design-catalog").status_code == 401
    assert client.get("/api/fleet/design-catalog", headers=_auth(SEED["user_id"])).status_code == 403
    result = client.get("/api/fleet/design-catalog", headers=_auth(SEED["admin_id"]))
    assert result.status_code == 200
    catalog = result.json()
    assert {s["id"] for s in catalog} == {"orbital", "legacy", "folio", "prisme"}
    assert next(s for s in catalog if s["id"] == "orbital")["effects"] == ["essential", "enhanced"]
    assert all("starter" not in s for s in catalog)


def test_missing_generator_returns_actionable_503(monkeypatch):
    monkeypatch.delenv("GITSKY_GENERATOR_PATH")
    assert client.get("/api/fleet/design-catalog", headers=_auth(SEED["admin_id"])).status_code == 503


def test_preview_is_read_only_and_matches_creation(monkeypatch, tmp_path):
    calls = []
    def generate(name, config, root):
        calls.append(config)
        dest = tmp_path / name
        dest.mkdir()
        return dest
    monkeypatch.setattr(generator_client, "generate_project", generate)
    choice = {"style": "orbital", "version": 1, "effects": "essential", "description": "Un outil de recherche pour les équipes.", "appearance": {"colors": {"accent": "#117755"}, "heading_font": "serif", "body_font": "sans"}}
    preview = client.post("/api/fleet/design-preview", headers=_auth(SEED["admin_id"]), json={"name": "gallery-created", "design": choice})
    assert preview.status_code == 200
    assert calls == []
    assert preview.json()["design"]["content"]["brand"] == "gallery-created"
    assert preview.json()["design"]["content"]["description"] == choice["description"]
    created = client.post("/api/fleet/projects", headers=_auth(SEED["admin_id"]), json={"name": "gallery-created", "modules": {}, "design": choice})
    assert created.status_code == 201
    assert calls[0]["design"] == preview.json()["design"]


@pytest.mark.parametrize("choice", [
    {"style": "../secret"}, {"style": "orbital", "version": 100},
    {"style": "legacy", "effects": "enhanced"}, {"style": "orbital", "effects": "flash"},
    {"style": "orbital", "content": {"injected": True}},
    {"style": "folio", "appearance": {"colors": {"accent": "red; color: black"}}},
    {"style": "folio", "appearance": {"colors": {"secondary": "#ffffff"}}},
    {"style": "prisme", "appearance": {"heading_font": "https://example.com/font"}},
])
def test_invalid_choice_rejected_before_creation(monkeypatch, choice):
    calls = []
    monkeypatch.setattr(generator_client, "generate_project", lambda *a: calls.append(a))
    for endpoint in ("design-preview", "projects"):
        result = client.post(f"/api/fleet/{endpoint}", headers=_auth(SEED["admin_id"]), json={"name": "invalid-gallery", "design": choice})
        assert result.status_code == 422
    assert calls == []


def test_preview_requires_admin():
    payload = {"name": "test", "design": {"style": "orbital"}}
    assert client.post("/api/fleet/design-preview", json=payload).status_code == 401
    assert client.post("/api/fleet/design-preview", json=payload, headers=_auth(SEED["user_id"])).status_code == 403


def test_legacy_preview_matches_legacy_generation_content():
    result = generator_client.build_config("simple-projet", {}, design={"style": "legacy", "description": "Un petit projet"})
    assert result["design"]["style"] == "legacy"
    assert result["landing"]["blocks"][0]["headline"] == "simple-projet"
    assert result["landing"]["blocks"][0]["subhead"] == "Un petit projet"


@pytest.mark.parametrize("style,effects", [("orbital", "enhanced"), ("folio", "essential"), ("prisme", "enhanced")])
def test_gallery_configuration_materializes_with_skill(style, effects):
    config = generator_client.build_config("from-gallery", {}, design={"style": style, "version": 1, "effects": effects, "description": "Une idée précise", "appearance": {"colors": {"accent": "#317754"}, "heading_font": "serif", "body_font": "humanist"}})
    with projet_genere("from-gallery", **config) as project:
        generated = json.loads((project / "frontend/src/design/project.json").read_text("utf-8"))
        assert generated == config["design"]
        assert (project / ".agents/skills/gitsky-design/SKILL.md").is_file()
        assert (project / f"design/styles/{style}.md").is_file()
        assert (project / f"frontend/public/design/{style}.svg").is_file()
        assert "Une idée précise" in (project / "design/brief.md").read_text("utf-8")
        assert generated["content"]["brand"] != "GitSky"
