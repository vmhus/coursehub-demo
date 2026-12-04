# CourseHub Week 07 - Release Candidate

## 1. Specification / Implementation

### Project information

- Project: CourseHub
- Course: Cơ sở dữ liệu Web và hệ thống thông tin
- Development branch: `week07-release-candidate`
- Base branch: `week06-docker-ci` if Week 06 has not yet been merged into `main`; otherwise use `main`.
- Pull Request: To be created after committing and pushing the Week 07 changes.
- Reviewer: To be assigned.
- Release commit: To be recorded after the final commit.
- Local repository: `C:\Projects\coursehub-demo`

### Feature description

Week 07 extends the existing CourseHub application with optional filtering for `GET /sections`.

- `available_only=true`: return only sections with `remaining > 0`.
- `course_code`: filter by course code, ignoring leading/trailing whitespace and letter case.
- When no filter is supplied, preserve the existing response fields and ordering.
- When no row matches, return HTTP 200 with an empty JSON array (`[]`).

The existing PostgreSQL schema and the enrollment/cancellation transaction flow are retained.

### Acceptance criteria

| ID | Acceptance criterion | Result |
|---|---|---|
| AC1 | Default `GET /sections` preserves the existing response and ordering. | PASS – local HTTP checks reported successful by the developer. |
| AC2 | `available_only=true` returns only rows with `remaining > 0`. | PASS – smoke test returned HTTP 200 and 2 available sections; Network showed HTTP 200. |
| AC3 | `course_code` matching is case-insensitive and trims surrounding whitespace. | PASS – local HTTP regression reported successful by the developer. |
| AC4 | No matching course returns HTTP 200 and `[]`. | PASS – local HTTP regression reported successful by the developer. |
| AC5 | Existing POST/DELETE behavior, transaction and row-locking logic remain intact. | PASS – POST/DELETE and SQL regression reported successful by the developer. |
| AC6 | React checkbox sends `available_only=true` to the Backend instead of filtering the list locally. | PASS – DevTools Network screenshot showed `sections?available_only=true` with HTTP 200. |

### Important implementation files

- `backend/app/section_filters.py`: pure Python section-filter helper.
- `backend/tests/test_section_filters.py`: six unit tests for section filtering.
- `backend/app/main.py`: existing `GET /sections` route extended with optional query parameters.
- `frontend/src/App.jsx`: existing checkbox and data-loading logic updated to send the query parameter to the Backend.
- `scripts/smoke_release.py`: read-only smoke test through Nginx.
- `scripts/check_section_api.py`: read-only HTTP checks for the section-filter API, if retained in the repository.
- `docs/feature_spec_week07.md`: feature specification and acceptance criteria.
- `docs/week07_notes.md`: implementation and verification notes.

### Implementation notes

The helper normalizes the supplied course code with `strip()` and `upper()`, filters available sections using `remaining > 0`, applies both conditions together when both filters are present, preserves input ordering, and does not mutate the input rows.

The React checkbox uses the existing `onlyAvailable` state. When enabled, the frontend sends `available_only=true`; when disabled, it requests the default `/sections` endpoint. The effect dependency list includes `onlyAvailable`, so toggling the checkbox triggers a new request. The local `rows` transformation retains the text-search behavior and does not reapply the availability filter on the client.

Implementation note for review: the last inspected version of `backend/app/main.py` also appended `WHERE remaining > 0` to the SQL when `available_only` was true, before passing the rows to `filter_sections()`. The lab's baseline exercise describes filtering in the Python helper after fetching the existing rows. Confirm the final `main.py` diff against the Week 06 route and either restore the original SQL for strict adherence to the baseline exercise or explicitly document this as an additional SQL-side optimization. Do not claim it improves query performance without a separate measurement. The helper and its unit tests must remain in either case.

---

## 2. Testing

### 2.1 Backend unit tests

Python environment:

- Python: `3.11.9`
- Interpreter: `.venv\Scripts\python.exe`

Commands:

```powershell
python -m pytest backend/tests/test_section_filters.py -v
python -m pytest backend/tests -q
```

Recorded results:

- New section-filter unit tests: **6 passed**.
- Entire Backend test suite: **9 passed**.
- The six cases cover default response/order, availability filter, case-insensitive course-code matching with whitespace trimming, combined filters, empty results, and input-data immutability.

### 2.2 Frontend tests and build

Commands:

```powershell
cd frontend
npm test
npm run build
cd ..
```

Recorded results:

- Frontend tests: **9 passed, 0 failed**.
- Vite production build: **PASS**.
- Vite version in build output: `7.1.7`.
- `dist/index.html` exists after build.

### 2.3 Docker Compose

The Week 07 application was built and run with Docker Compose.

Command:

```powershell
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Recorded results:

- Backend image build: PASS.
- Frontend image build: PASS.
- Backend container: `Up (healthy)`.
- Frontend container: `Up`.
- Frontend was exposed on host port `8081` (`8081 -> 80`).
- PostgreSQL remains on the Windows host; the Docker Backend uses `host.docker.internal` and port `5432`.

### 2.4 Smoke test through Nginx

Command:

```powershell
python scripts/smoke_release.py --base-url http://127.0.0.1:8081
```

Final recorded result:

```text
PASS GET /api/health (HTTP 200 + JSON object)
PASS GET /api/sections?available_only=true (2 lớp)
```

The first attempt had returned HTTP 500 because `course_code` was passed as a tuple. The route was corrected, the Backend image was rebuilt, and the subsequent smoke test passed. The later Backend log showed no matching traceback or HTTP 500 errors.

### 2.5 Section API HTTP regression

The following read-only API cases were run and reported PASS by the developer after correcting the PowerShell test harness:

| Scenario | Expected result | Final result |
|---|---|---|
| `GET /sections` | HTTP 200, JSON array, original ordering | PASS |
| `GET /sections?available_only=true` | HTTP 200; every row has `remaining > 0` | PASS |
| `GET /sections?course_code= int2204 ` | HTTP 200; case-insensitive match after trimming | PASS |
| `GET /sections?course_code=INT9999` | HTTP 200 and `[]` | PASS |
| Combined course and availability filters | HTTP 200; both conditions satisfied | PASS |

The DevTools Network evidence showed the checkbox-triggered request `sections?available_only=true` returning HTTP 200. The smoke test returned two available sections at the time it was run. These row counts are data-state-dependent and may change later.

### 2.6 Enrollment and database regression

The developer reported that all remaining regression checks passed. Record the following results from the local Postman and PostgreSQL verification:

| Scenario | Expected result | Final result |
|---|---|---|
| Valid enrollment | HTTP 201; enrollment is created | PASS – developer-confirmed |
| Cancel enrollment | HTTP 204; cancellation event is recorded | PASS – developer-confirmed |
| Unknown student | HTTP 404; no enrollment is created | PASS – developer-confirmed |
| Full section | HTTP 409; capacity is not exceeded | PASS – developer-confirmed |
| Two students competing for the last seat | One HTTP 201 and one HTTP 409; no over-enrollment | PASS – developer-confirmed |

SQL objects reused for verification:

- `v_section_summary`
- `enrollments`
- `enrollment_events`

The previously captured `enrollment_events` screenshot contained rows with `source=generator` and `dataset=performance`; those rows are historical performance-test data and are not, by themselves, evidence of the Week 07 POST/DELETE regression. The final regression status above reflects the developer's subsequent confirmation that the relevant Postman and SQL checks were completed successfully.

### 2.7 Test scope and limitations

- Unit tests prove the helper behavior on sample data; they do not alone prove the route or real PostgreSQL behavior.
- Smoke tests prove that selected read-only requests travel through Nginx and return valid JSON; they do not prove POST/DELETE or concurrency behavior.
- HTTP and SQL regression checks provide evidence for the enrollment workflow and its database effects.
- The classroom system is not a production authentication/authorization implementation.

---

## 3. AI Usage / Security

### 3.1 AI assistance used

AI assistance was used to:

- Translate the feature request into acceptance criteria and expected outputs.
- Draft and review the pure Python section-filter helper and its six unit tests.
- Help integrate the optional query parameters into the existing FastAPI route.
- Update the React data-loading flow so the checkbox sends a query parameter.
- Diagnose the initial Docker smoke-test HTTP 500 from the Backend traceback.

AI-generated suggestions were checked against the existing repository, test output, HTTP responses, Network requests, and Docker logs. The initial `course_code` tuple error was fixed at the route/argument boundary; the helper was not changed to silently accept an incorrectly typed tuple.

### 3.2 Review constraints

The following changes were not accepted as shortcuts:

- Replacing the entire `main.py` without reviewing the existing routes.
- Changing POST/DELETE semantics or removing transaction/row-locking protection.
- Hard-coding section data in React or Python.
- Changing HTTP 409 to HTTP 200 to make tests pass.
- Committing database credentials or other secrets.

### 3.3 Security

- Authentication/authorization: Not implemented in the classroom demo.
- Public deployment: Not performed; the application is used locally through Docker Compose.
- Database: Existing local CourseHub PostgreSQL database; no public database is configured.
- Secrets: `.env` and environment-specific configuration files must remain untracked and must not be included in commits or AI prompts.
- Public demo: If attempted later, it must use a separate database with fake data and Backend-side write protection until authentication/authorization is implemented.

`backend/app/demo_guard.py` was present as an untracked optional file during the earlier Git status check. It is not part of the required Week 07 implementation unless the middleware is deliberately registered, tested, and documented. Do not commit it merely because the file exists.

---

## 4. Release / Demo

### Local environment

- Repository: `coursehub-demo`
- Local path: `C:\Projects\coursehub-demo`
- Development branch: `week07-release-candidate`
- Frontend: `http://127.0.0.1:8081`
- API through Nginx: `http://127.0.0.1:8081/api`
- Health: `http://127.0.0.1:8081/api/health`
- FastAPI Swagger, when the Backend port is published: `http://127.0.0.1:8000/docs`
- Public URL: Not deployed.

### Run locally

From the repository root:

```powershell
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 backend
```

Backend tests:

```powershell
python -m pytest backend/tests -q
```

Frontend tests/build:

```powershell
cd frontend
npm test
npm run build
cd ..
```

Smoke test:

```powershell
python scripts/smoke_release.py --base-url http://127.0.0.1:8081
```

### Known limitations

- The filtering helper runs in the Backend application layer. The last inspected route also applied an availability predicate in SQL; review the final diff and document that choice accurately. No performance improvement is claimed without measurement.
- No authentication/authorization is implemented.
- The application is not deployed publicly and must not be exposed with real student data.
- The HTTP/SQL regression outcomes were confirmed by the developer; attach or retain the actual Postman and pgAdmin evidence with the submission if required by the instructor.

### Release status

- Local Backend, Frontend, Docker build and smoke checks: PASS.
- Backend tests: 9 passed, including 6 new section-filter tests.
- Frontend tests: 9 passed; production build: PASS.
- Section-filter HTTP tests: PASS, developer-confirmed.
- Enrollment/SQL regression: PASS, developer-confirmed.
- Pull Request/reviewer/CI for Week 07: To be completed and recorded after pushing the branch.
- Release tag `v0.7.0-rc1`: Not created yet.

The release candidate is ready for Git staging and Pull Request review. It should be considered integrated/released only after the Week 07 PR is reviewed, its CI checks are green, and the accepted commit is merged and tagged.