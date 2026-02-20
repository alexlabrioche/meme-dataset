# AGENTS

## But du repo

Construire un dataset de memes propre et versionnable à partir d'images brutes.

Le repo couvre la phase "data engineering" locale:

- ingestion des images,
- analyse automatique (OCR, tags, faces, QA flags),
- revue/correction,
- export dataset final.

L'API/front de consommation peut vivre plus tard dans un autre dossier/repo.

## Architecture

- `data/`: stockage local du pipeline (raw, db sqlite, exports, embeddings).
- `python/`: scripts et modules de pipeline.
- `python/src/main.py`: point d'entrée CLI (`init-db`, `scan`, `analyze`, `export`, `stats`, `all`).
- `python/src/db/`: schéma SQL et accès DB.
- `python/src/pipeline/`: modules d'analyse.
- `python/src/review/`: règles QA.

## Workflow standard

1. Scanner les images
2. Analyser
3. Exporter
4. Vérifier les stats
5. Itérer sur seuils/règles

Commandes:

```bash
uv run --project python python/src/main.py scan --normalize
uv run --project python python/src/main.py --verbose analyze --force --ocr-lang fra+eng+spa --log-every 10
uv run --project python python/src/main.py export
uv run --project python python/src/main.py stats
```

## Principes de travail pour un agent

- Privilégier l'itération courte: petites modifs, run, mesure, correction.
- Ne pas écraser les résultats manuels (`source=manual`, `is_accepted`, `review_note`).
- Traiter SQLite comme source de vérité de travail; JSONL comme artefact d'export.
- Conserver les chemins relatifs et la reproductibilité des commandes.
- Documenter toute nouvelle option CLI dans `README.md`.

## Règles de sécurité et qualité

- Ne pas committer d'images brutes volumineuses ni de secrets.
- Éviter les commandes destructives sans validation explicite.
- Ajouter une validation minimale après changement (ex: `compileall`, commande `stats`).
- Si un run est long, activer les logs de progression.

## Définition de "done" pour une feature data

- Code + documentation à jour.
- Commande de run claire.
- Export vérifiable (`dataset.jsonl` / `review_candidates.jsonl` / `tags_vocab.json`).
- Impact mesuré via `uv run --project python python/src/main.py stats`.
