-- CourseHub Public Demo Initialization (100% synthetic fake data)
-- Safe to re-run in Supabase SQL Editor on a SEPARATE public demo database.
-- Do NOT run against a database containing real student records.

BEGIN;

CREATE TABLE IF NOT EXISTS students (
    id VARCHAR(8) NOT NULL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    major VARCHAR(20) NOT NULL,
    email VARCHAR(120) NOT NULL,
    CONSTRAINT uq_students_email UNIQUE (email),
    CONSTRAINT ck_students_id CHECK (length(id) = 8),
    CONSTRAINT ck_students_name CHECK (trim(name) <> '')
);

CREATE TABLE IF NOT EXISTS courses (
    code VARCHAR(10) NOT NULL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    credits INTEGER NOT NULL,
    CONSTRAINT ck_courses_credits CHECK (credits BETWEEN 1 AND 6)
);

CREATE TABLE IF NOT EXISTS semesters (
    code VARCHAR(10) NOT NULL PRIMARY KEY,
    name VARCHAR(80) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    CONSTRAINT ck_semesters_dates CHECK (end_date >= start_date)
);

CREATE TABLE IF NOT EXISTS lecturers (
    id VARCHAR(10) NOT NULL PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE IF NOT EXISTS class_sections (
    id VARCHAR(20) NOT NULL PRIMARY KEY,
    course_code VARCHAR(10) NOT NULL REFERENCES courses(code),
    semester_code VARCHAR(10) NOT NULL REFERENCES semesters(code),
    lecturer_id VARCHAR(10) NOT NULL REFERENCES lecturers(id),
    capacity INTEGER NOT NULL,
    CONSTRAINT ck_sections_capacity CHECK (capacity > 0)
);

CREATE TABLE IF NOT EXISTS enrollments (
    student_id VARCHAR(8) NOT NULL REFERENCES students(id),
    class_section_id VARCHAR(20) NOT NULL REFERENCES class_sections(id),
    registered_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_enrollments PRIMARY KEY (student_id, class_section_id)
);

CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(50) NOT NULL PRIMARY KEY,
    description VARCHAR(200) NOT NULL,
    applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS enrollment_events (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id VARCHAR(8) NOT NULL REFERENCES students(id),
    class_section_id VARCHAR(20) NOT NULL REFERENCES class_sections(id),
    event_type VARCHAR(20) NOT NULL,
    source VARCHAR(20) NOT NULL DEFAULT 'api',
    dataset VARCHAR(20) NOT NULL DEFAULT 'demo',
    occurred_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT ck_enrollment_events_type CHECK (event_type IN ('CREATED', 'CANCELLED')),
    CONSTRAINT ck_enrollment_events_dataset CHECK (dataset IN ('demo', 'performance'))
);

CREATE OR REPLACE VIEW v_section_summary AS
SELECT
    cs.id AS class_id,
    cs.course_code,
    cs.capacity,
    COUNT(e.student_id) AS enrolled,
    cs.capacity - COUNT(e.student_id) AS remaining
FROM class_sections AS cs
LEFT JOIN enrollments AS e
    ON e.class_section_id = cs.id
GROUP BY cs.id, cs.course_code, cs.capacity;

-- Synthetic demo data only (no real student PII)
INSERT INTO students (id, name, major, email) VALUES
    ('22000001', 'Demo Student 01', 'KHDL', 'demo01@example.invalid'),
    ('22000002', 'Demo Student 02', 'KHDL', 'demo02@example.invalid'),
    ('22000003', 'Demo Student 03', 'KHDL', 'demo03@example.invalid'),
    ('22000004', 'Demo Student 04', 'KHDL', 'demo04@example.invalid')
ON CONFLICT (id) DO NOTHING;

INSERT INTO courses (code, name, credits) VALUES
    ('INT2204', 'Co so du lieu Web va he thong thong tin', 3),
    ('INT2205', 'Khai pha du lieu', 3),
    ('INT2206', 'Lap trinh Python', 2)
ON CONFLICT (code) DO NOTHING;

INSERT INTO semesters (code, name, start_date, end_date) VALUES
    ('2026-1', 'Hoc ky I - 2026 (Demo)', '2026-09-01', '2027-01-31')
ON CONFLICT (code) DO NOTHING;

INSERT INTO lecturers (id, name) VALUES
    ('GV01', 'Demo Lecturer 01'),
    ('GV02', 'Demo Lecturer 02')
ON CONFLICT (id) DO NOTHING;

INSERT INTO class_sections (id, course_code, semester_code, lecturer_id, capacity) VALUES
    ('WEB-01', 'INT2204', '2026-1', 'GV01', 3),
    ('WEB-02', 'INT2204', '2026-1', 'GV01', 2),
    ('DM-01', 'INT2205', '2026-1', 'GV02', 2),
    ('PY-01', 'INT2206', '2026-1', 'GV02', 2),
    ('RACE-01', 'INT2204', '2026-1', 'GV01', 1)
ON CONFLICT (id) DO NOTHING;

-- Keep DM-01 full (remaining=0) and other sections available for filter demos
INSERT INTO enrollments (student_id, class_section_id) VALUES
    ('22000001', 'WEB-01'),
    ('22000002', 'WEB-01'),
    ('22000001', 'DM-01'),
    ('22000003', 'DM-01'),
    ('22000003', 'PY-01')
ON CONFLICT (student_id, class_section_id) DO NOTHING;

INSERT INTO schema_migrations (version, description) VALUES
    ('001', 'Add enrollment event audit table')
ON CONFLICT (version) DO NOTHING;

COMMIT;
