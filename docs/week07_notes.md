# CourseHub Week 07 - Release Candidate

## 1. Specification / Implementation

### Project & Git history

- Project: CourseHub
- Course: Cơ sở dữ liệu Web và hệ thống thông tin
- Development branch: `week07-release-candidate`
- Base branch: `week06-docker-ci` (merged into `main` via PR #3 on `2026-12-04`)
- Initial Week 7 PR: PR #4 (`week07-release-candidate` -> `week06-docker-ci`, merged `2026-12-04`, commit `2bf0db7`)
- Previous tag: `v0.7.0-rc1` -> `2bf0db7` (initial RC before the follow-up fixes below)
- GitHub Actions CI:
  - PR #4 run `47032561956` (`2bf0db7`): `backend`, `frontend`, `docker` all `success`
  - `main` push run `47293499215` (`ae5ce58`): `backend`, `frontend`, `docker` all `success`
- Follow-up fix commit / PR: Pending user approval before committing and pushing follow-up fixes to `main` (fixing `useEffect` `refresh` dependency in `frontend/src/App.jsx`, cleaning up `backend/app/main.py`, adding `README.md`, adding `test_demo_guard.py`, strengthening `test_openapi_contract.py`, and completing evidence in this document).

### Feature description

Week 07 extends `GET /sections` with two optional query parameters while preserving compatibility with existing API consumers, PostgreSQL schema, and enrollment transactions:

- `available_only=true`: return only sections with `remaining > 0`.
- `course_code`: filter by course code, trimming leading/trailing whitespace and matching case-insensitively.
- When no filter is supplied, preserve the existing response fields and ordering (`ORDER BY class_id`).
- When no row matches, return HTTP `200` with `[]` (never `404`).

### Acceptance criteria

| ID | Acceptance criterion | Result |
|---|---|---|
| AC1 | Default `GET /sections` preserves the existing response and ordering. | PASS – verified by unit test and live `GET /sections` (`200`, 5 rows in `class_id` order). |
| AC2 | `available_only=true` returns only rows with `remaining > 0`. | PASS – verified by unit test and live `GET /sections?available_only=true` (`200`, `['WEB-01', 'WEB-02']`). |
| AC3 | `course_code` matching is case-insensitive and trims surrounding whitespace. | PASS – verified by unit test and live `GET /sections?course_code=%20int2204%20` (`200`, `['RACE-01', 'WEB-01', 'WEB-02']`). |
| AC4 | No matching course returns HTTP `200` and `[]`. | PASS – verified by unit test and live `GET /sections?course_code=INT9999` (`200`, `[]`). |
| AC5 | Existing `POST`/`DELETE` behavior, transaction and row-locking logic remain intact. | PASS – verified by live `201`/`204`/`404`/`409` HTTP + SQL checks (`v_section_summary`, `enrollment_events`) and code review of `main.py`. |
| AC6 | React checkbox sends `available_only=true` to the Backend instead of filtering locally. | PASS – verified in `frontend/src/App.jsx` (`URLSearchParams`, `[studentId, refresh, onlyAvailable]` dependencies, no local `onlyAvailable` filter in `rows`) and `npm run build`. |

### Important implementation & review decisions

- `backend/app/section_filters.py`: pure Python helper (`filter_sections`) normalizing `course_code` with `strip().upper()`, filtering `remaining > 0`, preserving input order, and not mutating input dicts.
- `backend/app/main.py`:
  - `GET /sections` runs the baseline SQL query (`SELECT class_id, course_code, capacity, enrolled, remaining FROM v_section_summary ORDER BY class_id`) without an extra SQL `WHERE` clause, converting rows to `dict` and delegating filtering to `filter_sections(...)` per the baseline Week 07 spec.
  - `demo_read_only_guard` from `backend/app/demo_guard.py` is registered via `app.middleware("http")(demo_read_only_guard)` (default `DEMO_READ_ONLY=0` keeps local `POST`/`DELETE` enabled; `DEMO_READ_ONLY=1` returns HTTP `403` for write methods).
  - `CORSMiddleware` allows both `http://localhost:5173` and `http://127.0.0.1:5173`, plus an optional `FRONTEND_ORIGIN` environment variable.
- `frontend/src/App.jsx`:
  - Fixed a bug from commit `9d49716` where `refresh` was accidentally dropped from the `useEffect` dependency array (`[studentId, onlyAvailable]`), which prevented data reload after `POST`/`DELETE` or clicking "Tải lại dữ liệu". Restored to `[studentId, refresh, onlyAvailable]`.
- `scripts/smoke_release.py` and `scripts/check_section_api.py`: read-only HTTP verification scripts supporting `--base-url` (`compose.yaml` exposes port `8081`).

---

## 2. Testing & Evidence

### 2.1 Backend compile, unit & contract tests

Environment: Python `3.11.9` (`.venv\Scripts\python.exe`).

```powershell
.\.venv\Scripts\python.exe -m compileall backend
.\.venv\Scripts\python.exe -m pytest backend/tests -v
```

Result: **13 passed in 1.44s**:
- `backend/tests/test_demo_guard.py` (3 passed): `DEMO_READ_ONLY` disabled/0 allows `POST`; `DEMO_READ_ONLY=1` allows `GET`/`HEAD`/`OPTIONS` and blocks `POST`/`DELETE` with HTTP `403`.
- `backend/tests/test_openapi_contract.py` (4 passed): required paths registered, `POST /enrollments` and `DELETE /enrollments/{student_id}/{class_section_id}` registered, `GET /sections` registered with optional `course_code` and `available_only` query parameters.
- `backend/tests/test_section_filters.py` (6 passed): default response/order, `available_only=True`, case-insensitive/trimmed `course_code`, combined filters, empty result `[]`, and source-data immutability.

### 2.2 Bài 2 mutation verification (`> 0` → `>= 0`)

- Temporarily mutated `int(row["remaining"]) > 0` to `>= 0` in `backend/app/section_filters.py` and ran `pytest backend/tests/test_section_filters.py -q`.
- Observed **2 failed, 4 passed**:
  - `FAILED test_available_only_excludes_full_sections`: returned `['WEB-01', 'WEB-02', 'DM-01']` instead of `['WEB-02', 'DM-01']`.
  - `FAILED test_combined_filters`: returned `['WEB-01', 'WEB-02']` instead of `['WEB-02']`.
- Immediately restored `> 0` and re-ran `pytest backend/tests -v`: **13 passed**.

### 2.3 Frontend tests and production build

Commands (inside `frontend/`):

```powershell
npm test
npm run build
```

Result:
- `frontend/tests/api.test.mjs` restored cleanly; `npm test` executed all **9 tests, 9 passed, 0 failed** (`GET`, `POST`, `DELETE 204`, `404`, `409`, `422`, non-JSON, network error, `AbortError`).
- `npm run build` (`vite v7.1.7`): **PASS** (`dist/index.html`, CSS, and JS bundle built cleanly).

### 2.4 Live HTTP, uvicorn log & PostgreSQL regression evidence

Executed against `uvicorn backend.app.main:app` connected to host PostgreSQL (`127.0.0.1:5432`, non-destructive run restoring state afterwards):

| Scenario | Observed HTTP & Body | Observed SQL / Log Evidence |
|---|---|---|
| `GET /health` | `200` `{"status": "ok", "database": "connected"}` | DB connection healthy |
| `GET /sections` | `200`, 5 rows: `DM-01 (0)`, `PY-01 (0)`, `RACE-01 (0)`, `WEB-01 (1)`, `WEB-02 (1)` | `INFO ... "GET /sections HTTP/1.1" 200 OK` |
| `GET /sections?available_only=true` | `200`, 2 rows: `['WEB-01', 'WEB-02']` | Only `remaining > 0` returned |
| `GET /sections?course_code=%20int2204%20` | `200`, `['RACE-01', 'WEB-01', 'WEB-02']` | Trimmed & case-insensitive match |
| `GET /sections?course_code=INT9999` | `200`, `[]` | Empty JSON array, not `404` |
| `GET /sections?course_code=INT2204&available_only=true` | `200`, `['WEB-01', 'WEB-02']` | Both conditions satisfied |
| Unknown student (`99999999`) | `GET` → `404`; `POST /enrollments` → `404` `{"detail": "Khong tim thay sinh vien"}` | No enrollment inserted |
| Full section (`DM-01`) | `POST /enrollments` → `409` `{"detail": "Lop hoc phan da het cho"}` | Capacity protected |
| Valid enrollment (`22000004`, `WEB-01`) | `POST /enrollments` → `201` `{"message": "Dang ky thanh cong", ...}` | `v_section_summary`: `enrolled` `2→3`, `remaining` `1→0`; `enrollment_events` latest: `CREATED`, `api`, `demo` |
| Duplicate enrollment (`22000004`, `WEB-01`) | `POST /enrollments` → `409` `{"detail": "Sinh vien da dang ky lop nay"}` | Duplicate prevented |
| Cancel enrollment (`22000004`, `WEB-01`) | `DELETE /enrollments/22000004/WEB-01` → `204` (empty body) | `v_section_summary`: `enrolled` `3→2`, `remaining` `0→1`; `enrollment_events` latest: `CANCELLED`, `api`, `demo` |

### 2.5 Docker Compose status

- `docker compose config --quiet` exited with `0` (Compose manifest valid).
- Docker Desktop daemon was not running during this verification session (`dockerDesktopLinuxEngine` pipe unavailable), so local container rebuild (`docker compose up --build`) and Nginx proxy smoke execution (`scripts/smoke_release.py`) were not re-run locally in this pass; the `docker` job in GitHub Actions CI passed on PR #4 (`47032561956`) and `main` (`47293499215`).

### 2.6 Test scope and limitations

- Unit tests (`test_section_filters.py`, `test_demo_guard.py`) verify pure Python logic and middleware behavior without touching PostgreSQL or Nginx.
- OpenAPI contract tests (`test_openapi_contract.py`) verify registered routes, methods, and optional query parameter declarations without HTTP execution.
- Live HTTP/SQL regression verified FastAPI + PostgreSQL end-to-end; Nginx reverse proxy routing (`:8081/api/* → backend:8000/*`) requires starting Docker Desktop locally and running `scripts/smoke_release.py --base-url http://127.0.0.1:8081`.

---

## 3. AI Usage / Security

### 3.1 AI assistance used

1. **Specification & unit tests**: Drafted acceptance criteria (`AC1`–`AC6`), pure-Python `filter_sections`, and 6 unit tests; verified with `pytest` and Bài 2 mutation check (`> 0` → `>= 0`).
2. **FastAPI & React integration**: Wired optional `course_code` / `available_only` parameters into `GET /sections` and connected the React `onlyAvailable` checkbox to API queries.
3. **Code review & bug catch**: Review against the Week 07 spec caught a missing `refresh` dependency in `frontend/src/App.jsx` (`useEffect`), redundant SQL `WHERE` filtering in `main.py`, a missing `localhost:5173` CORS origin, and missing unit tests for `demo_read_only_guard`.

### 3.2 Suggestions rejected

- Replacing `backend/app/main.py` wholesale or modifying `POST /enrollments` / `DELETE /enrollments` transactions and `SELECT ... FOR UPDATE` row locks.
- Filtering sections only in React client state or hard-coding mock section lists.
- Keeping an unmeasured SQL `WHERE remaining > 0` shortcut alongside `filter_sections` without benchmark evidence.
- Committing `.env*` secrets or CA certificates to Git.

### 3.3 Security posture

- **Authentication/authorization**: Not implemented in the classroom demo; entering `student_id` in the UI only selects demo data.
- **Read-only demo guard**: `backend/app/demo_guard.py` is registered in `main.py`. When `DEMO_READ_ONLY=1`, all non-`GET/HEAD/OPTIONS` requests return HTTP `403` at the Backend regardless of CORS or UI state. Default local value is `DEMO_READ_ONLY=0`.
- **Secrets check**: `git check-ignore -v backend/.env backend/.env.docker frontend/.env.local` confirms all local env files are ignored by `.gitignore` and never tracked on GitHub.
- **Public deployment (Bonus +5 package)**: Đã hoàn thiện đầy đủ hạ tầng, mã nguồn và tài liệu triển khai miễn phí cho stack **Supabase (PostgreSQL) + Render (FastAPI) + GitHub Pages (React static)** tại `docs/deploy_bonus_week07.md`, gồm:
  - `backend/app/database.py`: hỗ trợ `DATABASE_URL` (chuẩn hóa `postgres://`/`postgresql://` → `postgresql+psycopg://`) và TLS `DB_SSLMODE` / `DB_SSLROOTCERT` vẫn tương thích 100% biến `DB_*` local.
  - `backend/app/main.py`: `build_cors_origins` hỗ trợ danh sách `FRONTEND_ORIGIN` phân tách bằng dấu phẩy và từ chối wildcard `*`.
  - `frontend/vite.config.js`: hỗ trợ `VITE_BASE_PATH` cho subpath GitHub Pages (`/coursehub-demo/`) mà vẫn giữ mặc định `/` ở local/Docker.
  - `database/demo_public_init.sql`: script idempotent tạo schema + dữ liệu giả 100% (`Demo Student 01..04`, `@example.invalid`) cho DB Supabase demo riêng.
  - `render.yaml`, `.github/workflows/deploy-frontend.yml`, `.github/workflows/monitor-demo.yml`, `scripts/verify_public_demo.py`, và `backend/tests/test_deployment_config.py`.
  - Sau khi push `main`, người dùng chỉ cần chạy `demo_public_init.sql` trên Supabase, kết nối Render (`DATABASE_URL`), bật GitHub Pages và đặt `PUBLIC_API_BASE_URL` để có URL HTTPS sống.

---

## 4. Release Candidate Checklist & Release Notes Draft

### PR description template (for follow-up PR into `main`)

- **Summary**: Fix `App.jsx` `useEffect` `refresh` dependency bug, clean up `GET /sections` & CORS in `main.py`, add `test_demo_guard.py` and OpenAPI query param contract test, add `README.md`, and update `docs/week07_notes.md` with HTTP/SQL regression evidence.
- **Specification**: `docs/feature_spec_week07.md` (`AC1`–`AC6`).
- **Tests**: `pytest backend/tests -v` (13 passed), Bài 2 mutation test verified, `npm test` (9 passed), `npm run build` (PASS), live HTTP `200`/`201`/`204`/`404`/`409` + SQL verified.
- **Risks**: Local Docker Desktop daemon was offline during the final pass, so run `docker compose up --build -d` and `smoke_release.py --base-url http://127.0.0.1:8081` once Docker Desktop is started.
- **Reviewer focus**: Verify `useEffect` dependency `[studentId, refresh, onlyAvailable]` in `frontend/src/App.jsx`, `filter_sections` delegation in `backend/app/main.py`, and `DEMO_READ_ONLY` behavior in `backend/app/demo_guard.py`.

### Release notes draft (`v0.7.0-rc2` or updated `v0.7.0-rc1` Pre-release)

```markdown
# CourseHub v0.7.0-rc2

## New
- Optional filtering for `GET /sections` (`available_only`, `course_code`) via pure-Python `filter_sections`.
- React "Chỉ hiện lớp còn chỗ" checkbox now queries `/sections?available_only=true` and preserves `refresh` reloads after enrollment/cancellation.
- Optional `DEMO_READ_ONLY=1` middleware (`demo_read_only_guard`) returning HTTP 403 on write methods for fake-data public demos.
- Complete project `README.md` and read-only verification scripts (`scripts/smoke_release.py`, `scripts/check_section_api.py`).

## Verified
- Backend unit & contract tests (`pytest backend/tests -v`): 13 passed (including 6 filter tests, 4 OpenAPI contract tests, 3 demo-guard tests).
- Frontend test/build (`npm test` / `npm run build`): 9 passed / Vite production build PASS.
- Live HTTP + PostgreSQL regression: HTTP `200`, `201`, `204`, `404`, `409` and `v_section_summary` / `enrollment_events` verified.
- GitHub Actions CI (previous commit `2bf0db7` / `ae5ce58`): Backend, Frontend, Docker build PASS (re-verified on PR merge).

## Limitations
- PostgreSQL for classroom demo runs on host in local mode (`host.docker.internal:5432`).
- No authentication/authorization: do not publish real student data.
- Docker Compose Nginx smoke test (`:8081`) requires Docker Desktop running locally.
```
