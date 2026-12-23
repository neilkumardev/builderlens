# API

Interactive schema: http://127.0.0.1:8000/docs

`web` auth is a 12-hour session JWT from login. `token` is a CLI API token (`blt_…`), which can only
upload and identify itself.

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | /auth/register, /auth/login | none | returns a session token |
| GET | /me | web or token | account and settings |
| PUT | /me/settings | web | benchmarking, experience level, retention |
| POST / DELETE | /me/api-token | web | create (shown once) or revoke |
| POST | /me/delete | web + password | delete account and all data |
| POST | /reports | web or token | upload a report (idempotent by report_id) |
| GET | /reports | web | snapshot history |
| GET / DELETE | /reports/{id} | web | one snapshot |
| POST / DELETE | /reports/{id}/share | web | create or revoke a share link |
| GET | /shared/{share_id} | none | summary without repositories, sessions or text |
| GET | /profile | web | aggregate profile |
| GET | /benchmarks?agent=&language=&experience= | web | cohort medians, withheld under 50 people |

Project-type and analysis-period segmentation are not implemented.
