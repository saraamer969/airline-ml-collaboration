# Explainable & Confidence-Aware Airline Passenger Satisfaction Prediction

**End-to-end multi-technology DevOps & reproducible research capstone**
Angular frontend → PHP REST API → Python ML research engine, delivered with decoupled
and combined GitHub Actions pipelines, Docker Compose, AWS EC2 and Ansible.

| Tier | Technology | Folder |
|---|---|---|
| Frontend | Angular 22 (TypeScript, signals, Vitest, ESLint) served by nginx | [`frontend/`](frontend) |
| Backend (mandatory) | PHP 8.3 + Apache, Composer, PHPStan, PHPUnit, SQLite | [`backend-php/`](backend-php) |
| Research engine | Python 3.12, Flask, scikit-learn Random Forest, SHAP | [`ml-service/`](ml-service) |
| Dataset | Kaggle Airline Passenger Satisfaction (103,904 rows) | [`dataset/`](dataset) |
| CI/CD | `backend-ci.yml`, `frontend-ci.yml`, `integration-e2e.yml` (+ `ml-service-ci.yml`) | [`.github/workflows/`](.github/workflows) |
| Orchestration | Docker Compose, custom bridge network, `.env` config | [`compose.yaml`](compose.yaml) |
| Configuration mgmt | Ansible, `community.docker.docker` connection | [`ansible/`](ansible) |
| Cloud | AWS EC2 (Ubuntu 24.04) | [`deploy/`](deploy) |
| Manuscript | LaTeX (IEEE journal template) + compiled PDF | [`paper/`](paper) |

---

## 1. Research contribution & dataset

**Title.** *An Explainable and Confidence-Aware Airline Passenger Satisfaction Prediction
System with Actionable Service-Improvement Recommendations.*

**Problem.** A Random Forest predicts passenger satisfaction with about 96% accuracy, but a
bare label does not say *why* the model decided, *how sure* it is, or *which service
ratings* are associated with a better predicted outcome.

**Baseline.** Random Forest (200 trees, `random_state=42`) on the Kaggle Airline Passenger
Satisfaction data, 80/20 stratified split. Baseline paper:
> `TODO: add the full citation of your semester baseline paper here (authors, title, venue, year, DOI).`

**Novel contribution** (see [`NOVELTY_PROPOSAL.txt`](NOVELTY_PROPOSAL.txt)), implemented in
[`ml-service/airline_ml/novelty.py`](ml-service/airline_ml/novelty.py):

| | Component | Implementation |
|---|---|---|
| A | **Individual explanation** | SHAP `TreeExplainer` values for P(satisfied), one-hot columns grouped back to the 22 raw inputs; supporting vs. opposing factors |
| B | **Confidence-aware prediction** | Review flag when max class probability < τ. τ is the *smallest* threshold whose error on unflagged **validation** cases is ≤ 1%. The test set is never used for selection |
| C | **What-if simulator** | Re-scores the passenger with changed service ratings; ranks feasible improvements (only the 14 service ratings, +1..+2 steps, ≤ 5, ratings of 0 = "not applicable" untouched) and searches the best 2-change plan. Labelled as model estimates, **not causal effects** |

**Dataset.** 103,904 passengers, 22 predictors (4 categorical, 18 numeric including 14
service ratings), 43.3% satisfied. Data dictionary and preprocessing:
[`dataset/README.md`](dataset/README.md), [`dataset/preprocess.py`](dataset/preprocess.py).

**Protocol.** Test 20% (identical to the baseline split) · remaining 80% → train 64% /
validation 16%. Reproduce with `python -m airline_ml.train` (in `ml-service/`).
Full results: [`ml-service/reports/novelty_metrics.json`](ml-service/reports/novelty_metrics.json).

### Empirical results (held-out test set, n = 20,781)

| Metric | Baseline RF (fit on 80%) | Proposed RF (fit on 64%) |
|---|---|---|
| Accuracy | 0.9620 | 0.9611 |
| Precision | 0.9658 | 0.9663 |
| Recall | 0.9459 | 0.9431 |
| F1 | 0.9557 | 0.9546 |
| ROC-AUC | 0.9940 | 0.9936 |

**RQ3 – confidence rule** (τ = 0.78 chosen on validation):

| Split | Coverage (not flagged) | Error among unflagged | Error among flagged | Share of all errors caught by flag |
|---|---|---|---|---|
| Validation | 88.9% | 0.90% | 27.4% | 79.2% |
| **Test** | **88.8%** | **0.92%** (vs 3.89% overall) | 27.3% | **79.0%** |

**RQ2 – explanations.** Mean |SHAP| ranking vs. Random-Forest impurity importance over 22
raw features: Spearman ρ = 0.897 (p = 1.5×10⁻⁸), 9/10 shared top-10 features
(top: Type of Travel, Inflight wifi, Online boarding, Class). SHAP additivity error
≤ 1e-12; ≈ 0.9 s per explanation.

**RQ4 – what-if** (500 test passengers predicted dissatisfied, max +2 per rating):
mean gain of the best single change +42.4 pp in P(satisfied); best two-change plan
+54.0 pp; 58.0% / 62.6% of cases cross the 0.5 decision boundary. Largest mean +1-step
gains: Inflight wifi (+15.5 pp), Online boarding (+7.6 pp), Check-in service (+4.8 pp).
These are associations learned by the model, not causal effects.

Figures: [`confidence_coverage.png`](ml-service/reports/confidence_coverage.png),
[`shap_vs_impurity.png`](ml-service/reports/shap_vs_impurity.png),
[`whatif_plus_one.png`](ml-service/reports/whatif_plus_one.png).

> **Bug fixed during this work.** The original Flask API called
> `pd.get_dummies(..., drop_first=True)` on a *single* passenger row, which drops the
> only category present, so every request was scored as Female / Loyal / Business travel /
> Business class regardless of the form input. Encoding is now explicit and covered by a
> regression test (`ml-service/tests/test_preprocessing.py`).

---

## 2. Multi-technology architecture

```mermaid
flowchart LR
    U[Browser] -->|HTTP :4200 / :80| FE["frontend<br/>Angular + nginx"]
    FE -->|"/api/* reverse proxy"| BE["backend-php<br/>PHP 8.3 + Apache :80<br/>(host :8080)"]
    U -. "direct REST + CORS (optional API_BASE_URL)" .-> BE
    BE -->|"REST JSON over airline-net<br/>http://ml-service:5000"| ML["ml-service<br/>Flask + gunicorn<br/>RF + SHAP + what-if"]
    BE --> DB[("SQLite volume<br/>users, sessions,<br/>prediction records")]
    ML --> M[("RF model trained<br/>from dataset/ at build")]
    subgraph Docker bridge network: airline-net
      FE
      BE
      ML
    end
```

* **Angular** (`frontend/`) – sign-in/registration, passenger form, prediction card with
  confidence flag, SHAP bar chart, recommendations, what-if sliders, saved-record history.
  The API base URL is injected at container start (`env.js` from `API_BASE_URL`).
* **PHP** (`backend-php/`) – the system's public REST API: registration/login with hashed
  passwords and bearer-token sessions, input validation, feature catalogue, prediction
  record CRUD, CORS, and orchestration of every research call to the ML service.
* **Python** (`ml-service/`) – internal-only microservice (not published to the host),
  called by PHP over the bridge network.

| Method | PHP endpoint | Auth | Purpose |
|---|---|---|---|
| GET | `/api/health` | – | PHP status + ML reachability |
| GET | `/api/catalog/features` | – | 22 model inputs with types/ranges |
| GET | `/api/model` | – | model info incl. validation-selected threshold |
| POST | `/api/auth/register`, `/api/auth/login` | – | returns user + bearer token |
| GET/POST | `/api/auth/me`, `/api/auth/logout` | ✓ | session |
| POST | `/api/predictions` | ✓ | predict + confidence + SHAP + recommendations, **stores record** |
| GET | `/api/predictions`, `/api/predictions/{id}` | ✓ | list (with stats) / details |
| DELETE | `/api/predictions/{id}` | ✓ | delete record |
| POST | `/api/whatif` | ✓ | before/after probability for rating changes |
| POST | `/api/recommendations` | ✓ | ranked feasible improvements |

ML service (internal): `GET /health`, `GET /model-info`, `POST /predict`, `/explain`,
`/whatif`, `/recommend`, `/analyze`.

---

## 3. Local & Docker Compose guide

### Prerequisites
Docker Engine 24+ with the Compose plugin (Docker Desktop on Windows/macOS).

### One-command start

```bash
git clone https://github.com/saraamer969/airline-ml-collaboration.git
cd airline-ml-collaboration
cp .env.example .env              # edit ports / CORS origins if needed
docker compose up -d --build      # builds 3 images, trains the model, starts everything
docker compose ps
```

Open **http://localhost:4200** (UI) and **http://localhost:8080/api/health** (PHP API).
The first build trains the Random Forest from `dataset/train.csv` inside the ML image
(about 1-2 min), so no model binary is stored in Git.

Images are tagged semantically **and** `latest`:
`airline/frontend:1.0.0`, `airline/backend-php:1.0.0`, `airline/ml-service:1.0.0`
(+ `:latest`). Bump `APP_VERSION` in `.env` for a release.

Environment variables (all in [`.env.example`](.env.example)): `APP_VERSION`,
`IMAGE_PREFIX`, `FRONTEND_PORT`, `BACKEND_PORT`, `API_BASE_URL`, `CORS_ALLOWED_ORIGINS`,
`ML_SERVICE_URL`, `ML_TIMEOUT_SECONDS`, `DB_PATH`, `TOKEN_TTL_SECONDS`, `MODEL_PATH`,
`GUNICORN_WORKERS`.

Useful commands:

```bash
docker compose logs -f backend-php      # follow logs
docker compose down                     # stop (keeps the SQLite volume)
docker compose down -v --rmi local      # stop, delete volume and locally built images
```

### Run tiers without Docker (development)

```bash
# ML service
cd ml-service && python -m venv venv && venv/Scripts/activate   # or source venv/bin/activate
pip install -r requirements-dev.txt
python -m airline_ml.train          # trains, evaluates RQ1-RQ4, writes models/ and reports/
pytest -q                           # 25 tests
python app.py                       # http://localhost:5000

# PHP backend (PHP 8.3 + Composer)
cd backend-php && composer install
composer lint && composer stan && composer test
ML_SERVICE_URL=http://localhost:5000 DB_PATH=./data/app.sqlite php -S localhost:8080 -t public

# Angular frontend (Node 22)
cd frontend && npm ci
npm run lint && npm run typecheck && npm run test:ci && npm run build
npm start                           # http://localhost:4200, /api proxied to :8080
```

---

## 4. Decoupled & combined CI/CD

| Workflow | Trigger (path filter) | Steps |
|---|---|---|
| [`backend-ci.yml`](.github/workflows/backend-ci.yml) | `backend-php/**` only | checkout → setup-php 8.3 → `composer validate` → `composer install` → `php -l` → PHPStan (level 6) → PHPUnit (31 tests, JUnit) → package & **upload artifact** |
| [`frontend-ci.yml`](.github/workflows/frontend-ci.yml) | `frontend/**` only | checkout → setup-node 22 → `npm ci` → ESLint (angular-eslint) → `tsc` type-check → Vitest unit tests (9) → production build → upload bundle |
| [`ml-service-ci.yml`](.github/workflows/ml-service-ci.yml) | `ml-service/**`, `dataset/**` | pytest (25 tests) |
| [`integration-e2e.yml`](.github/workflows/integration-e2e.yml) | push/PR to `main`, `develop` | `docker compose up -d --build --wait` (all 3 services) → `docker compose ps` → [`tests/e2e/run_e2e.sh`](tests/e2e/run_e2e.sh) (36 curl/jq assertions) → logs as artifact → **`deploy` job `needs: e2e`** so deployment is blocked if any assertion fails |

**Failure isolation.** Backend and frontend workflows have disjoint `paths` filters and
separate concurrency groups; a broken PHP commit triggers and fails only `backend-ci`.

**Branching.** `main` (releases) ← `develop` (integration) ← `feature/*` (work).

**Green-check evidence.** Screenshots go in [`docs/screenshots/`](docs/screenshots):
`backend-ci.png`, `frontend-ci.png`, `integration-e2e.png`.

---

## 5. AWS EC2 & Ansible proof-of-work

Step-by-step runbook: [`deploy/AWS_EC2.md`](deploy/AWS_EC2.md); bootstrap script:
[`deploy/ec2-setup.sh`](deploy/ec2-setup.sh).

| Item | Value |
|---|---|
| AMI / OS | Ubuntu Server 24.04 LTS (x86_64) |
| Instance type | t3.small (2 vCPU, 2 GiB) – t2/t3.micro is too small to train the model during the build |
| Storage | 20 GiB gp3 |
| Access | SSH key pair (`.pem`, never committed) |
| Public URL | `TODO: http://<EC2_PUBLIC_IP>/` |

**Security Group (least privilege, inbound):**

| Type | Port | Source | Why |
|---|---|---|---|
| SSH | 22 | *My IP*/32 only | administration |
| HTTP | 80 | 0.0.0.0/0 | Angular UI (`FRONTEND_PORT=80`) |
| HTTPS | 443 | 0.0.0.0/0 | reserved for TLS |
| Custom TCP | 8080 | 0.0.0.0/0 | public PHP REST API |

Port 5000 (ML service) is **not** opened: it is only reachable inside the Docker network.

**Ansible.** [`ansible/inventory.ini`](ansible/inventory.ini) targets the three running
containers through the `community.docker.docker` connection plugin;
[`ansible/install_monitoring.yml`](ansible/install_monitoring.yml) bootstraps Python
idempotently, installs `htop curl net-tools procps` on Debian (apt) and Alpine (apk)
containers, verifies each tool and asserts each container's service port with `netstat`.
A second run reports `changed=0`. Run it with:

```bash
cd ansible
ansible-galaxy collection install -r requirements.yml
ansible-playbook -i inventory.ini install_monitoring.yml
# or, without a local Ansible install:
./run_playbook.sh
```

Execution logs: [`ansible/output/`](ansible/output).
Screenshots for the rubric go in [`docs/screenshots/`](docs/screenshots):
`ec2-instance.png`, `security-group.png`, `live-app.png`, `ansible-run.png`.

---

## 6. Research manuscript & citation

* Compiled PDF: **[`paper/Journal_Manuscript.pdf`](paper/Journal_Manuscript.pdf)**
* LaTeX source (IEEEtran journal template, Overleaf-ready): [`paper/main.tex`](paper/main.tex),
  [`paper/references.bib`](paper/references.bib), [`paper/figures/`](paper/figures)
* Target journal: *IEEE Access* (IEEE journal template).
* Includes the section **"System Architecture, DevOps Pipeline & Reproducibility"**.

```bibtex
@article{airline_xai_2026,
  title   = {An Explainable and Confidence-Aware Airline Passenger Satisfaction Prediction
             System with Actionable Service-Improvement Recommendations},
  author  = {TODO: Author Name},
  journal = {IEEE Access (submitted)},
  year    = {2026}
}
```

---

## Repository layout

```
airline-ml-collaboration/
├── backend-php/        PHP API (Composer, PHPStan, PHPUnit, Dockerfile, .dockerignore)
├── ml-service/         Flask research engine (novelty, training, tests, Dockerfile)
├── frontend/           Angular UI (Dockerfile, .dockerignore, nginx, unit tests)
├── dataset/            train.csv + data dictionary + preprocess.py
├── ansible/            inventory.ini + install_monitoring.yml (+ output logs)
├── tests/e2e/          curl/jq end-to-end quality gate
├── deploy/             AWS EC2 runbook + bootstrap script
├── paper/              LaTeX manuscript + Journal_Manuscript.pdf
├── docs/screenshots/   CI, AWS, Ansible and UI evidence
├── .github/workflows/  backend-ci, frontend-ci, ml-service-ci, integration-e2e
├── compose.yaml
├── .env.example
└── README.md
```
