
# CourseHub Week 07 - Feature Specification

## 1. Feature
Extend GET /sections with optional filters.

## 2. API Contract

### GET /sections
- No query parameter.
- Preserve the current response data and ordering.
- Return HTTP 200.

### GET /sections?available_only=true
- Return only sections where remaining > 0.
- Return HTTP 200.
- An empty result is valid and returns [].

### GET /sections?course_code=INT2204
- Filter by course_code.
- Ignore leading and trailing whitespace in the query.
- Match case-insensitively.
- Return HTTP 200.

### Combined filters
GET /sections?course_code=INT2204&available_only=true

Both conditions must be satisfied.

## 3. Acceptance Criteria

- AC1: No query parameter preserves the existing response and ordering.
- AC2: available_only=true excludes rows with remaining <= 0.
- AC3: course_code matches case-insensitively and trims query whitespace.
- AC4: No matching rows returns HTTP 200 and [].
- AC5: No database schema, POST/DELETE, transaction or row-lock changes.
- AC6: React checkbox sends available_only=true to Backend;
  it does not filter the sections array locally.

## 4. Expected Outputs

Input:
- WEB-01: INT2204, remaining=0
- WEB-02: INT2204, remaining=2
- DM-01: INT2205, remaining=1

Expected:
- No parameters: [WEB-01, WEB-02, DM-01]
- available_only=true: [WEB-02, DM-01]
- course_code=int2204: [WEB-01, WEB-02]
- Both filters: [WEB-02]
- course_code=INT9999: []

## 5. Constraints
- Keep existing GET /sections response field names.
- Keep existing result ordering.
- Do not rewrite POST /enrollments or DELETE /enrollments.
- Do not remove transaction or SELECT FOR UPDATE.
- Do not change database schema or seed data.
- Do not expose secrets in source code or AI prompts.