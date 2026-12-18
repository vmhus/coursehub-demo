# CourseHub Week 07 – Bonus Deployment (+5 điểm)

Tài liệu hướng dẫn triển khai public demo miễn phí, lặp lại được và an toàn cho CourseHub theo kiến trúc **hai origin HTTPS** (Mục XIII tài liệu Buổi 7):

```text
Browser
  │
  ├──(HTTPS GET HTML/JS/CSS)──▶ GitHub Pages (https://vmhus.github.io/coursehub-demo/)
  │                                  [VITE_API_BASE_URL + VITE_BASE_PATH=/coursehub-demo/]
  │
  └──(HTTPS CORS API calls)───▶ Render Web Service (FastAPI + uvicorn)
                                     [DEMO_READ_ONLY=1, DB_SSLMODE=require, FRONTEND_ORIGIN]
                                     │
                                     └──(PostgreSQL TLS)──▶ Supabase PostgreSQL (Demo DB riêng, dữ liệu giả)
```

---

## 1. Đối chiếu tiêu chí chấm Bonus (+5 điểm)

| Hạng mục | Điểm tối đa | Hiện thực trong repo |
|---|---:|---|
| URL HTTPS public hoạt động; data demo giả; luồng GET từ Frontend đến API thật, có logs & hướng dẫn chạy | +3 | `database/demo_public_init.sql` (100% dữ liệu giả), `backend/app/database.py` (`DATABASE_URL` + TLS), `frontend/vite.config.js` (`VITE_BASE_PATH`), hướng dẫn chi tiết bên dưới |
| CI/CD hoặc quy trình deploy lặp lại được, gắn commit/release và có bằng chứng rollback/rủi ro | +1 | `render.yaml` (Render Blueprint auto-deploy từ `main`), `.github/workflows/deploy-frontend.yml` (GitHub Pages CD theo commit/release), Runbook rollback ở Mục 4 |
| Kiểm chứng kỹ thuật nâng cao: monitoring / kiểm soát public read-only / CORS chặt chẽ | +1 | `DEMO_READ_ONLY=1` (`demo_read_only_guard` trả `403`), CORS whitelist (`build_cors_origins`, cấm `*`), `scripts/verify_public_demo.py`, `.github/workflows/monitor-demo.yml` (cron mỗi 6 giờ) |

---

## 2. Hướng dẫn triển khai từng bước (Supabase + Render + GitHub Pages)

### Bước 1: Khởi tạo Database demo riêng trên Supabase (dữ liệu giả)

1. Mở project Supabase demo (tuyệt đối **không** dùng database chứa dữ liệu sinh viên thật).
2. Vào **SQL Editor**, copy và chạy toàn bộ nội dung file `database/demo_public_init.sql`.
   - Script tạo lại đầy đủ bảng, `v_section_summary`, `enrollment_events`, `schema_migrations` và chèn dữ liệu giả (`Demo Student 01..04`, email `@example.invalid`, 5 lớp `WEB-01`, `WEB-02`, `DM-01` hết chỗ, `PY-01`, `RACE-01`).
   - Có thể chạy lại an toàn (`IF NOT EXISTS`, `ON CONFLICT DO NOTHING`).
3. Vào **Project Settings → Database → Connection string** và chọn tab **Session pooler** (cổng `5432`, host dạng `aws-0-<region>.pooler.supabase.com`).
   - *Lưu ý hạ tầng:* Direct DB host của Supabase mặc định ưu tiên IPv6; Render Free Tier kết nối IPv4 ổn định nhất qua **Session Pooler URI**.
   - **Không** commit URI này vào Git hoặc đặt vào bất kỳ biến `VITE_*` nào.

### Bước 2: Deploy FastAPI Backend lên Render (Free Tier)

1. Đăng nhập Render → **New + → Blueprint** (hoặc **Web Service**) và kết nối repository `vmhus/coursehub-demo` (nhánh `main`).
2. Nếu tạo Blueprint từ `render.yaml`, các thiết lập sau đã được khai báo sẵn:
   - Build command: `pip install -r backend/requirements.txt`
   - Start command: `python -m uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
   - Health check path: `/health`
   - Environment variables:
     - `PYTHON_VERSION=3.11.9`
     - `DEMO_READ_ONLY=1`
     - `DB_SSLMODE=require`
     - `FRONTEND_ORIGIN=https://vmhus.github.io`
3. Nhập biến bí mật `DATABASE_URL` (Session Pooler URI từ Supabase) trực tiếp trong màn hình Environment của Render.
4. Chờ deploy xong, kiểm tra:
   - Logs trên Render có `Application startup complete.` và không có traceback.
   - `GET https://<render-service>.onrender.com/health` trả `{"status":"ok","database":"connected"}`.
   - `GET https://<render-service>.onrender.com/sections?available_only=true` trả JSON danh sách lớp còn chỗ.

### Bước 3: Bật GitHub Pages & cấu hình biến CI/CD trên GitHub

1. Trên GitHub repo `vmhus/coursehub-demo`: vào **Settings → Pages** → **Build and deployment → Source** chọn **GitHub Actions**.
2. Vào **Settings → Secrets and variables → Actions → Variables** và thêm 2 Repository Variables (không phải secret vì đây là URL công khai):
   - `PUBLIC_API_BASE_URL`: URL HTTPS của Render (ví dụ `https://coursehub-demo-api.onrender.com`, không có `/` cuối).
   - `PUBLIC_FRONTEND_URL`: `https://vmhus.github.io/coursehub-demo/`
3. Vào tab **Actions**:
   - Chạy workflow **Deploy Frontend (GitHub Pages)** (hoặc tự động chạy khi push/release trên `main`).
   - Workflow tự chạy `npm ci`, `npm test`, `npm run build` với `VITE_BASE_PATH=/coursehub-demo/` và `VITE_API_BASE_URL=<PUBLIC_API_BASE_URL>`, sau đó publish lên GitHub Pages.

### Bước 4: Kiểm chứng tự động & Monitoring

Chạy kiểm chứng toàn diện từ máy local hoặc qua workflow **Monitor Public Demo** (`.github/workflows/monitor-demo.yml`, tự động chạy mỗi 6 giờ):

```powershell
.\.venv\Scripts\python.exe scripts/verify_public_demo.py `
  --api-url https://<render-service>.onrender.com `
  --frontend-url https://vmhus.github.io/coursehub-demo/ `
  --timeout 60
```

Script kiểm tra:
1. Cả API và Frontend bắt buộc dùng `https://`.
2. `/health` phản hồi `200` (`{"status": "ok", "database": "connected"}`) trong ngưỡng cold start (`60s`).
3. Các endpoint `GET /sections`, `available_only=true`, `course_code=%20int2204%20`, `INT9999` (`[]`), và kết hợp hoạt động đúng.
4. `POST /enrollments` và `DELETE /enrollments/22000004/WEB-01` bị chặn tại Backend với **HTTP `403`** (`{"detail": "Public demo: read-only mode"}`).
5. Header `Access-Control-Allow-Origin` khớp chính xác `https://vmhus.github.io` (không dùng `*`).
6. Frontend trả HTTP `200` và chứa `<div id="root">`.

Kiểm tra nhanh bằng `curl` / PowerShell (kỳ vọng `403` dù gọi trực tiếp không qua trình duyệt):

```powershell
curl.exe -i -X POST https://<render-service>.onrender.com/enrollments `
  -H "Content-Type: application/json" `
  -d "{\"student_id\":\"22000004\",\"class_section_id\":\"WEB-01\"}"
```

---

## 3. Rà soát bảo mật & Endpoint GET

| Thành phần / Endpoint | Kiểm soát đã áp dụng | Dữ liệu trả về |
|---|---|---|
| `GET /health` | Chỉ kiểm tra `SELECT 1`, không lộ connection string hay stack trace | `{"status": "ok", "database": "connected"}` |
| `GET /courses`, `GET /courses/{code}` | Dữ liệu môn học công khai giả lập | Mã, tên, số tín chỉ |
| `GET /sections` | Parameter filter qua Python helper `filter_sections`; không SQL string concatenation | `class_id`, `course_code`, `capacity`, `enrolled`, `remaining` |
| `GET /students/{id}/enrollments` | Chỉ phục vụ dữ liệu demo (`Demo Student 01..04`); không trả email hay SĐT | `student_id`, `student_name` (giả), `class_section_id`, `course_code`, `course_name`, `registered_at` |
| `POST /enrollments`, `DELETE /enrollments/...` | Khóa hoàn toàn bằng `demo_read_only_guard` (`DEMO_READ_ONLY=1` → HTTP `403`) | `{"detail": "Public demo: read-only mode"}` |
| CORS (`CORSMiddleware`) | Chỉ cho phép origin trong `FRONTEND_ORIGIN`; code chủ động từ chối `"*"` | `Access-Control-Allow-Origin: https://vmhus.github.io` |
| Kết nối DB & Bí mật | TLS (`DB_SSLMODE=require`), `DATABASE_URL` lưu ở Render Env; không có password trong Git hoặc `VITE_*` | Không lộ secret |

---

## 4. Truy vết CI/CD, Rollback & Xử lý sự cố

### Truy vết commit / release
- Backend (Render) tự deploy từ nhánh `main` (`render.yaml` → `branch: main`, `autoDeploy: true`), mỗi lần deploy gắn liền với commit SHA trên Render Dashboard.
- Frontend (GitHub Pages) deploy qua `.github/workflows/deploy-frontend.yml` khi push `main` hoặc publish GitHub Release, gắn chặt `VITE_API_BASE_URL` lúc build.

### Quy trình Rollback
1. **Rollback Backend (Render):** Vào Render Dashboard → Service `coursehub-demo-api` → **Events / Deploys** → chọn deploy ổn định trước đó → bấm **Rollback to this deploy** (hoặc `git revert <commit>` trên `main`).
2. **Rollback Frontend (GitHub Pages):** `git revert <commit>` và push lên `main`, hoặc mở workflow run `Deploy Frontend (GitHub Pages)` của commit ổn định trước đó trên GitHub Actions và chọn **Re-run all jobs**.
3. **Ngắt khẩn cấp / Thu hồi khi có sự cố:**
   - Bật ngay `DEMO_READ_ONLY=1` (nếu vô tình tắt) hoặc **Suspend Web Service** trên Render.
   - Đổi mật khẩu database user trên Supabase (**Reset database password**) và cập nhật lại `DATABASE_URL` trên Render.
   - Chạy lại `database/demo_public_init.sql` nếu cần khôi phục trạng thái demo sạch.

---

## 5. Giới hạn Free Tier & Câu hỏi bảo vệ (Mục XIII.3)

| Câu hỏi bảo vệ | Trả lời kỹ thuật cho kiến trúc này |
|---|---|
| **Frontend static:** Build command, nơi chứa `dist`, API URL được nhúng lúc nào? | `npm ci && npm run build` trong `frontend/` với `VITE_BASE_PATH=/coursehub-demo/` và `VITE_API_BASE_URL`; xuất ra `frontend/dist`. Vì Vite thay thế `import.meta.env.VITE_*` tại **thời điểm build** (compile-time), đổi URL API bắt buộc phải chạy lại `npm run build` / workflow GitHub Pages. |
| **Backend FastAPI:** Startup command, port, logs, TLS, cold start, secret manager? | `python -m uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT` (working directory ở root repo để import `backend.app.main`). Render cấp HTTPS/TLS tự động ở edge và truyền `$PORT`. Render Free Tier sẽ **sleep sau ~15 phút không có traffic**, gây cold start ~30–50s ở request đầu tiên; filesystem là tạm (ephemeral). Secrets lưu trong Render Environment Variables. |
| **PostgreSQL demo:** Vị trí, tên DB, migration/seed, backup, hạn mức? | Tách riêng trên **Supabase Free** (`postgres` qua Session Pooler port `5432`, `DB_SSLMODE=require`), khởi tạo bằng `database/demo_public_init.sql` với dữ liệu giả. Supabase Free có thể **tạm dừng (pause) project sau 7 ngày không hoạt động**; chỉ dùng cho demo giả lập, không lưu dữ liệu quan trọng. |
| **Domain / HTTPS:** Cấp sẵn hay tự cấu hình? Có mixed-content không? | Dùng subdomain HTTPS cấp sẵn của GitHub Pages (`https://vmhus.github.io/coursehub-demo/`) và Render (`https://*.onrender.com`). Cả hai đều dùng `https://` nên trình duyệt **không bị lỗi mixed-content**. |
| **Bảo mật demo:** Có dữ liệu thật? Chặn POST/DELETE từ server chưa? GET nào nhạy cảm? | Không có dữ liệu thật (chỉ `Demo Student 01..04`, email `@example.invalid`). Backend chặn mọi phương thức ngoài `GET/HEAD/OPTIONS` bằng middleware `demo_read_only_guard` (`DEMO_READ_ONLY=1` → `403`), độc lập với CORS và UI. Endpoint `GET /students/{id}/enrollments` chỉ trả tên demo và lớp đã đăng ký, không trả email. |

---

## 6. Trạng thái & Bằng chứng URL thực tế (đã triển khai & kiểm chứng)

- **PR & Release:**
  - PR #5 (`week07-release-candidate` → `main`): `https://github.com/vmhus/coursehub-demo/pull/5` (review comment `#issuecomment-7765602127`, merged tại commit `5d5f3d4`; `CourseHub CI` run `49763451371`: `backend`, `frontend`, `docker` PASS).
  - Pre-release `CourseHub v0.7.0-rc2`: `https://github.com/vmhus/coursehub-demo/releases/tag/v0.7.0-rc2`.
- **Public Frontend URL (GitHub Pages):** `https://vmhus.github.io/coursehub-demo/`
  - Workflow `Deploy Frontend (GitHub Pages)` (run #3): `https://github.com/vmhus/coursehub-demo/actions/runs/50255492272` (`build` + `deploy` PASS).
- **Public API URL (Render):** `https://coursehub-demo-api.onrender.com`
  - Deploy `dep-dcie1ssipgvc738pplig` (`Live`, `DEMO_READ_ONLY=1`, `DB_SSLMODE=require`, `FRONTEND_ORIGIN=https://vmhus.github.io`).
  - `/health`: `{"status":"ok","database":"connected"}` (HTTP `200`); `/sections`: trả 5 lớp demo JSON.
- **Supabase Demo DB:** `coursehub-demo-db` (project ref `qsklckxjjxbmdbohejcy`), khởi tạo bằng `database/demo_public_init.sql` (100% dữ liệu giả; `v_section_summary` xác nhận 5 lớp: `DM-01` remaining=`0`, `PY-01` remaining=`1`, `RACE-01` remaining=`1`, `WEB-01` remaining=`1`, `WEB-02` remaining=`2`).
- **GitHub Actions Monitoring (`monitor-demo.yml`):** Run #6 `https://github.com/vmhus/coursehub-demo/actions/runs/50255703693` (`Success`, `ALL PUBLIC DEMO CHECKS PASSED`).
- **Kiểm chứng UI trên `https://vmhus.github.io/coursehub-demo/`:** Tải đủ 5 lớp demo, bật checkbox "Chỉ hiện lớp còn chỗ" lọc còn 4 lớp (`DM-01` bị loại), bấm "Đăng ký" trên `WEB-01` hiển thị cảnh báo `HTTP 403: Public demo: read-only mode`.
- **Kết quả `scripts/verify_public_demo.py` (chạy trực tiếp tới URL HTTPS công khai):**

```text
PASS GET /health (HTTP 200, 1639 ms, attempt 1)
PASS GET /sections (HTTP 200, 5 rows, 938 ms)
PASS GET /sections?available_only=true (HTTP 200, 4 rows, 1328 ms)
PASS GET /sections?course_code=%20int2204%20 (HTTP 200, 3 rows, 858 ms)
PASS GET /sections?course_code=INT9999 (HTTP 200, [], 860 ms)
PASS GET /sections?course_code=INT2204&available_only=true (HTTP 200, 3 rows, 936 ms)
PASS POST /enrollments blocked with HTTP 403 (DEMO_READ_ONLY=1)
PASS DELETE /enrollments blocked with HTTP 403 (DEMO_READ_ONLY=1)
PASS CORS Access-Control-Allow-Origin matches https://vmhus.github.io (not '*')
PASS GET https://vmhus.github.io/coursehub-demo (HTTP 200, React root detected)

ALL PUBLIC DEMO CHECKS PASSED
```
