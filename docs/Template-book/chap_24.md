# GitSky Studio : Direction Artistique de Flotte

## Introduction

L'industrialisation d'une flotte crée une tension frontale : un même template qui porte 100 projets pousse vers l'**homogénéité visuelle**. Or 100 landings identiques sont un poison — non seulement la conversion s'effondre, mais surtout la mesure est biaisée : si un design générique plombe *toutes* les landings, on ne teste plus la demande d'une idée, on teste notre skin.

Le levier `branding` du générateur (Chap 17) ne résout pas ce problème : couleur, police et logo restent du *theming*. Deux landings token-personnalisées demeurent visiblement sœurs — même squelette, mêmes sections, même rythme.

Le **GitSky Studio** apporte la réponse : un service partagé d'agents IA qui, à partir du signal d'une idée, **conçoit la direction artistique, rédige le contenu, produit les médias et assemble** une vitrine distincte, aux standards GitSky. Ce n'est pas un module de plus greffé sur le template — c'est le framework agentic (Chap 15) **retourné vers l'intérieur** : GitSky applique à sa propre fabrique la technologie qu'il vend à ses projets.

## Le Châssis et la Vitrine

Le Studio n'a de sens que si l'on scinde d'abord chaque projet en deux couches à cycles de vie opposés :

| | Châssis (partagé) | Vitrine (propre au projet) |
|---|---|---|
| Contenu | backend, auth, sécurité, deps, build, i18n runtime | landing : layout, sections, copy, médias, esthétique |
| Propriété | template | projet |
| `copier update` | propage les correctifs | n'y touche **jamais** |
| Liberté artistique | nulle (c'est le moteur) | totale |

C'est cette frontière qui réconcilie industrialisation et différenciation : on industrialise le moteur, on libère la carrosserie. Le diff à trois voies de Copier (Chap 17) respecte cette frontière dès lors qu'elle est **déclarée explicitement** — la vitrine est une zone `project-owned`, exclue de la propagation.

> **Écart assumé** — la frontière s'est redessinée en cours de route : la vitrine est aujourd'hui rendue, pour tous les projets sans distinction, par les mêmes composants React que le reste du frontend (`frontend/src/pages/Landing.tsx` et `frontend/src/components/blocks/**`), plutôt que par un gabarit HTML Jinja dédié initialement envisagé pour les vitrines les plus simples. Ce code de rendu est donc redevenu **châssis** (`copier update` le propage normalement) — seule la *donnée* produite par le Studio (`landing-manifest.json`, skin/blocks/hero_image) reste `project-owned` et gelée par `_skip_if_exists`. La frontière entre les deux couches n'a pas disparu ; elle est descendue d'un cran, du fichier entier jusqu'à son seul contenu. Décision produit (Chap 25) : cohérence du stack et réutilisation du code sur l'ensemble de la flotte, au prix du rendu 100 % client-side (pas de prerendering) — un compromis SEO/vitesse assumé par rapport au HTML statique d'origine.

> **Écart assumé (round layout)** — troisième catégorie, ni châssis pur ni vitrine gelée : `frontend/src/components/layout/{Navbar,Footer}.tsx` sont générés avec des valeurs par défaut minimales puis **destinés à être personnalisés en local** par le développeur (avec l'IA de son choix) une fois le projet cloné — le cycle de vie que documente `AGENTS.md`/`CLAUDE.md` (généré à la racine de chaque projet, non conditionné aux modules actifs comme l'est `MODULES.md`). Ce ne sont pas des fichiers `_skip_if_exists` : un `copier update` continue de les fusionner à 3 voies comme le reste du châssis — diverger dessus est le comportement *attendu*, pas une exception à documenter au cas par cas.
>
> Autre changement du même round : la racine `/` affiche **toujours** la landing, quels que soient les modules actifs sur le projet — y compris pour le fleet dashboard lui-même. Avant, `App.tsx` redirigeait `/` vers `/learn` dès qu'un module au-delà de `auth` était actif ; activer `MODULE_ADMIN` sur un projet faisait ainsi disparaître sa landing, un vrai bug de prod découvert sur politique-ia. `App.tsx` déclare désormais deux groupes de routes indépendants (`/` → `Landing`, `/*` → le reste de l'app) plutôt qu'un branchement conditionnel sur les modules.

> **Écart assumé (round theming)** — retour d'expérience d'un développeur ayant réellement suivi le cycle de vie décrit ci-dessus (cloner, personnaliser avec une IA, `AGENTS.md`) : le round layout n'avait branché `Navbar`/`Footer` que sur `Landing.tsx` — `AppShell` (Login/Apprendre/Admin) gardait sa propre nav Tailwind brute, sans marque, sans `landing.css`. Une personnalisation de la landing ne se voyait donc nulle part ailleurs. `AppShell` réutilise désormais le même `Navbar`/`Footer` (autonomes : un seul `GET /health` fournit `project` et `modules`, plus besoin de props). Seule la règle de fond (`color`/`background`/`line-height`) est partagée entre `.landing` et le nouveau `.site-shell` — les règles plus spécifiques (titres, sections, badges) restent propres à la landing ; le contenu routé garde ses styles Tailwind. L'intérieur d'Admin (`admin-theme.css`, tokens `--admin-*`) reste **délibérément** neutre — `.admin-shell` pose son propre fond opaque par-dessus `.site-shell`, décision produit assumée (beaucoup de back-offices restent volontairement neutres plutôt que brandés), pas une incohérence à corriger.
>
> Même round : `frontend/src/branding.local.css`, importé après `theme.css.jinja` dans `index.css`. `theme.css` reste généré depuis le branding du Studio (`copier update` le régénère) — mais aucun fichier de config de branding n'était éditable localement une fois le projet cloné et développé indépendamment du Studio qui l'a créé. `branding.local.css` comble ce trou avec le même patron que `.env.local` (Chap 23) et `Navbar.tsx`/`Footer.tsx` (round layout) : généré vide, jamais re-templaté, une redéfinition de `--color-primary` y gagne automatiquement (dernière déclaration de la custom property sur `:root`).

> **Écart assumé (round directions artistiques, décembre 2026)** — le problème posé en introduction (cent landings sœurs) reçoit une première réponse, mais **pas celle du pipeline d'agents** décrit plus bas. Au lieu d'un directeur artistique IA qui conçoit une vitrine par idée, le châssis embarque un **catalogue de styles curés** : `orbital` (encre, crème et cuivre, architecture modulaire en 3D), `prisme` (ruban de lumière en 3D, bleu nuit, violet, cyan), `folio` (affiche éditoriale, papier ivoire, vermillon), plus `legacy`, la landing par blocs historique, qui reste le **défaut**. Chaque style est une composition complète (sections, rythme, effets), pas un thème posé sur le même squelette : c'est la « variété structurelle garantie » du paradoxe de l'homogénéité IA, obtenue par la curation plutôt que par la génération.
>
> **Qui choisit.** L'opérateur, dans l'assistant de création (Chap 27) : une galerie montre chaque style, un aperçu le rend avec le nom et la description du projet, et l'opérateur peut ajuster les couleurs et polices dans les seuls emplacements que le style déclare (`catalog.json`, `customization`). Le contenu de départ vient du `starter.json` du style, personnalisé par simple substitution du nom et de la description, sans IA. Le pipeline d'agents du Studio n'est pas branché ; il reste la cible.
>
> **La frontière châssis/vitrine descend encore d'un cran, sans changer de nature.** Le code des styles (`frontend/src/design/styles/**`, le moteur de rendu, le catalogue) est **châssis** : `copier update` le propage. Les styles sont versionnés (`style@version`) : un projet reste épinglé sur la version qu'il a choisie, et une version inconnue de l'application affiche un message plutôt qu'une page cassée. La **donnée** de vitrine est `project-owned` et gelée par `_skip_if_exists` : `frontend/src/design/project.json` (style, version, effets, contenu, apparence), `frontend/src/design/project.css` (surcharges locales), `design/brief.md` et `design/decisions.md`. C'est le Creative Manifest du livre sous une forme réduite : figé à la création, jamais régénéré à la volée, et la génération reste déterministe (la question copier `design` le porte dans `.copier-answers.yml`).
>
> **Guardrails réellement en place** : à la génération, un style ou une version hors catalogue, des effets non pris en charge par le style, un contenu incomplet (titre, sections, FAQ, actions vers une ancre réelle), une couleur hors des emplacements déclarés ou hors format `#RRGGBB`, ou une police hors liste sont refusés. Le repère de contraste de la galerie ne compare que le texte principal et le fond ; les autres guardrails du tableau ci-dessous (cohérence de marque, claims légaux, licences médias) ne sont **pas** automatisés.
>
> **Effets** : `essential` (sans 3D) ou `enhanced` (scène three.js). La page d'un style et sa scène 3D sont chargées à la demande : une landing `legacy` n'embarque pas three.js.
>
> **Prolonger un style relève des agents du projet, pas du Studio** : chaque projet reçoit une skill `gitsky-design` (`.claude/skills/` et `.agents/skills/`, une seule source) qui leur impose de composer *dans* le style choisi, de modifier `project.json`/`project.css` plutôt que de recopier la landing, de n'inventer ni témoignage ni chiffre, et de consigner leurs choix dans `design/decisions.md`. C'est « cadrer, pas brider » appliqué à l'agent de développement plutôt qu'à un agent de conception.
>
> **Hors de ce round** : la boucle de feedback conversion → choix de style, la mesure de diversité inter-projets, le changement de style d'un projet existant depuis le dashboard (il passe par `copier update --data`, Chap 17), et les modes de publication (inchangés). Un nouveau fleet dashboard se génère avec le style décrit dans `src/showcase/gitsky.yaml` ; un dashboard existant n'est pas modifié.

## Le Pipeline d'Agents

Le Studio est un **service agentic pré-configuré**, déclaré dans `agent_services.yaml` (Chap 15) au même titre que les services vendus aux projets. Son métier : concevoir des landings GitSky. Un brief de marque circule entre agents spécialisés, chacun produisant un artefact contractuel :

| Agent | Entrée | Sortie |
|---|---|---|
| **Directeur artistique** | signal harvest (thread source, audience, verticale) | brief de marque : palette, duo typographique, ton, registre visuel, choix de skin |
| **Rédacteur** | brief + verbatim de la source | copy par section, dans la langue exacte de l'audience |
| **Média** | brief + copy | prompts → hero, illustrations, éventuellement vidéo, déclinés du brief |
| **Assembleur** | brief + copy + médias + catalogue de blocs | arrangement de la landing → Creative Manifest |
| **QA / Guardrails** | l'ensemble | vérifie les standards GitSky (voir plus bas) |

Le directeur artistique tient le brief comme **contexte partagé** (l'orchestrator et le memory system du Chap 15). Le modèle sous-jacent est **multimodal** : l'agent *voit* ses propres sorties pour les juger et itérer.

Le principe verbatim du harvest (Chap 20) s'étend ici au **design verbatim** : matcher les codes esthétiques de l'audience-source. Une landing pour développeurs issus de Reddit, pour créateurs issus de TikTok, ou pour acheteurs B2B issus de LinkedIn n'obéissent pas aux mêmes codes visuels.

## Le Creative Manifest : Geler la Sortie de l'IA

Un principe non négociable structure toute l'intégration : **l'IA est non-déterministe, mais GitSky exige la reproductibilité.** Un `config.yaml` doit toujours regénérer le même projet — c'est ce qui permet de le recréer à l'identique en cas de restauration après incident, ou de reconstitution manuelle après un archivage (Chap 20).

La règle est donc :

> Le Studio tourne **une seule fois**, à la création. Sa sortie — le **Creative Manifest** — est **persistée et versionnée**, jamais re-générée à la volée. Le générateur reste 100 % déterministe : il consomme le manifest figé.

```yaml
# startup-factory-configs/manifests/pain-scraper.yaml — extrait
manifest_version: 3
brief:
  skin: editorial-serif
  palette: { primary: "#1A1A1A", accent: "#C8452D" }
  type_pairing: { display: "Fraunces", body: "Inter" }
  tone: "direct, technique, sans bullshit"
blocks:
  - hero: { headline: "...", media: assets/pain-scraper/hero-3.webp }
  - pain_points: { items: [...] }
  - email_capture: { cta: "Rejoindre la beta" }
media:
  - id: hero-3
    prompt: "..."
    license: generated-owned
```

Autrement dit : **l'agent enrichit le `config.yaml`, il ne remplace pas la génération.** Le manifest *est* la section `branding` + `landing` du config, en version augmentée. Les médias vivent dans le media store partagé de la flotte.

## Le Modèle de Publication

La question « GitSky déploie-t-il automatiquement, ou faut-il un humain avant publication ? » appelle une réponse de principe :

> On barre l'étape **irréversible** (rendre public, indexer, dépenser en acquisition), jamais l'étape de **génération**. Générer est gratuit et réversible ; publier un domaine dédié avec du SEO acquis et des utilisateurs payants ne l'est pas.

C'est le même principe de gradation du risque, appliqué à la publication : cheap à tester, délibéré à engager. Elle donne trois modes indexés sur le **blast radius**, pas un choix binaire — et le curseur, ici, n'est plus un tier de projet mais la nature du domaine visé (sous-domaine de flotte, éphémère et jetable, versus domaine dédié, engageant et coûteux à défaire) :

| Mode | Quand | Rôle de l'humain |
|---|---|---|
| **Auto-publish guardrailé** | sous-domaine de flotte (`*.mystudio.com`), si les guardrails passent | *on-the-loop* : surveille le dashboard, hors du chemin critique |
| **Preview-first** (défaut sain) | déploiement auto sur `x.preview.mystudio.com` (noindex), live sur un clic | *on-the-loop* |
| **HITL bloquant** | domaine dédié (custom domain), campagne payante | *in-the-loop* : approbation obligatoire |

Trois convictions sous-tendent ce modèle :

**Ne pas réintroduire le goulot que la fabrique a supprimé.** 100 landings × approbation manuelle, et l'opérateur *redevient* le bottleneck que GitSky existe pour éliminer. Sur un sous-domaine de flotte, l'humain doit être *on* the loop, pas *in* it.

**Remplacer « human-in-the-loop » par « guardrails-in-the-loop ».** Le gate par défaut est *machine*. L'humain n'intervient que sur échec de guardrail ou fort blast radius (domaine dédié). C'est « cadrer, pas brider » — la philosophie du module security (Chap 14) transposée au design.

**L'autonomie se gagne (ratchet de confiance).** Tant que le Studio n'a pas fait ses preuves, davantage de gates humains. Quand ses guardrails affichent un track record — conversion mesurée et zéro incident de marque, visibles au fleet dashboard — on desserre. Comme un déploiement canari, l'autonomie progresse par degrés de confiance.

## Itération : des Diffs sur le Manifest

Lorsque l'opérateur veut retoucher — « change cette couleur », « réécris cette section », « remplace ce hero » — ces modifications sont des **diffs sur le Creative Manifest**, pas des régénérations.

- Le manifest est la source de vérité, **versionné et réversible comme du code**.
- Édition humaine directe et instruction en langage naturel à l'IA atterrissent toutes deux comme une **nouvelle version de manifest**.
- Le fleet dashboard affiche l'historique de design d'un projet ; un rollback est un simple retour de version.
- La **régénération complète** reste possible, mais c'est l'option nucléaire : explicite, jamais implicite.

Règle de propriété des pixels, pour éviter que l'IA écrase le travail humain :

| Zone | Statut |
|---|---|
| Piloté par le manifest | regénérable — l'IA peut y repasser |
| Échappatoire full-custom (code à la main) | gelée — jamais regénérée |

Un projet qui a fait ses preuves et mérite du sur-mesure bascule sa vitrine dans la zone échappatoire, définitivement protégée de toute régénération.

## Les Guardrails : Cadrer, pas Brider

Le cadre est ce qui permet de lâcher l'IA sans qu'elle casse la qualité. L'agent ne peint pas des pixels libres — il **compose dans un système de design borné** (tokens + catalogue de blocs + skins curés). La contrainte garantit *à la fois* qualité et diversité ; la liberté totale produit de la bouillie moyenne.

L'agent QA valide avant tout déploiement :

| Guardrail | Vérifie |
|---|---|
| Accessibilité | contraste WCAG, tailles, alternatives textuelles des médias |
| Cohérence de marque | respect du brief (palette, typo, ton) |
| Claims légaux | absence d'allégations factuelles non étayées sur la landing |
| Licences médias | droits clairs sur chaque asset (généré-possédé ou licencié) |

### Le Paradoxe de l'Homogénéité IA

Un piège à concevoir *contre* : en résolvant « toutes pareilles à cause du template », on risque « toutes pareilles à cause de l'IA » — le même *AI look* sur 100 landings. L'antidote est double : composer dans des skins curés (variété structurelle garantie) et surveiller la diversité inter-projets comme une métrique de flotte à part entière.

## La Boucle de Feedback : la Vraie Douve

Le fleet dashboard mesure déjà la conversion de chaque landing (Chap 19). Le Studio referme la boucle : **quelles directions artistiques convertissent** est réinjecté dans le scoring du directeur artistique.

Le Studio s'améliore alors *parce qu'il est câblé à un portefeuille de données de conversion réelles* — un avantage qu'aucun outil de design générique isolé ne possède. La génération elle-même n'est pas la douve ; la boucle d'apprentissage sur données de flotte l'est.

## Anti-Patterns à Éviter

- **Régénérer à la volée à chaque déploiement.** Casse la reproductibilité : un `config.yaml` ne redonnerait plus jamais le même projet, y compris pour une reconstitution après archivage (Chap 20). Le manifest se fige.
- **Exiger une approbation humaine pour chaque publication sur sous-domaine de flotte.** Réintroduit le goulot d'étranglement opérateur.
- **Lâcher l'IA sans design system.** Produit une homogénéité IA, pire que l'homogénéité template car plus difficile à diagnostiquer.
- **Éditer les fichiers générés sans passer par le manifest.** La prochaine régénération écrase le travail — sauf dans la zone échappatoire déclarée.

---

*Le Studio donne à la flotte sa direction artistique à l'échelle. Il clôt la boucle industrielle : la même architecture agentic sert les produits et la fabrique qui les engendre. La partie suivante revient à la production et à la maintenance de cet ensemble en conditions réelles.*
