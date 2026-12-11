"""Le style, son contenu et la skill voyagent avec un vrai projet Copier."""
import json
import re
import sys
from pathlib import Path

import pytest
import yaml
from copier import run_copy, run_update

from helpers import projet_genere
from test_generator_update import _git, _make_versioned_template

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC / "showcase"))
from generate import generate  # noqa: E402


def test_fresh_fleet_uses_gitsky_design_without_losing_operator_settings(monkeypatch):
    import copier
    calls = []
    monkeypatch.setattr(copier, "run_copy", lambda *args, **kwargs: calls.append((args, kwargs)))
    monkeypatch.chdir(SRC.parent)
    script = (SRC / "shared_services/scripts/bootstrap-fleet.sh").read_text("utf-8")
    snippet = re.search(r'from copier import run_copy\n(.*?)\n"', script, re.S)
    assert snippet
    exec("from copier import run_copy\n" + snippet.group(1).replace("${DOMAIN}", "fleet.example.com").replace("${FLEET_DIR}", "/tmp/fleet-test"), {})
    assert len(calls) == 1
    config = calls[0][1]["data"]
    assert config["project"]["name"] == "fleet-dashboard"
    assert config["project"]["domain"] == "fleet.example.com"
    assert config["modules"] == {"admin": True, "fleet": True}
    assert config["design"]["content"]["brand"] == "GitSky"
    assert config["design"]["style"] == "orbital"


def test_legacy_is_default():
    with projet_genere("legacy-design") as project:
        design = json.loads((project / "frontend/src/design/project.json").read_text("utf-8"))
        assert design["style"] == "legacy"
        assert (project / "frontend/src/landing-manifest.json").exists()


@pytest.mark.parametrize("name", ["gitsky", "orbit"])
def test_showcase_is_generated_with_content_and_discoverable_skill(tmp_path, name):
    project = generate(name, tmp_path / name)
    config = yaml.safe_load((SRC / "showcase" / f"{name}.yaml").read_text("utf-8"))
    design = json.loads((project / "frontend/src/design/project.json").read_text("utf-8"))
    assert design == config["design"]
    assert (project / ".agents/skills/gitsky-design/SKILL.md").is_file()
    assert (project / ".claude/skills/gitsky-design/SKILL.md").is_file()
    assert (project / "design/styles/orbital.md").is_file()
    assert config["design"]["brief"] in (project / "design/brief.md").read_text("utf-8")
    assert (project / "frontend/src/design/styles/orbital/scene.ts").exists()
    assert not (project / "frontend/node_modules").exists()
    with pytest.raises(FileExistsError):
        generate(name, project)


@pytest.mark.parametrize("design", [
    {"style": "not-a-style"}, {"style": "orbital", "version": 99},
    {"style": "orbital", "effects": "unknown"}, {"style": "orbital", "content": {}},
])
def test_invalid_design_is_rejected(design):
    with pytest.raises(ValueError):
        with projet_genere("bad-design", design=design):
            pass


def test_copier_update_preserves_design_but_updates_engine(tmp_path):
    source = tmp_path / "template"
    _make_versioned_template(source)
    project = tmp_path / "project"
    config = yaml.safe_load((SRC / "showcase/orbit.yaml").read_text("utf-8"))
    run_copy(str(source), str(project), data=config, defaults=True, quiet=True, unsafe=True, skip_tasks=True)
    _git(project, "init", "-q")
    _git(project, "config", "core.autocrlf", "false")
    _git(project, "config", "user.email", "test@example.com")
    _git(project, "config", "user.name", "Test")
    paths = ["frontend/src/design/project.json", "frontend/src/design/project.css", "design/brief.md", "design/decisions.md"]
    for path in paths:
        target = project / path
        if path.endswith(".json"):
            data = json.loads(target.read_text("utf-8")); data["content"]["brand"] = "Personnalisé"; data["appearance"] = {"colors": {"accent": "#226655"}, "heading_font": "serif"}
            target.write_text(json.dumps(data), "utf-8")
        else:
            target.write_text(target.read_text("utf-8") + "\n/* Personnalisé */\n", "utf-8")
    preserved = {path: (project / path).read_bytes() for path in paths}
    _git(project, "add", "-A"); _git(project, "commit", "-qm", "custom design")
    engine = source / "template/frontend/src/design/styles/orbital/orbital.css"
    engine.write_text(engine.read_text("utf-8") + "\n/* engine v2 */\n", "utf-8")
    _git(source, "add", "-A"); _git(source, "commit", "-qm", "engine update"); _git(source, "tag", "v0.9.1")
    run_update(str(project), defaults=True, overwrite=True, quiet=True, unsafe=True, skip_tasks=True)
    assert all((project / path).read_bytes() == value for path, value in preserved.items())
    assert "engine v2" in (project / "frontend/src/design/styles/orbital/orbital.css").read_text("utf-8")
