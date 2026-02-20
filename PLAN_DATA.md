# PLAN_DATA

## Objectif data
Construire un dataset memes propre, versionnable et exploitable par une app admin/API.

## État actuel

### ✅ Livré
- Pipeline CLI Python opérationnelle:
  - `scan` (ingestion + hash + metadata)
  - `analyze` (OCR + CLIP + QA flags)
  - `export` (dataset + review + vocab)
  - `stats`
- Stockage de travail SQLite (`data/db/memes.sqlite`)
- Contrat géométrique:
  - `raw_width`, `raw_height`
  - `processed_width`, `processed_height`
  - `scale_x`, `scale_y`
- Normalisation `processed/`:
  - resize max width configurable
  - compression JPEG/WEBP
- OCR multilingue configurable (`--ocr-lang`, ex: `fra+eng+spa`)
- CLIP réel (Transformers) avec options:
  - `--clip-model`, `--clip-top-k`, `--clip-score-threshold`, `--clip-labels-file`
- `safe_zones_auto` générées à partir des boîtes OCR
- Export artefacts:
  - `data/exports/dataset.jsonl`
  - `data/exports/review_candidates.jsonl`
  - `data/exports/tags_vocab.json`

### ⏳ En attente (non bloquant pour admin MVP)
- `faces.py` est encore un stub
- `rebuild_faiss.py` est placeholder
- bulles (`bubbles`) toujours en mode `unknown`

## Stats de référence (dernier état partagé)
- images: `2053`
- analyzed: `2053`
- OCR coverage: `18.8%`
- review candidates: `220`
- tags CLIP présents (`reaction_face`, `wojak`, `spongebob`, etc.)

## Prochaines étapes data (priorité)

### 1) Stabiliser taxonomie CLIP
But:
- réduire le bruit des tags
- améliorer la pertinence métier

Actions:
- définir un fichier labels custom (`--clip-labels-file`)
- relancer analyse + export + stats

Commande:
```bash
uv run --project python python/src/main.py --verbose analyze --force --ocr-lang fra+eng+spa --clip-labels-file data/cache/clip_labels.txt --clip-top-k 8 --clip-score-threshold 0.2 --log-every 10
uv run --project python python/src/main.py export
uv run --project python python/src/main.py stats
```

### 2) Ajouter détection visages (open source gratuit)
But:
- enrichir filtres `has_face`
- préparer future reconnaissance identité

Approche recommandée:
- phase 1: détection seulement (pas d'identification)
- librairie candidate: `face_recognition` (simple) ou `insightface` (plus robuste)

### 3) Améliorer KPIs qualité OCR
But:
- métriques plus lisibles pour pilotage

Action:
- ajouter dans `stats`:
  - moyenne confiance OCR sur images avec texte uniquement
  - distribution simple des confs (optionnel)

### 4) Préparer version dataset v1
But:
- figer un artefact stable pour l'app

Action:
- choisir paramètres finaux OCR/CLIP
- relancer pipeline complet
- publier version `dataset-vYYYYMMDD-HHMM`

Run final conseillé:
```bash
uv run --project python python/src/main.py scan --normalize --max-width 1024 --jpeg-quality 82 --webp-quality 80
uv run --project python python/src/main.py --verbose analyze --force --ocr-lang fra+eng+spa --clip-model openai/clip-vit-base-patch32 --clip-top-k 8 --clip-score-threshold 0.2 --log-every 10
uv run --project python python/src/main.py export
uv run --project python python/src/main.py stats
```

## Backlog data (phase 2+)
- Embeddings CLIP + index FAISS pour recherche de similarité
- Détection bulles custom (annotation + entraînement)
- Boucle de curation manuelle avancée (`source=manual`, `is_accepted`, `review_note`)

## Définition de done (data v1)
- pipeline reproductible
- exports cohérents
- tags et OCR jugés "suffisants" pour usage admin
- dataset versionné et documenté
