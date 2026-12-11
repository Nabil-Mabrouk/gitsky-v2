# L'Assistant de Création

## Introduction

Les deux chapitres précédents ont posé les briques séparément : le catalogue de modules (Chap 2), le générateur Copier (Chap 17), l'enregistrement fleet (Chap 19), l'intégration GitHub (Chap 26). Ce chapitre les assemble derrière un seul geste opérateur : nom du projet, modules à activer, domaine, et un choix GitHub (créer un dépôt, en lier un existant, ou rien pour l'instant) → un projet généré sur disque, enregistré dans la flotte, avec son dépôt lié et son premier push tenté automatiquement.

> Ce chapitre documente un état en construction (Phase 6, incrément wizard). L'orchestration backend (génération, enregistrement, dépôt, premier push, bootstrap du premier déploiement) est réelle et testée ; ce qui reste manuel ou simplifié est listé en fin de chapitre, pas caché.

## Ce qui Fonctionne Aujourd'hui

### `POST /api/fleet/projects`

Un seul endpoint orchestre tout, dans un ordre délibéré :

1. **Validation.** Le nom doit être un slug DNS-safe (minuscules, chiffres, tirets — il devient un nom de répertoire, un identifiant PostgreSQL et un sous-domaine). `github_mode=link` exige `github_repo`. Invalide → `400`, avant toute autre étape.
2. **Génération.** `generator_client.generate_project` invoque `copier.run_copy` réellement (pas `skip_tasks=True` comme dans les tests du générateur) : le projet est matérialisé sous `PROJECTS_DIR/<nom>`, et les `_tasks` de `copier.yml` s'exécutent pour de vrai — `git init`, `git add`, un premier commit (Chap 17). C'est la seule étape **sans filet** : si le générateur n'est pas accessible (`GITSKY_GENERATOR_PATH` absent ou invalide), la requête échoue en `503` et **rien n'est enregistré** — pas de projet fantôme dans la flotte.
3. **Enregistrement.** Une fois généré, le projet est inséré dans `fleet_projects` et journalise `born` (même geste que `/projects/register`, Chap 19) — le domaine par défaut est `<nom>.mystudio.com` si aucun n'est fourni (Chap 1).
4. **GitHub (optionnel).** Selon `github_mode` : `create` appelle `github_client.create_repo` (Chap 26) ; `link` utilise le `github_repo` fourni tel quel. Dans les deux cas, le webhook push est tenté (`_install_webhook`, la même fonction que les endpoints `create-repo`/`link-repo` de la fiche projet).
5. **Premier push.** Si un dépôt a été créé ou lié, `git_client.push_initial_commit` ajoute le remote et pousse le commit initial du projet généré.
6. **Bootstrap du premier déploiement.** Si le push a réussi mais que le webhook n'a **pas** pu être installé, rien d'autre ne déclenchera jamais de redeploy pour ce projet — le endpoint journalise lui-même un `deploy_triggered` pour que `deploy-on-push.sh` (Chap 26) le trouve au prochain passage. Si le webhook **est** installé, GitHub notifiera de lui-même à la prochaine livraison : pas de double déclenchement.

**À partir de l'étape 3, plus rien n'est fatal.** Un échec de création de dépôt, d'installation de webhook, ou de premier push ne fait jamais échouer la requête (toujours `201`) — il est journalisé sous forme de message dans `warnings`, et l'opérateur peut reprendre la main depuis la fiche projet (les endpoints `create-repo`/`link-repo` de Chap 26 restent utilisables après coup). Un projet généré et enregistré sans dépôt lié est un résultat utile, jamais une raison de tout annuler.

### `GET /api/fleet/module-catalog`

Renvoie le catalogue plat (Chap 2), clés courtes sans le préfixe `module_` — c'est ce que le formulaire affiche en cases à cocher. `auth` n'y figure pas : il est core, jamais un choix.

### L'Écran du Wizard

Un seul écran (`/admin/fleet/new`, accessible depuis le bouton « + Nouveau projet » de la grille, Chap 19), pas une suite d'étapes avec barre de progression : nom, cases à cocher pour les modules, domaine optionnel, et un choix GitHub (radio : aucun / créer / lier, avec le champ `owner/repo` qui n'apparaît que pour le lien). À la soumission, un résumé affiche ce qui a réellement été fait — projet généré, dépôt lié, webhook installé ou non, push réussi ou non, premier déploiement déclenché ou non — et les avertissements le cas échéant, jamais un faux « tout est vert » silencieux.

> **Écart assumé (décembre 2026) — choix du style.** L'écran du wizard comporte désormais une étape « style » : une galerie des directions artistiques du catalogue (Chap 24, round directions artistiques), un aperçu rendu avec le nom et la description du projet, et l'ajustement des couleurs et polices permises par le style. Deux routes admin la servent : `GET /api/fleet/design-catalog` (le catalogue du **générateur installé**, jamais une liste recopiée dans l'interface) et `POST /api/fleet/design-preview` (le même assemblage que la création réelle, sans effet de bord). `POST /api/fleet/projects` accepte un champ `design` (style, version, effets, description, apparence) ; sans lui, le projet reçoit le style `legacy`, comme avant.

## Configuration

| Variable | Rôle | Défaut |
|---|---|---|
| `GITSKY_GENERATOR_PATH` | Chemin vers le dossier du générateur (contient `copier.yml`) | absent — la création de projet échoue en `503` sans lui |
| `GITSKY_MONOREPO_GITDIR` | Chemin vers le `.git` du monorepo parent (voir note ci-dessous) | `/opt/gitsky/gitsky-v2/.git` |
| `PROJECTS_DIR` | Racine où les projets sont générés (même variable que `deploy-on-push.sh`, Chap 26) | `/opt/gitsky/projects` |
| `FLEET_SUBDOMAIN_SUFFIX` | Suffixe attribué à un projet créé sans domaine explicite dans le wizard, et utilisé par `publish.evaluate_promotion` (Chap 24) pour reconnaître un sous-domaine jetable de la flotte | `.mystudio.com` — **l'exemple du livre, pas un domaine réel.** Ne JAMAIS déployer sans le surcharger sur son propre domaine wildcard (ex. `.0-hitl.com`) : sinon tout projet créé sans domaine explicite reçoit un sous-domaine d'un domaine qui n'existe pas — génération et enregistrement réussissent, mais Traefik ne peut obtenir aucun certificat ACME pour lui (bug de prod réel, corrigé le 27/08 : ce défaut était codé en dur dans `publish.py`, pas configurable du tout avant cette date) |

> **Écart au livre (round sécurisation, Chap 23)** : `FLEET_SUBDOMAIN_SUFFIX`,
> `FLEET_GITHUB_TOKEN`/`FLEET_GITHUB_WEBHOOK_SECRET`/`FLEET_REGISTER_TOKEN`/
> `COLLECTOR_STATS_TOKEN`/`SMTP_*` (Chap 26/9) vont désormais dans
> **`.env.local`**, pas `.env` — un fichier jamais généré depuis un `.jinja`,
> donc structurellement à l'abri d'un `copier update` (contrairement à
> `.env`, qui a déjà perdu ces mêmes valeurs une fois sans cause précisément
> identifiée). `docker-compose.yml` charge `.env.local` en plus de `.env`
> pour le service `backend` (`env_file:`, `required: false` — absent pour
> tout projet sans credential opérateur). Le gabarit `.env.local.example`
> généré pour un projet `fleet` liste déjà ces clés.
>
> `GITSKY_GENERATOR_PATH`/`GITSKY_MONOREPO_GITDIR`/`PROJECTS_DIR`, eux,
> **restent dans `.env`** — `docker-compose.yml` les consomme via
> `${VAR:-défaut}` pour ses montages (juste au-dessus), et Compose ne lit QUE
> `.env` pour cette substitution au moment où il parse le fichier, jamais
> `.env.local` : les y déplacer les rendrait invisibles à Compose lui-même,
> pas seulement à l'app.

Poser ces deux variables dans le `.env` du fleet dashboard ne suffit pas : ce
sont des chemins **hôte**, et le backend tourne dans un conteneur avec son
propre filesystem isolé. `docker-compose.yml` (généré, module `fleet`
uniquement) monte donc les deux chemins dans le conteneur `backend`, hôte ==
conteneur (même principe que `SHARED_SERVICES_NETWORK` ci-dessus) :
`GITSKY_GENERATOR_PATH`/`PROJECTS_DIR` lus depuis l'intérieur du conteneur
restent valides, sans traduction. Le générateur est monté en lecture seule ;
`PROJECTS_DIR` en lecture-écriture — c'est là que chaque génération écrit. Le
répertoire hôte doit être accessible en écriture par l'utilisateur du
conteneur (`appuser`, jamais root — Chap 21) ; un `docker compose up`
sans erreur mais une création qui échoue silencieusement sur une permission
refusée est le symptôme d'un montage dont le propriétaire hôte ne correspond
pas.

**`GITSKY_MONOREPO_GITDIR` — bug de prod réel, trouvé en essayant de mettre à
jour un projet créé par le wizard.** `src/generator` est un sous-module git :
son `.git` n'est pas un vrai dépôt, juste un pointeur (`gitdir: ../../.git/
modules/src/generator`) vers le dépôt réel dans le `.git` du monorepo parent.
Sans monter *aussi* ce chemin, `copier.run_copy` exécuté dans le conteneur ne
peut jamais résoudre le commit du template — **aucune erreur visible** : la
génération réussit normalement, seul `_commit` manque silencieusement dans
`.copier-answers.yml`, ce qui rend le projet définitivement incapable de
recevoir un `copier update` par la suite. Un projet généré en dehors du
wizard (`copier copy` sur l'hôte, Chap 17) n'est jamais concerné : le
`.git` s'y résout normalement, sans traverser de montage.

**Trois personnalisations manquent volontairement de l'image de base et
doivent être ajoutées à celle du fleet dashboard, pas au template :**

- **Le paquet `copier`** (et `copier-template-extensions` — le générateur
  déclare `ModuleResolver` comme extension Jinja dans `copier.yml`, Chap 17 :
  sans ce paquet, `copier.run_copy` ne peut pas charger le loader
  d'extensions, même avec `copier` seul installé), par le même raisonnement
  que le SDK Stripe (Chap 16) : une dépendance propre au module `fleet`, pas
  à tout projet généré — l'ajouter inconditionnellement gonflerait l'image de
  chaque projet pour une capacité que seul le fleet dashboard utilise.
  L'import est paresseux (`import copier` à l'intérieur de la fonction, pas
  en tête de module) : un projet qui n'active pas `module_fleet` ne charge
  jamais ce code, et un fleet dashboard sans `copier` installé démarre quand
  même — la création de projet échoue seulement au moment où elle est
  tentée, pas au démarrage du process.
- **Le binaire `git`**, absent de l'image `python:3.12-slim` (Chap 21). Les
  `_tasks` de `copier.yml` l'invoquent en subprocess (`git init`, `git add`,
  `git commit`, Chap 17) lors de toute génération — **sans filet** : à la
  différence du premier push (`git_client.push_initial_commit`, best-effort,
  §Ce qui Fonctionne Aujourd'hui), un `git` absent fait échouer la génération
  elle-même. Même raisonnement que `copier` : ajouté au `Dockerfile` du fleet
  dashboard, pas au `Dockerfile` du template (une capacité que seul le fleet
  dashboard utilise).
- **`git config --global --add safe.directory "*"`, exécuté en `RUN` juste
  après `USER appuser`.** Bug de prod réel, trouvé en creusant pourquoi
  `_commit` restait absent même une fois `GITSKY_MONOREPO_GITDIR` monté
  (ci-dessus) : les dépôts montés depuis l'hôte appartiennent à `root`, mais
  `copier.run_copy` tourne comme `appuser` (Chap 21) — UID différent, donc
  git refuse toute opération dessus (« detected dubious ownership »).
  Symptôme identique au précédent : **aucune erreur visible**, juste
  `_commit` qui ne se résout jamais. Doit s'exécuter APRÈS `USER appuser`
  (`git config --global` écrit dans le `$HOME` de l'utilisateur qui l'appelle)
  — une capacité utile seulement là où `git` tourne contre un dépôt monté
  depuis l'hôte, donc encore une fois propre au fleet dashboard.

Ces trois personnalisations (deux paquets, une ligne de config git) vivent
dans les fichiers du projet fleet-dashboard lui-même (`requirements.txt`,
`Dockerfile`) — comme la vitrine art-dirigée (Chap 24), elles survivent à un
`copier update` tant qu'elles ne recouvrent pas une ligne que le template
modifie de son côté.

## Ce qui Manque Encore

1. **Pas de flux de progression (SSE/polling).** L'endpoint est synchrone : la requête HTTP reste ouverte le temps de la génération + de l'enregistrement + du dépôt + du push. Pour le template actuel (quelques dizaines de fichiers), ça reste de l'ordre de la seconde ; un template qui grossirait significativement, ou une génération sur un disque lent, justifierait de repasser ce flux en asynchrone avec suivi de progression (Chap 27, roadmap originale) — pas fait tant que le besoin ne s'est pas fait sentir.
2. **La provision de base de données réelle reste simulée.** `provision_db.py` (une des `_tasks` du générateur, Chap 17) ne crée une base que si `POSTGRES_CONTAINER` est configuré dans l'environnement du process qui génère — sinon il l'ignore proprement. Le wizard ne configure pas cette variable à la place de l'opérateur.
3. **Pas de vérification DNS.** Le domaine fourni (ou le sous-domaine par défaut) n'est jamais vérifié disponible ni câblé automatiquement côté Traefik — cette étape reste, comme avant ce chapitre, une action d'infra séparée.
4. **La migration GitHub App reste ouverte** (Chap 26) : le wizard hérite de la même authentification par jeton d'accès personnel que `create-repo`/`link-repo`.

## Checklist du Chapitre

- [ ] `GITSKY_GENERATOR_PATH`, `GITSKY_MONOREPO_GITDIR` et `PROJECTS_DIR` sont configurés sur le fleet dashboard en production, ET montés dans le conteneur `backend` (`docker-compose.yml`, pas seulement `.env`) — sans `GITSKY_MONOREPO_GITDIR`, un projet créé par le wizard perd silencieusement sa capacité à recevoir `copier update`
- [ ] `FLEET_SUBDOMAIN_SUFFIX` est surchargé sur le vrai domaine wildcard du déploiement (jamais laissé à `.mystudio.com`)
- [ ] Le répertoire hôte de `PROJECTS_DIR` est accessible en écriture par l'utilisateur `appuser` du conteneur
- [ ] Les paquets `copier` et `copier-template-extensions` sont installés dans l'image du fleet dashboard (absents du `requirements.txt` de base, par design)
- [ ] Le binaire `git` est installé dans le `Dockerfile` du fleet dashboard (absent de l'image `python:3.12-slim` de base, par design)
- [ ] `git config --global --add safe.directory "*"` est exécuté APRÈS `USER appuser` dans le `Dockerfile` du fleet dashboard — sinon `_commit` ne se résout jamais pour un projet créé par le wizard, sans aucune erreur visible
- [ ] Je sais lire un résultat de création : `generated`/`github_repo`/`webhook_installed`/`pushed`/`deploy_triggered` et la liste `warnings`
- [ ] Je sais qu'un warning n'est jamais une raison de relancer toute la création — les endpoints `create-repo`/`link-repo` (Chap 26) reprennent la main sur un projet déjà généré
- [ ] Je sais que la provision de base réelle et le câblage DNS restent hors périmètre de ce wizard

---

*Ce chapitre clôt la partie industrialisation : de l'idée d'un nouveau projet à son premier déploiement, en un seul geste opérateur, avec les limites de cette version assumées plutôt que cachées. Le prochain chantier ouvert — la refonte visuelle du dashboard (Phase F) — n'a pas sa place ici tant que le code ne la fait pas.*
