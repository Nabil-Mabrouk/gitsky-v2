"""Un second serveur rattaché au fleet (écart au livre, Chap 26 et 23).

Chaque projet porte un `host` : vide = serveur principal (celui qui fait
tourner le dashboard), sinon le nom d'un second serveur (`FLEET_HOST` de ses
crons). Les crons de chaque serveur ne doivent voir que LEURS projets :
- /deploys/pending et /lifecycle/pending filtrés par `host` ;
- /projects/health-sweep ne juge que les projets de l'hôte qui envoie la carte
  (sinon chaque serveur déclarerait en panne les projets de l'autre).
Sans `host`, tout reste exactement comme avant pour le serveur principal.
"""

import asyncio
import atexit
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "generator" / "template"
sys.path.insert(0, str(BACKEND))

from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402
from sqlalchemy.ext.asyncio import (  # noqa: E402
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

import app.core.models  # noqa: E402,F401
import app.modules.fleet.models  # noqa: E402,F401
from app.core.config import get_settings  # noqa: E402
from app.core.database import Base, get_db  # noqa: E402
from app.modules.fleet.models import FleetLifecycleEvent, Project  # noqa: E402

_DB_FILE = Path(tempfile.gettempdir()) / f"gitsky_fleet_multihost_{os.getpid()}.db"
if _DB_FILE.exists():
    _DB_FILE.unlink()

engine = create_async_engine(f"sqlite+aiosqlite:///{_DB_FILE.as_posix()}")
factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def _create_tables() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


asyncio.run(_create_tables())


async def _override_get_db():
    async with factory() as session:
        yield session


from app.modules.fleet import router as fleet_router  # noqa: E402

app = FastAPI()
app.include_router(fleet_router, prefix="/api/fleet")
app.dependency_overrides[get_db] = _override_get_db
client = TestClient(app)

TOKEN = "s3cret-multihost"
H = {"X-Fleet-Token": TOKEN}


@atexit.register
def _cleanup() -> None:
    asyncio.run(engine.dispose())
    try:
        _DB_FILE.unlink()
    except OSError:
        pass


_SAVED_TOKEN: list[str] = []


def setup_function(_fn) -> None:
    # Réglage global (get_settings est mis en cache) : remis à sa valeur
    # d'origine après chaque test, sinon les autres fichiers de tests héritent
    # de ce jeton (bug réel : 14 échecs de test_fleet_router.py en suite complète).
    settings = get_settings()
    _SAVED_TOKEN.append(settings.fleet_register_token)
    settings.fleet_register_token = TOKEN

    async def _reset() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_reset())


def teardown_function(_fn) -> None:
    get_settings().fleet_register_token = _SAVED_TOKEN.pop()


def _register(name: str, **extra) -> dict:
    r = client.post("/api/fleet/projects/register", json={"name": name, **extra}, headers=H)
    assert r.status_code == 200, r.text
    return r.json()


async def _event(project: str, event_type: str) -> int:
    async with factory() as session:
        e = FleetLifecycleEvent(project_name=project, event_type=event_type)
        session.add(e)
        await session.commit()
        await session.refresh(e)
        return e.id


async def _events(project: str) -> list[str]:
    async with factory() as session:
        rows = await session.execute(
            select(FleetLifecycleEvent.event_type)
            .where(FleetLifecycleEvent.project_name == project)
            .order_by(FleetLifecycleEvent.id)
        )
        return list(rows.scalars())


async def _host_of(name: str) -> str | None:
    async with factory() as session:
        p = (await session.execute(select(Project).where(Project.name == name))).scalar_one()
        return p.host


# --- register ---------------------------------------------------------------


def test_register_without_host_lands_on_main_server():
    body = _register("alpha")
    assert body["host"] is None


def test_register_with_host_stores_it():
    body = _register("ai-qube", host="serveur2")
    assert body["host"] == "serveur2"


def test_re_register_without_host_keeps_existing_host():
    # register_fleet.py (copier task) ne connaît pas l'hôte : un nouvel appel
    # sans `host` ne doit pas ramener le projet sur le serveur principal.
    _register("ai-qube", host="serveur2")
    _register("ai-qube", domain="ai-qube.com")
    assert asyncio.run(_host_of("ai-qube")) == "serveur2"


def test_re_register_with_empty_host_moves_back_to_main_server():
    _register("ai-qube", host="serveur2")
    _register("ai-qube", host="")
    assert asyncio.run(_host_of("ai-qube")) is None


def test_register_rejects_invalid_host():
    r = client.post(
        "/api/fleet/projects/register",
        json={"name": "x", "host": "serveur 2; rm -rf"},
        headers=H,
    )
    assert r.status_code == 422


# --- /deploys/pending et /lifecycle/pending --------------------------------


def _lines(r) -> list[str]:
    assert r.status_code == 200, r.text
    return [line for line in r.text.splitlines() if line]


def test_deploys_pending_main_server_excludes_second_server_projects():
    _register("alpha")
    _register("ai-qube", host="serveur2")
    a = asyncio.run(_event("alpha", "deploy_triggered"))
    q = asyncio.run(_event("ai-qube", "deploy_triggered"))

    main = _lines(client.get("/api/fleet/deploys/pending", headers=H))
    assert f"{a}\talpha" in main
    assert f"{q}\tai-qube" not in main


def test_deploys_pending_second_server_sees_only_its_projects():
    _register("alpha")
    _register("ai-qube", host="serveur2")
    asyncio.run(_event("alpha", "deploy_triggered"))
    q = asyncio.run(_event("ai-qube", "deploy_triggered"))

    lines = _lines(client.get("/api/fleet/deploys/pending?host=serveur2", headers=H))
    assert lines == [f"{q}\tai-qube"]


def test_deploys_pending_main_server_still_sees_unregistered_projects():
    # Comportement d'avant conservé : un événement pour un projet absent du
    # registre reste au serveur principal, dont le poller signale alors
    # « répertoire introuvable » — jamais avalé en silence.
    u = asyncio.run(_event("fantome", "deploy_triggered"))
    assert f"{u}\tfantome" in _lines(client.get("/api/fleet/deploys/pending", headers=H))
    assert _lines(client.get("/api/fleet/deploys/pending?host=serveur2", headers=H)) == []


def test_lifecycle_pending_is_filtered_by_host():
    _register("alpha")
    _register("ai-qube", host="serveur2")
    a = asyncio.run(_event("alpha", "stop_requested"))
    q = asyncio.run(_event("ai-qube", "stop_requested"))

    main = _lines(client.get("/api/fleet/lifecycle/pending", headers=H))
    second = _lines(client.get("/api/fleet/lifecycle/pending?host=serveur2", headers=H))
    assert any(line.startswith(f"{a}\talpha\t") for line in main)
    assert not any("ai-qube" in line for line in main)
    assert len(second) == 1 and second[0].startswith(f"{q}\tai-qube\t")


def test_pending_rejects_invalid_host():
    r = client.get("/api/fleet/deploys/pending?host=../x", headers=H)
    assert r.status_code == 422


# --- /projects/health-sweep -------------------------------------------------


def _sweep(last_success: dict, host: str | None = None) -> dict:
    body = {"last_success": last_success, "now": datetime.now(timezone.utc).isoformat()}
    if host is not None:
        body["host"] = host
    r = client.post("/api/fleet/projects/health-sweep", json=body, headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def test_second_server_sweep_does_not_flag_main_server_projects():
    _register("alpha")
    _register("ai-qube", host="serveur2")
    fresh = datetime.now(timezone.utc).isoformat()

    result = _sweep({"ai-qube": fresh}, host="serveur2")
    assert result == {"failed": [], "recovered": []}
    assert asyncio.run(_events("alpha")) == ["born"]


def test_main_server_sweep_does_not_flag_second_server_projects():
    _register("alpha")
    _register("ai-qube", host="serveur2")
    fresh = datetime.now(timezone.utc).isoformat()

    result = _sweep({"alpha": fresh})
    assert result == {"failed": [], "recovered": []}
    assert asyncio.run(_events("ai-qube")) == ["born"]


def test_second_server_sweep_flags_its_own_silent_project():
    _register("ai-qube", host="serveur2")
    old = (datetime.now(timezone.utc) - timedelta(minutes=10)).isoformat()

    result = _sweep({"ai-qube": old}, host="serveur2")
    assert result["failed"] == ["ai-qube"]


def test_main_server_sweep_without_host_unchanged():
    # Le serveur principal n'envoie pas de host : un de ses projets absent de
    # la carte reste muet, exactement comme avant l'écart.
    _register("alpha")
    result = _sweep({})
    assert result["failed"] == ["alpha"]
