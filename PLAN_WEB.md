# Plan Webapp

Plan de déploiement web avec 2 repos séparés:

- repo `data`: construit et publie `memes.sqlite`
- repo `app`: télécharge et consomme `memes.sqlite`

## 1) Architecture cible

- Repo `data`
  - pipeline Python génère `data/db/memes.sqlite`
  - export un artefact versionné: `memes-YYYYMMDD-HHMM.sqlite`
  - publie `SHA256SUMS.txt`
- Repo `app` (TanStack Start)
  - au build/deploy: télécharge l'artefact SQLite + checksum
  - vérifie l'intégrité (sha256)
  - place la DB sur disque local persistant
  - lit la DB en read-only via `MEME_DB_PATH`

## 2) Où stocker l'artefact

Options simples:

1. GitHub Releases (rapide à mettre en place)
2. S3/R2 (plus flexible)

Recommandation MVP: GitHub Releases.

## 3) Workflow repo data (publish)

Déclenchement:

- manuel après un run validé
- ou tag `dataset-v*`

Étapes:

1. Run pipeline (`scan`, `analyze`, `export`)
2. Copier `data/db/memes.sqlite` -> `dist/memes-<version>.sqlite`
3. Générer checksum
4. Publier release + assets

Exemple commande locale:

```bash
VERSION=$(date +%Y%m%d-%H%M)
mkdir -p dist
cp data/db/memes.sqlite dist/memes-$VERSION.sqlite
shasum -a 256 dist/memes-$VERSION.sqlite > dist/SHA256SUMS.txt
```

Exemple GitHub Action (`data/.github/workflows/publish-dataset.yml`):

```yaml
name: publish-dataset
on:
  workflow_dispatch:
    inputs:
      version:
        description: "Dataset version (ex: 20260220-1400)"
        required: true
jobs:
  publish:
    runs-on: ubuntu-latest
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@v4
      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install uv
        uses: astral-sh/setup-uv@v4
      - name: Build dataset artifacts
        run: |
          uv run --project python python/src/main.py export
          mkdir -p dist
          cp data/db/memes.sqlite dist/memes-${{ inputs.version }}.sqlite
          sha256sum dist/memes-${{ inputs.version }}.sqlite > dist/SHA256SUMS.txt
      - name: Create release
        uses: softprops/action-gh-release@v2
        with:
          tag_name: dataset-v${{ inputs.version }}
          files: |
            dist/memes-${{ inputs.version }}.sqlite
            dist/SHA256SUMS.txt
```

## 4) Workflow repo app (consume)

### Variables d'environnement

- `DATASET_REPO` (ex: `your-org/meme-dataset-builder-data`)
- `DATASET_VERSION` (ex: `20260220-1400`)
- `MEME_DB_PATH` (ex: `/var/lib/meme-app/memes.sqlite`)
- `GITHUB_TOKEN` (si release privée)

### Script de récupération (build/deploy)

Créer `scripts/fetch_sqlite.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${DATASET_REPO:?missing DATASET_REPO}"
: "${DATASET_VERSION:?missing DATASET_VERSION}"
: "${MEME_DB_PATH:?missing MEME_DB_PATH}"

TMP_DIR=$(mktemp -d)
ASSET="memes-${DATASET_VERSION}.sqlite"
BASE_URL="https://github.com/${DATASET_REPO}/releases/download/dataset-v${DATASET_VERSION}"

mkdir -p "$(dirname "$MEME_DB_PATH")"

curl -fsSL "$BASE_URL/$ASSET" -o "$TMP_DIR/$ASSET"
curl -fsSL "$BASE_URL/SHA256SUMS.txt" -o "$TMP_DIR/SHA256SUMS.txt"

( cd "$TMP_DIR" && shasum -a 256 -c SHA256SUMS.txt )

# swap atomique
cp "$TMP_DIR/$ASSET" "$MEME_DB_PATH.new"
mv "$MEME_DB_PATH.new" "$MEME_DB_PATH"

echo "SQLite dataset installed at $MEME_DB_PATH"
```

### Utilisation dans app

- Exécuter `fetch_sqlite.sh` au démarrage/release.
- Ouvrir SQLite en lecture seule:
  - URI: `file:${MEME_DB_PATH}?mode=ro`

## 5) Conditions d'hébergement

SQLite en prod est OK si:

- une seule instance applicative
- trafic modéré
- majoritairement lecture

Éviter SQLite si:

- multi-instance sans disque partagé
- serverless sans filesystem persistant
- gros volume d'écritures concurrentes

## 6) Stratégie de versioning dataset

- Convention: `dataset-vYYYYMMDD-HHMM`
- Changelog minimal à chaque version:
  - OCR langs / seuils
  - CLIP labels/model
  - nombre d'images
  - nombre de review candidates

## 7) Runbook update dataset

1. Repo `data`: produire et publier `dataset-vX`.
2. Repo `app`: mettre `DATASET_VERSION=X`.
3. Déployer `app` (script fetch exécute download+verify+swap).
4. Vérifier endpoint santé + requêtes sur tags/filters.
