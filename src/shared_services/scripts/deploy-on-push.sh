#!/usr/bin/env bash
# =============================================================================
# shared_services/scripts/deploy-on-push.sh — Redeploy déclenché par push GitHub.
# (Chap 26 §Pipeline de déploiement)
#
# Cron court (1-2 min) : interroge GET /api/fleet/deploys/pending (événements
# deploy_triggered pas encore traités par CE script — curseur local dans
# STATE_FILE), puis pour chaque projet en attente : git pull --ff-only +
# (optionnel) copier update + docker compose up -d --build + vérification
# /health, et reporte le résultat à /api/fleet/maintenance/report (job="deploy").
#
# Le webhook (POST /api/fleet/webhooks/github/{name}, Chap 26) ne fait QUE
# vérifier la signature et journaliser un deploy_triggered filtré sur la
# branche de déploiement — c'est CE script, tournant sur l'hôte avec un accès
# réel à Docker, qui exécute le redeploy. Le conteneur dashboard n'a lui aucun
# accès Docker : la surface d'attaque d'un conteneur public-facing reste
# minimale (choix d'architecture Chap 26, alternative écartée : socket Docker
# monté dans le conteneur dashboard).
#
# Env requis :
#   FLEET_URL             — URL du dashboard
#   FLEET_REGISTER_TOKEN  — jeton machine-à-machine (X-Fleet-Token), même que
#                           fleet-health.sh / backup-fleet.sh
# Env optionnel :
#   FLEET_HOST         — nom de CE serveur s'il n'est pas le principal (vide
#                        sinon) : le dashboard ne renvoie que ses projets.
#   PROJECTS_DIR       — racine des projets déployés (défaut /opt/gitsky/projects)
#   STATE_FILE         — curseur local (défaut /var/lib/gitsky/deploy-on-push.state)
#   RUN_COPIER_UPDATE  — "1" pour lancer `copier update --trust` avant le build
#                        (défaut désactivé : peut demander une résolution de
#                        conflit interactive, pas sûr sans supervision, sous cron)
#   HEALTH_CHECK_RETRIES / HEALTH_CHECK_DELAY — essais / délai (s) entre deux
#                        sondes /health post-build (défauts 6 / 5, soit 30 s
#                        max) — configurables pour que les tests n'attendent
#                        pas réellement ce délai.
# =============================================================================

set -euo pipefail

FLEET_URL="${FLEET_URL:?FLEET_URL requis}"
FLEET_REGISTER_TOKEN="${FLEET_REGISTER_TOKEN:?FLEET_REGISTER_TOKEN requis}"
# Second serveur rattaché au fleet (écart au livre, Chap 26) : son nom, vide
# sur le serveur principal. Slug uniquement : il part tel quel dans une URL.
FLEET_HOST="${FLEET_HOST:-}"
if [[ ! "$FLEET_HOST" =~ ^([a-z0-9][a-z0-9-]{0,62})?$ ]]; then
    echo "FLEET_HOST invalide (slug attendu) : ${FLEET_HOST}" >&2
    exit 2
fi
HOST_QUERY="${FLEET_HOST:+&host=${FLEET_HOST}}"
PROJECTS_DIR="${PROJECTS_DIR:-/opt/gitsky/projects}"
STATE_FILE="${STATE_FILE:-/var/lib/gitsky/deploy-on-push.state}"
LOCK_FILE="${LOCK_FILE:-/var/lib/gitsky/deploy-on-push.lock}"
RUN_COPIER_UPDATE="${RUN_COPIER_UPDATE:-0}"
HEALTH_CHECK_RETRIES="${HEALTH_CHECK_RETRIES:-6}"
HEALTH_CHECK_DELAY="${HEALTH_CHECK_DELAY:-5}"

mkdir -p "$(dirname "$STATE_FILE")" "$(dirname "$LOCK_FILE")"

# Verrou non bloquant (bug de prod réel, 2026-11-04) : ce cron tourne toutes
# les 2 min (crontab.fleet), mais un redeploy (git pull + build de 4 images)
# dépasse régulièrement ce délai dès qu'un projet accumule plusieurs images à
# builder. Sans verrou, le tick suivant démarre une SECONDE exécution pendant
# que la première tourne encore : collision sur le ref git distant
# ("cannot lock ref refs/remotes/origin/main") et sur les noms de conteneurs
# Docker (Compose auto-nomme un conteneur en recreate, la 2e exécution choisit
# le même nom -> "Conflict. The container name ... is already in use").
# Observé en prod sur cryptazy et f-ynd, bloqués en échec sur CHAQUE webhook
# reçu pendant 4 jours. `flock -n` : une exécution déjà en cours fait sortir
# le tick suivant immédiatement (exit 0, pas un échec) plutôt que d'attendre
# ou de se battre avec elle — le tick d'après reprendra une fois libre.
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
    echo "Une exécution de deploy-on-push.sh est déjà en cours — on sort, le prochain tick reprendra."
    exit 0
fi
LAST_ID=$(cat "$STATE_FILE" 2>/dev/null || echo 0)
[[ "$LAST_ID" =~ ^[0-9]+$ ]] || LAST_ID=0

report() {
    # $1=project $2=status $3=summary — reporting best-effort (`|| true`) :
    # un échec de reporting ne doit jamais faire échouer le script lui-même,
    # même raisonnement que backup-fleet.sh / fleet-disk.sh.
    curl -fsS -X POST "${FLEET_URL}/api/fleet/maintenance/report" \
        -H "X-Fleet-Token: ${FLEET_REGISTER_TOKEN}" \
        -H "Content-Type: application/json" \
        -d "{\"job\":\"deploy\",\"status\":\"$2\",\"project\":\"$1\",\"summary\":\"$3\"}" \
        >/dev/null || true
}

deploy_one() {
    local project="$1"
    local dir="${PROJECTS_DIR}/${project}"

    if [[ ! -d "$dir" ]]; then
        echo "  ✗ ${project} : répertoire introuvable (${dir})."
        report "$project" "failure" "répertoire introuvable : ${dir}"
        return 1
    fi

    echo "Redeploy de ${project}..."
    # --ff-only : jamais de merge/rebase automatique. Le serveur ne fait que
    # pull (règle établie ce trimestre) — un historique divergent doit faire
    # échouer bruyamment ce script, pas être résolu en silence.
    if ! (
        cd "$dir" \
            && git pull --ff-only \
            && { [[ "$RUN_COPIER_UPDATE" != "1" ]] || copier update --trust --defaults; } \
            && GIT_SHA="$(git rev-parse --short HEAD)" docker compose up -d --build
    ); then
        echo "  ✗ ${project} : git pull / copier update / docker compose up a échoué."
        report "$project" "failure" "git pull / docker compose up a échoué"
        return 1
    fi

    # Convention `{projet}_backend` (compose de prod), même que fleet-health.sh.
    # Python, pas curl : les images backend GitSky (Chap 21) n'installent
    # délibérément pas curl (le HEALTHCHECK du Dockerfile sonde déjà en
    # Python) — un `docker exec ... curl` échouait donc TOUJOURS en silence
    # (127, "not found"), quel que soit le succès réel du redeploy. Même bug,
    # même fix que fleet-health.sh (trouvé indépendamment ici en vérifiant
    # un vrai cycle de redeploy bout en bout).
    #
    # HEALTH_CHECK_RETRIES essais / HEALTH_CHECK_DELAY s (30 s par défaut) :
    # `docker compose up -d --build` rend la main dès que les conteneurs
    # DÉMARRENT, pas quand Gunicorn est prêt à accepter des connexions — un
    # premier essai immédiat échoue quasi systématiquement (bug de prod réel,
    # constaté sur un vrai cycle : le redeploy avait réellement réussi, seule
    # la sonde était trop pressée). Même ordre de grandeur que le
    # start-period du HEALTHCHECK du Dockerfile.
    for _ in $(seq 1 "$HEALTH_CHECK_RETRIES"); do
        if docker exec "${project}_backend" python -c '
import sys, urllib.request
try:
    sys.exit(0 if urllib.request.urlopen("http://localhost:8000/health", timeout=4).status == 200 else 1)
except Exception:
    sys.exit(1)
' >/dev/null 2>&1; then
            echo "  ✓ ${project} redéployé, /health répond."
            report "$project" "success" "redeploy ok"
            return 0
        fi
        sleep "$HEALTH_CHECK_DELAY"
    done
    echo "  ✗ ${project} : redeploy fait mais /health ne répond pas."
    report "$project" "failure" "redeploy fait mais /health ne répond pas"
    return 1
}

PENDING=$(curl -fsS "${FLEET_URL}/api/fleet/deploys/pending?since_id=${LAST_ID}${HOST_QUERY}" \
    -H "X-Fleet-Token: ${FLEET_REGISTER_TOKEN}")

if [[ -z "$PENDING" ]]; then
    exit 0
fi

FAILED=0
while IFS=$'\t' read -r id project; do
    [[ -z "$id" ]] && continue
    deploy_one "$project" || FAILED=$((FAILED + 1))
    LAST_ID="$id"
done <<< "$PENDING"

# Le curseur avance même en cas d'échec : un projet cassé ne doit pas bloquer
# indéfiniment les déploiements suivants — même logique que le webhook, qui ne
# rejoue jamais un event_type deploy_triggered plus ancien après un échec.
echo "$LAST_ID" > "$STATE_FILE"

[[ $FAILED -gt 0 ]] && exit 1
exit 0
