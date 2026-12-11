"""Génère les vitrines locales depuis les fichiers de travail, sans déploiement.

Copier source snapshot contains tracked + non-ignored untracked source only;
never copies node_modules, local databases, secrets or generated fixtures.
"""
import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml
from copier import run_copy

ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / "src/generator"


def generate(project: str, destination: Path) -> Path:
    if destination.exists():
        raise FileExistsError(f"Destination déjà présente : {destination}. Choisir --out avec un nouveau dossier.")
    config = yaml.safe_load((Path(__file__).parent / f"{project}.yaml").read_text("utf-8"))
    # Snapshot explicite : ni dépendance à un commit, ni copie de fichiers ignorés.
    files = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=GENERATOR
    ).decode("utf-8").split("\0")
    with tempfile.TemporaryDirectory(prefix="gitsky-showcase-") as temp:
        source = Path(temp) / "template-source"
        source.mkdir()
        for relative in filter(None, files):
            origin = GENERATOR / relative
            if not origin.is_file():
                continue
            target = source / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(origin, target)
        run_copy(str(source), str(destination), data=config, defaults=True, quiet=True,
                 unsafe=True, skip_tasks=True)
    # Source durable pour les réponses ; le snapshot n'est qu'un transport local.
    answers_path = destination / ".copier-answers.yml"
    answers = yaml.safe_load(answers_path.read_text("utf-8"))
    answers["_src_path"] = str(GENERATOR)
    answers_path.write_text(yaml.safe_dump(answers, allow_unicode=True, sort_keys=False), "utf-8")
    return destination


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", choices=("gitsky", "orbit"), required=True)
    parser.add_argument("--out", type=Path, help="Nouveau dossier de destination")
    args = parser.parse_args()
    destination = args.out or ROOT / "src/generated" / args.project
    print(generate(args.project, destination.resolve()))
    print("Projet généré. Depuis frontend/ : npm install puis npm run dev.")
    print("Aucune inscription de flotte, aucun commit ni déploiement effectué.")


if __name__ == "__main__":
    main()
