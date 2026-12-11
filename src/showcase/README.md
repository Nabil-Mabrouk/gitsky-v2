# Premier jalon — Orbital

Deux projets issus du même générateur et du même style : une vitrine GitSky et
Orbit, concept fictif d'espace de recherche. Les différences sont dans les deux
configurations YAML, pas dans les composants. La vitrine est un livrable local ;
elle ne remplace pas automatiquement un fleet-dashboard déjà en production.
Le bootstrap d'une **nouvelle** flotte utilise cette configuration GitSky avec
les modules admin/fleet et le domaine de l'opérateur. Un dashboard existant n'est
pas modifié par ce jalon.

## Générer et lancer

Depuis la racine du dépôt, avec les dépendances Python du générateur installées :

```powershell
python src/showcase/generate.py --project gitsky
python src/showcase/generate.py --project orbit
```

Le script prend les sources locales non ignorées, y compris les changements non
committés. Il refuse d'écraser une destination existante ; utiliser `--out` avec un
nouveau dossier pour une seconde génération. Les sorties locales `src/generated/`
sont ignorées par Git. Les tâches d'infrastructure sont désactivées, mais le
châssis complet, Docker et les skills sont présents.

Dans un terminal par projet :

```powershell
cd src/generated/gitsky/frontend
npm install
node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5173
```

```powershell
cd src/generated/orbit/frontend
npm install
node node_modules/vite/bin/vite.js --host 127.0.0.1 --port 5174
```

Les landings sont autonomes sans API. Les autres routes du châssis nécessitent
le backend ; voir le README du projet généré pour Docker.

## Personnaliser

- Sélection et contenu : `frontend/src/design/project.json`.
- Surcharges CSS : `frontend/src/design/project.css`.
- Brief et décisions : `design/brief.md`, `design/decisions.md`.
- Skill : `.agents/skills/gitsky-design/SKILL.md`, avec entrée Claude dans `.claude/skills/`.
- Guide du style et ajout d'un nouveau style : `design/styles/orbital.md`.

Ces quatre fichiers propres au projet sont protégés par `_skip_if_exists`.
Le catalogue propose `legacy` (rendu historique), `orbital@1`, `folio@1` et
`prisme@1`. Folio est un cahier éditorial ivoire/vermillon sans 3D ; Prisme
présente un ruban lumineux violet/cyan sur bleu nuit. Chaque style dispose
de son starter, de sa vignette et de son guide dans `design/styles/`.
`effects: essential` empêche le chargement de Three.js ; `enhanced` active le
chargement à l'entrée dans la zone visible. Les anciens projets restent legacy.
Le formulaire `/admin/fleet/new` propose maintenant une galerie Orbital/Folio/Prisme/Classique,
un aperçu réel sur ordinateur ou mobile et le choix des effets statiques ou 3D.
Le nom et la description sont repris dans l'aperçu puis dans le projet généré.
Explorer ou fermer un aperçu ne modifie pas le choix ; le bouton Choisir le confirme.
Le branchement Studio reste un lot ultérieur.

Le backend de flotte doit disposer de `GITSKY_GENERATOR_PATH`, pointant vers le
générateur contenant ce catalogue. Les endpoints catalogue et aperçu sont réservés
aux administrateurs. L'aperçu ne génère aucun fichier, ne soumet pas les formulaires
de la landing et ne charge pas le suivi Umami.

Pour une flotte, utiliser le générateur versionné normal avec `design` dans la
configuration. Les exports de cette démo sont des snapshots de travail sans
historique Copier versionné : leur première mise à jour de flotte nécessite un
réamorçage depuis une version publiée du template, pas un `copier update` aveugle.

La scène utilise les API documentées de [Three.js](https://threejs.org/docs/pages/WebGLRenderer)
pour sa boucle et la libération du renderer. Elle s'arrête hors écran et en onglet
masqué ; une illustration CSS demeure en cas de réduction des animations ou de
WebGL indisponible. Les fontes distantes ont des replis système.

## Vérifications du premier jalon

- 138 tests frontend réussis sur le projet GitSky généré, dont les interactions
  Orbital, les replis et le cycle de vie du renderer.
- 23 contrôles Python ciblés réussis : génération, configuration invalide,
  transmission des skills, bootstrap et compatibilité des consignes existantes.
  Le scénario `copier update` vérifie la conservation des quatre fichiers propres
  au projet et la propagation d'un changement du moteur de style.
- TypeScript et builds de production validés sur GitSky et Orbit.
- Rendus examinés dans le navigateur sur mobile (390 px) et grand écran ;
  navigation, chapitres, expansion 3D et repli statique vérifiés. Le léger
  débordement horizontal constaté a été corrigé.

Limites conservées : le bundle principal de l'application complète dépasse
500 kB minifiés. La scène est séparée (~126 kB gzip) et chargée à la demande.
L'installation npm signale trois alertes sur les dépendances existantes
react-router/react-router-dom et ws ; leurs versions n'ont pas été modifiées
dans ce jalon. Le backend, Docker et le déploiement de production n'ont pas été
exercés pour cette refonte de landing.

## Extension de la galerie — Folio et Prisme

La skill commune dirige maintenant l'agent vers le guide du style sélectionné.
Ces guides décrivent composition, palette, points d'extension, erreurs à éviter
et vérifications propres à chaque style. Ils sont livrés dans chaque génération.
La galerie réutilise les vrais composants, et non une image agrandie.

Validation : 150 tests frontend, 13 tests Python de galerie dont la génération
complète des trois styles artistiques avec leur skill et leur guide ; TypeScript
et build de production réussis. Rendus Folio/Prisme examinés à 390 et 1440 px,
ainsi que pause/ouverture du ruban et repli statique. Le moteur Three.js est
mutualisé dans un chunk différé (~128 kB gzip) ; il n'est pas chargé pour Folio.

## Personnalisation avant création

Dans l'aperçu, le panneau Personnaliser propose la palette du style, des champs
HEX et deux sélecteurs de police (titres/texte). Les changements sont transmis
immédiatement à l'iframe, sans rechargement ni requête de génération. Réinitialiser
restaure les valeurs du style ; fermer annule les changements non confirmés.
Le bouton Choisir conserve la personnalisation pour la création.

Les choix sont stockés sous `appearance` dans le manifeste protégé du projet.
Voir `design/customization.md` livré aux agents. Les familles proposées utilisent
les polices système ; l'import d'une police personnalisée n'est pas inclus.
L'indicateur de contraste porte sur le texte principal et le fond uniquement.

Validation de ce lot : 154 tests frontend, TypeScript et build réussis ; les
contrôles Python couvrent paramètres invalides, égalité aperçu/création et
matérialisation des personnalisations. Le contrôle navigateur confirme le
changement de couleur et de familles sans recharger l'aperçu, sur desktop/mobile.

Les 25 contrôles Python passent, dont la conservation du manifeste personnalisé
après `copier update` (test relancé après un refus d'accès Git sous Windows).
La création manuelle `folio-personnalise` a écrit la palette et les polices dans
le manifeste mais l'initialisation Git locale a échoué avec Permission denied
sur `.git/objects`. Ce dossier partiel ne constitue pas un projet enregistré
avec succès dans la flotte. Aucun déploiement n'a été effectué.
