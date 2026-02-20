# Plan Admin

Admin personnel et local pour monitorer et valider l'output du layer data.

## Stack

- Framework: TanStack Start (TanStack Router)
- UI: React + Tailwind CSS
- Data access: SQLite en lecture directe côté serveur
- Source de vérité: `memes.sqlite`

## Objectif MVP

Créer une app simple, rapide, sans auth complexe, avec 2 écrans:
- `/memes-list`
- `/meme/{id}`

## Routes

### `/memes-list`

Rôle:
- lister les memes paginés
- filtrer vite
- ouvrir la page détail

Contenu minimum:
- table/card list: `image_id`, thumbnail, tags principaux, `has_text`, `review flags`
- filtres:
  - recherche texte (file_path/tags)
  - `has_text` (oui/non)
  - `has_face` (oui/non)
  - `needs_review` (oui/non)
  - tag exact
- pagination serveur (`limit` + `offset`)
- tri: `id desc` par défaut

### `/meme/{id}`

Rôle:
- inspecter un meme en profondeur
- préparer la future QA manuelle

Contenu minimum:
- image raw et/ou processed
- OCR text + `ocr.blocks` (overlay boxes)
- `safe_zones_auto` (overlay zones dédiées écriture)
- tags + scores
- qa_flags
- metadata dimensions:
  - `raw_width`, `raw_height`
  - `processed_width`, `processed_height`
  - `scale_x`, `scale_y`

## Data contract côté app

Le front lit ces champs du dataset SQLite:
- image: `id`, `file_path`, `sha256`, dimensions raw/processed
- OCR: `text`, `avg_confidence`, `blocks_json`
- tags: `tag`, `score`
- flags: `flag`, `severity`, `reason`
- safe zones: `safe_zones_auto` (déjà dans `dataset.jsonl`, dérivable depuis SQLite)

## Endpoints serveur à prévoir (dans TanStack Start)

- `GET /api/memes`
  - query: `q`, `hasText`, `needsReview`, `tag`, `limit`, `offset`
- `GET /api/memes/:id`
  - détail complet + JSON parsé (`ocr.blocks`, `safe_zones_auto`)

Note:
- garder SQL côté serveur uniquement (jamais en client)

## "Autre chose à prévoir" (important)

1. Format image pour l'UI
- Servir `data/processed` dans la liste (perf)
- Garder `data/raw` pour inspection haute qualité si nécessaire

2. Conversion coordonnées
- Toujours afficher overlays dans le repère raw
- Si rendu sur image processed, appliquer `scale_x` / `scale_y`

3. Perf liste
- thumbnails lazy-loaded
- pagination obligatoire
- index SQL sur colonnes filtrées (tags, flags, has_text)

4. Qualité UX review
- bouton "next/prev" dans `/meme/{id}`
- raccourcis clavier (optionnel mais utile)

5. Préparer la phase 2 sans la coder maintenant
- prévoir structure pour futur mode édition manuelle:
  - `source=manual`
  - `is_accepted`
  - `review_note`

## Plan d'implémentation

### Sprint A (MVP lecture)
- scaffold TanStack Start + Tailwind
- route `/memes-list`
- route `/meme/{id}`
- endpoints read-only

### Sprint B (inspection avancée)
- overlays OCR + safe zones
- filtres avancés + pagination stable
- stats simples en header (count total, count review)

### Sprint C (pré-QA)
- navigation review-first (`needs_manual_review`)
- préparation API write (sans activer édition si non nécessaire)

## Définition de done MVP

- les 2 routes fonctionnent
- pagination + filtres utiles sur dataset complet
- détail meme montre OCR/tags/flags/safe_zones correctement
- UI reste fluide sur 2k+ images
