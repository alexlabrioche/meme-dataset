# TASKS

Plan concret pour faire avancer le dataset meme-dataset-builder.

## Semaine 1

### 1) Stabiliser OCR (FR+EN)

- [ ] Vérifier que Tesseract et les langues sont installées (`eng`, `fra`).
- [ ] Lancer une analyse complète avec logs.
- [ ] Exporter les résultats.
- [ ] Comparer les stats OCR avant/après.

Commandes:

```bash
uv run --project python python/src/main.py --verbose analyze --force --ocr-lang fra+eng+spa --log-every 10
uv run --project python python/src/main.py export
uv run --project python python/src/main.py stats
```

Critère de fin:

- couverture OCR et confiance moyenne documentées dans `README.md` ou notes de run.

### 2) Triage QA manuel (review candidates)

- [ ] Ouvrir `data/exports/review_candidates.jsonl`.
- [ ] Corriger un premier lot (ex: 100-300 images) en priorité warnings.
- [ ] Ajouter/mettre à jour les données manuelles en DB (`source=manual`, `is_accepted`, `review_note`).
- [ ] Réexporter et mesurer l'impact.

Commandes:

```bash
uv run --project python python/src/main.py export
uv run --project python python/src/main.py stats
```

Critère de fin:

- diminution du nombre de `review_candidates` et amélioration du signal QA.

### 3) Affiner les règles QA

- [ ] Réviser `python/src/review/quality_rules.py` selon les faux positifs observés.
- [ ] Ajuster `--ocr-min-confidence`.
- [ ] Relancer `analyze --force` + `export` + `stats`.

Commandes:

```bash
uv run --project python python/src/main.py --verbose analyze --force --ocr-lang fra+eng+spa --ocr-min-confidence 0.55 --log-every 10
uv run --project python python/src/main.py export
uv run --project python python/src/main.py stats
```

Critère de fin:

- règles QA plus utiles (moins de bruit, plus de vrais cas à revoir).

## Semaine 2

### 4) Remplacer les stubs par vraie extraction (Sprint 2)

- [ ] Faces: remplacer `python/src/pipeline/faces.py` (détection réelle).
- [ ] CLIP tags: remplacer `python/src/pipeline/clip_tags.py` (tags réels).
- [ ] Mettre à jour dépendances Python dans `python/pyproject.toml`.
- [ ] Relancer batch + export + stats.

Critère de fin:

- tags/faces utiles dans `dataset.jsonl`.

### 5) Embeddings + FAISS

- [ ] Implémenter `python/scripts/rebuild_faiss.py`.
- [ ] Générer `data/embeddings/clip.faiss` (+ faces plus tard si utile).
- [ ] Tester recherche voisinage sur un petit échantillon.

Critère de fin:

- index FAISS reconstruit de manière reproductible.

### 6) Contrat dataset v1

- [ ] Geler un export v1 (`dataset.jsonl`, `review_candidates.jsonl`, `tags_vocab.json`).
- [ ] Documenter paramètres de run (langues OCR, seuils QA, date).
- [ ] Snapshot SQLite final de travail.

Critère de fin:

- dataset v1 reproductible et prêt à consommer par l'app admin/API.

## Backlog (après v1)

- [ ] Admin UI TanStack Start (lecture SQLite + workflows QA).
- [ ] Pipeline d'édition manuelle (accept/reject/correction) depuis UI.
- [ ] Détection bulles custom (annotation puis entraînement).
- [ ] API séparée si plusieurs clients doivent consommer les données.
