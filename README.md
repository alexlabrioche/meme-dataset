# meme-dataset-builder

Bootstrap local pour construire un dataset de mèmes en mode offline:

- ingestion depuis `data/raw`
- analyse automatique (OCR + CLIP + stubs faces/bulles)
- QA flags
- export dataset/review JSONL

## Structure

```text
meme-dataset-builder/
├─ data/
│  ├─ raw/
│  ├─ processed/
│  ├─ cache/
│  ├─ db/
│  │  └─ memes.sqlite
│  ├─ embeddings/
│  │  ├─ clip.faiss
│  │  └─ faces.faiss
│  └─ exports/
│     ├─ dataset.jsonl
│     ├─ review_candidates.jsonl
│     └─ tags_vocab.json
├─ python/
│  ├─ pyproject.toml
│  ├─ src/
│  │  ├─ main.py
│  │  ├─ pipeline/
│  │  │  ├─ preprocess.py
│  │  │  ├─ ocr.py
│  │  │  ├─ faces.py
│  │  │  ├─ clip_tags.py
│  │  │  ├─ bubbles.py
│  │  │  └─ analyze.py
│  │  ├─ db/
│  │  │  ├─ schema.sql
│  │  │  └─ repo.py
│  │  ├─ review/
│  │  │  └─ quality_rules.py
│  │  └─ utils/
│  │     ├─ hashing.py
│  │     └─ image_io.py
│  └─ scripts/
│     ├─ init_db.py
│     ├─ batch_analyze.py
│     ├─ rebuild_faiss.py
│     └─ export_dataset.py
└─ README.md
```

## Prérequis

- Python 3.12
- `uv`
- Tesseract (binaire système)

## Commandes resumees

Depuis la racine du repo.

Initialiser et scanner:

```bash
uv run --project python python/src/main.py init-db
uv run --project python python/src/main.py scan --normalize
```

Generer un `processed` web-friendly (max width 1024 + compression):

```bash
uv run --project python python/src/main.py scan --normalize --max-width 1024 --jpeg-quality 82 --webp-quality 80
```

Analyser (avec progression):

```bash
uv run --project python python/src/main.py --verbose analyze --force --log-every 10
```

Analyser en OCR FR+EN+ES (si tes langues Tesseract sont installees):

```bash
uv run --project python python/src/main.py --verbose analyze --force --ocr-lang fra+eng+spa --log-every 10
```

Analyser avec CLIP réel (modèle + seuil + top-k):

```bash
uv run --project python python/src/main.py --verbose analyze --force --ocr-lang fra+eng+spa --clip-model openai/clip-vit-base-patch32 --clip-top-k 8 --clip-score-threshold 0.2 --log-every 10
```

Exporter:

```bash
uv run --project python python/src/main.py export
```

Voir les stats (couverture OCR, QA flags, top tags):

```bash
uv run --project python python/src/main.py stats
uv run --project python python/src/main.py stats --as-json
```

Sanitiser les chemins (lowercase + sans espaces) dans `raw/` et `processed/`:

```bash
uv run --project python python/src/main.py sanitize-paths
```

Pipeline complete en une commande:

```bash
uv run --project python python/src/main.py all --normalize
```

## CLIP tags

- `DEFAULT_CANDIDATE_LABELS` (dans `python/src/pipeline/clip_tags.py`) est une taxonomie de départ définie manuellement.
- CLIP classe l'image uniquement parmi cette liste de labels.
- Pour personnaliser le vocabulaire sans modifier le code, passe un fichier via `--clip-labels-file` (txt: 1 label/ligne, ou JSON array).

Exemple:

```bash
uv run --project python python/src/main.py --verbose analyze --force --clip-labels-file data/cache/clip_labels.txt --clip-top-k 8 --clip-score-threshold 0.2
```

Quand relancer:

- Changement OCR/CLIP (langues, modèle, labels, seuils): `analyze --force` puis `export` puis `stats`.
- Nouvelles images seulement: `scan --normalize` puis `analyze` (sans `--force`) puis `export` puis `stats`.
- Changement export uniquement: `export`.

## Détails MVP

- OCR: tente Tesseract si disponible (`pytesseract` + binaire `tesseract`), sinon retourne vide.
- CLIP tags: zero-shot réel via Transformers (`openai/clip-vit-base-patch32`) avec fallback minimal si dépendances absentes.
- Faces/Bulles: stubs prêts à remplacer en Sprint 2+.
- Contrat géométrique exporté par image:
  - `raw_width`, `raw_height` (référence canonique)
  - `processed_width`, `processed_height`
  - `scale_x`, `scale_y` (conversion processed -> raw)
  - `safe_zones_auto` (zones candidates pour écrire du texte sans recouvrir l'OCR existant)
- QA flags initiaux:
  - `low_ocr_confidence`
  - `too_many_tags`
  - `empty_template_candidate`
  - `bubble_candidate_unknown`
  - `needs_manual_review`

## Évolution recommandée

- Sprint 2: faces (détection), QA manuelle, FAISS clip.
- Sprint 3: identités célébrités + boucle de review manuelle.
- Sprint 4: modèle bulles custom.
