# Support Tracker API guide

## Authentication
Create a DRF token for an active staff user at `/admin/authtoken/tokenproxy/` (signed in as a superuser or suitably authorized staff). Use the token in the header:

```bash
export BASE_URL="https://tracker.example.com"
export TRACKER_TOKEN="YOUR_SECRET_TOKEN"
curl -fsS "$BASE_URL/api/v1/trackers/" -H "Authorization: Token $TRACKER_TOKEN"
```

Tokens have the same access as the associated user. Keep them out of repositories and logs.

## Record fields

| UI field | JSON key | Type / rule |
|---|---|---|
| Tracker No. | tracker_no | string, required, max 80, unique, case-sensitive |
| Department | department | string, required, max 120 |
| Subject | subject | string, required, max 500 |
| Description | description | optional multiline plain text, default empty string |
| Type of Request | type_of_request | string, required, max 120 |
| Developer | developer | registered active username, required on create |
| Status | status | Open / In Progress / In UAT / Pending For Deployment / Under Discussion / On Hold / Closed / Rejected; default Open |
| External Status | external_status | optional free text, default empty string; independent of internal Status |
| Expected Prod Deployment Date | expected_prod_deployment_date | ISO date or null |
| Prod Deployment Date | prod_deployment_date | ISO date or null |
| Business Approval Date | business_approval_date | ISO date or null |
| Release Pull Request | release_pull_request | text or URL, max 500, default empty |
| Created Date | created_date | ISO date, defaults to today's app-local date |
| Owner | owner | string, required, max 150 |
| Approver Name | approver_name | optional text, max 150, default empty string |
| Estimated Hrs | estimated_hrs | optional nonnegative decimal, up to 7 whole digits and 2 decimal places; null if unknown |

Read-only fields returned: id, developer_name, inserted_at and updated_at. Do not include them in write payloads. Tracker numbers are trimmed and cannot be reassigned. For updates, omit unchanged fields; explicitly send null to clear a nullable date or an empty string to clear Description, External Status, Approver Name, or Release Pull Request. Send null to clear Estimated Hrs. Created Date is required to be a valid date if supplied.

## INSERT (new rows only)

Requires a staff token.

```bash
curl -X POST "$BASE_URL/api/v1/trackers/bulk/insert/" \
  -H "Authorization: Token $TRACKER_TOKEN" \
  -H "Content-Type: application/json" \
  --data-binary @docs/sample_bulk.json
```

Create the developer users referenced in the sample before sending; replace usernames with your actual accounts. 201 response example:
```json
{"mode":"insert","total":2,"inserted":2,"updated":0}
```

## UPDATE (existing rows only)

```bash
curl -X POST "$BASE_URL/api/v1/trackers/bulk/update/" \
  -H "Authorization: Token $TRACKER_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"records":[{"tracker_no":"ST-0001","status":"Closed","prod_deployment_date":"2026-12-21"}]}'
```

## UPSERT (insert if missing, otherwise update)

```bash
curl -X POST "$BASE_URL/api/v1/trackers/bulk/upsert/" \
  -H "Authorization: Token $TRACKER_TOKEN" \
  -H "Content-Type: application/json" \
  --data-binary @docs/sample_bulk.json
```

Existing tracker numbers can use partial records; new tracker numbers require all create-required fields. Both a bare JSON array and an object with a records array are accepted. Each request accepts 1–1,000 unique tracker numbers. The whole batch either succeeds or is rejected. Any duplicate in the input, invalid row, existing number on INSERT, or missing number on UPDATE rejects the entire batch.

Example error (HTTP 400):
```json
{
  "detail": "Batch rejected. No changes committed.",
  "errors": [
    {"row":2,"tracker_no":"ST-404","errors":{"tracker_no":"Not found."}}
  ]
}
```

Row numbers are 1-based. HTTP 409 means a conflicting write occurred; check current state and retry. There is no partial success. Split larger imports into batches; atomicity applies to each request independently, not multiple requests.

## List, search, filters and pagination

```bash
curl "$BASE_URL/api/v1/trackers/?q=payment&page=1&status=Open" \
  -H "Authorization: Token $TRACKER_TOKEN"
```

Status filters accept an exact status value (for example, `status=In%20UAT`). Dashboard and Home Open counts include Open, In Progress, In UAT, Pending For Deployment, Under Discussion and On Hold. Closed and Rejected remain separate.

Optional parameters: `q` (case-insensitive search across tracker number, subject, description, external status, department, type, developer username/name, owner, approver name and pull request), page, status, department, developer (username), mine=1, year=2026, month=12. Results include count, next, previous and results. Page size is fixed at 100; most recently inserted first. Direct lookup/patch uses the numeric id returned by list or create.

## Inline list editing

The list uses `POST /api/v1/trackers/inline-update/` with the same payload and atomic update semantics as bulk UPDATE. Staff can update any row. Non-staff developers can update only their own assigned trackers and cannot reassign them. Only changed fields plus `tracker_no` are sent. The existing integration bulk endpoints remain staff-only.

```json
{"records":[{"tracker_no":"ST-0001","status":"In Progress","approver_name":"Team Lead","estimated_hrs":"8.50"}]}
```

`GET /api/v1/trackers/filters/` returns distinct department names; `GET /api/v1/developers/` supplies developer usernames and display names. The list combines these filters with status, search, and the personal tracker filter.

## Reports

```bash
curl "$BASE_URL/api/v1/reports/dashboard/?year=2026&month=12" \
  -H "Authorization: Token $TRACKER_TOKEN"
curl "$BASE_URL/api/v1/reports/home/?year=2026" \
  -H "Authorization: Token $TRACKER_TOKEN"
```

The dashboard returns totals, today, today_date, yearly, monthly, developers, departments and year_options. Each grouping row includes label, total, open, closed and rejected. The home report returns personal totals, current_fy, fy_start, fy_end_exclusive and year_options. Filters use Created Date; today's and FY counts are independent of the selected period.
