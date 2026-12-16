# CourseHub (`coursehub-demo`)

Ứng dụng tra cứu và đăng ký lớp học phần phục vụ thực hành môn **Cơ sở dữ liệu Web và Hệ thống thông tin** (Buổi 1–7).

## Kiến trúc & luồng request

```text
Browser (http://127.0.0.1:8081)
  ├── /       → Nginx phục vụ React/Vite static build
  └── /api/*  → Nginx reverse proxy → FastAPI Backend (backend:8000)
                                        └── SQLAlchemy → PostgreSQL (host.docker.internal:5432)
```

## Cấu trúc thư mục chính

- `backend/app/`: FastAPI app (`main.py`), kết nối DB (`database.py`), schema (`schemas.py`), bộ lọc thuần Python (`section_filters.py`), guard demo chỉ đọc (`demo_guard.py`).
- `backend/tests/`: OpenAPI contract tests (`test_openapi_contract.py`), unit tests cho bộ lọc (`test_section_filters.py`), unit tests cho guard (`test_demo_guard.py`), concurrency script (`week04_concurrency_test.py`).
- `frontend/`: React + Vite UI (`src/App.jsx`, `src/api.js`, `src/components/`), cấu hình Nginx (`nginx.conf`), unit tests (`tests/api.test.mjs`).
- `database/`: SQL schema (`01_schema.sql`), seed (`02_seed.sql`), views (`04_views.sql`), migrations và script kiểm tra.
- `scripts/`: Smoke test qua Nginx (`smoke_release.py`), HTTP section API check (`check_section_api.py`), và kiểm chứng public deployment (`verify_public_demo.py`).
- `docs/`: Đặc tả tính năng (`feature_spec_week07.md`), ghi chú thực hành (`week02_notes.md` – `week07_notes.md`), và hướng dẫn Bonus Deployment (`deploy_bonus_week07.md`).
- `render.yaml` & `.github/workflows/`: CI (`ci.yml`), CD GitHub Pages (`deploy-frontend.yml`), và Monitoring định kỳ (`monitor-demo.yml`).

## Cấu hình biến môi trường

Sao chép các file mẫu trước khi chạy (tuyệt đối không commit `.env*` chứa thông tin thật):

- Backend chạy local: `backend/.env.example` → `backend/.env`
- Backend chạy Docker Compose: `backend/.env.docker.example` → `backend/.env.docker`
- Frontend dev server: `frontend/.env.example` → `frontend/.env.local`

Các biến cần thiết cho Backend: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, tùy chọn `FRONTEND_ORIGIN` (CORS) và `DEMO_READ_ONLY` (`0` mặc định, `1` để khóa các method ghi trả HTTP `403`).

## Cách chạy hệ thống

### 1. Chạy bằng Docker Compose (khuyến nghị)

Yêu cầu PostgreSQL trên máy host đang chạy và có sẵn cơ sở dữ liệu `coursehub`:

```powershell
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 backend
```

- Giao diện web: `http://127.0.0.1:8081`
- API qua Nginx: `http://127.0.0.1:8081/api`
- Swagger UI (Backend): `http://127.0.0.1:8000/docs`

### 2. Chạy phát triển local (không Docker)

Backend (từ thư mục gốc repository):

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

Frontend (từ `frontend/`):

```powershell
npm ci
npm run dev
```

## Kiểm thử

```powershell
# Backend compile + unit/contract tests
.\.venv\Scripts\python.exe -m compileall backend
.\.venv\Scripts\python.exe -m pytest backend/tests -v

# Frontend tests + production build
cd frontend
npm test
npm run build
cd ..

# Read-only smoke & section filter API checks (khi Compose đang chạy ở port 8081)
.\.venv\Scripts\python.exe scripts/smoke_release.py --base-url http://127.0.0.1:8081
.\.venv\Scripts\python.exe scripts/check_section_api.py --base-url http://127.0.0.1:8081
```

## API Endpoints chính

| Method | Path | Mô tả |
|---|---|---|
| `GET` | `/health` | Kiểm tra trạng thái API và kết nối PostgreSQL |
| `GET` | `/courses` | Danh sách học phần (hỗ trợ `?q=`) |
| `GET` | `/courses/{course_code}` | Chi tiết một học phần |
| `GET` | `/sections` | Danh sách lớp học phần; hỗ trợ `?course_code=` và `?available_only=true` |
| `GET` | `/students/{student_id}/enrollments` | Danh sách lớp đã đăng ký của sinh viên |
| `POST` | `/enrollments` | Đăng ký lớp trong transaction có `SELECT ... FOR UPDATE` (`201` / `404` / `409`) |
| `DELETE` | `/enrollments/{student_id}/{class_section_id}` | Hủy đăng ký lớp trong transaction (`204` / `404`) |

## Giới hạn bảo mật

- Hệ thống thực hành dùng mã sinh viên để chọn bộ dữ liệu demo, **chưa có authentication/authorization**.
- Không công khai bản local chứa dữ liệu thật lên Internet. Nếu dựng public demo chỉ đọc, phải dùng database dữ liệu giả riêng (`database/demo_public_init.sql`) và bật `DEMO_READ_ONLY=1` ở Backend. Xem hướng dẫn đầy đủ tại [docs/deploy_bonus_week07.md](docs/deploy_bonus_week07.md).
