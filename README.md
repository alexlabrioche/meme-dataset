# meme-dataset-builder

Bootstrap local pour construire un dataset de mèmes en mode offline:

- ingestion depuis `data/raw`
- analyse automatique (OCR + stubs faces/CLIP/bulles)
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

## Commandes (phase 1)

Depuis la racine du repo:

```bash
uv run --project python python/scripts/init_db.py
uv run --project python python/src/main.py scan --normalize
uv run --project python python/src/main.py analyze
uv run --project python python/scripts/export_dataset.py
```

Pipeline complète en une commande:

```bash
uv run --project python python/src/main.py all --normalize
```

## Détails MVP

- OCR: tente Tesseract si disponible (`pytesseract` + binaire `tesseract`), sinon retourne vide.
- Faces/CLIP/Bulles: stubs prêts à remplacer en Sprint 2+.
- QA flags initiaux:
  - `low_ocr_confidence`
  - `too_many_tags`
  - `empty_template_candidate`
  - `bubble_candidate_unknown`
  - `needs_manual_review`

## Évolution recommandée

- Sprint 2: faces (détection), CLIP tags réels, FAISS clip.
- Sprint 3: identités célébrités + boucle de review manuelle.
- Sprint 4: modèle bulles custom.
