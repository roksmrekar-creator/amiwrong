# Relocation Crew Scheduler

Connects to Outlook calendar events describing relocation jobs (move type,
volume in m³, packing difficulty, customer info) and automatically assigns
a crew of employees based on skill level, experience, physical strength,
logistics experience, driving skill and leadership skill.

## Business rules

- **Crew size** scales with job volume (~1 person per 15 m³, minimum 2,
  capped at 8) and grows by one more for difficulty 4-5 jobs.
- **Minimum packaging skill** required to comfortably staff a job scales
  with packing difficulty.
- **Students** (`role: "student"`) can never be the driver or team leader,
  and are scored/ranked using **only** years of experience, physical
  strength and logistics experience — packaging skill, driving skill and
  leadership skill are never collected or used for them.
- **Outsourced staff** (`employment_type: "outsourced"`) are eligible for
  every role including driver/leader. When two candidates score equally,
  in-house staff is preferred.
- An employee already booked on a time-overlapping job within the same run
  is excluded from later jobs, so nobody gets double-booked.

## Setup

```bash
pip install -r requirements.txt
```

### Try it without any Outlook setup

```bash
python -m relocation_scheduler.cli --demo
```

This runs the full pipeline (parse → assign) against `data/sample_events.json`
and `data/employees.json`, printing a crew assignment per job.

### Connect to real Outlook calendars

Register an app in Azure AD (Entra ID) and set:

| Env var | Purpose |
|---|---|
| `OUTLOOK_CLIENT_ID` | Application (client) ID |
| `OUTLOOK_TENANT_ID` | Directory (tenant) ID |
| `OUTLOOK_CLIENT_SECRET` | *(optional)* client secret, for app-only auth against a shared mailbox |
| `OUTLOOK_MAILBOX` | *(optional)* user principal id of the mailbox to read (required for app-only auth) |
| `MSAL_TOKEN_CACHE_PATH` | *(optional)* where to cache the delegated auth token, default `.msal_token_cache.json` |

Two auth modes:

- **Delegated (device code)**: set only `OUTLOOK_CLIENT_ID`/`OUTLOOK_TENANT_ID`.
  Grant the app the delegated `Calendars.Read` permission. On first run you'll
  be shown a code to enter at https://microsoft.com/devicelogin.
- **App-only (client credentials)**: also set `OUTLOOK_CLIENT_SECRET` and
  `OUTLOOK_MAILBOX`. Grant the app the **application** `Calendars.Read`
  permission with admin consent, scoped to the relevant mailbox.

Then run:

```bash
python -m relocation_scheduler.cli --employees data/employees.json --days 14
```

## Event format

The scheduler expects the event body to contain simple `Label: value` lines
(plain text or HTML), e.g.:

```
Relocation Type: Residential
Volume: 25 m3
Packing Difficulty: 4
Customer: John Doe
Customer Phone: +1 555 0100
Customer Address: 12 Example St
Notes: Fragile piano on 2nd floor, no elevator
```

Recognized relocation types: `residential`, `office`, `international`,
`specialty`, `storage` — anything else falls back to `other`. Events missing
any of relocation type, volume, packing difficulty or customer name are
skipped with a warning rather than failing the whole run.

## Employee roster format

`data/employees.json` is a JSON array; see that file for an example. Skill
fields (`packaging_skill`, `physical_strength`, `logistics_experience`,
`driving_skill`, `leadership_skill`) are 1-5. Students only need
`physical_strength` and `logistics_experience` — any `packaging_skill`,
`driving_skill` or `leadership_skill` supplied for a student is ignored and
cleared, since students are never rated or eligible on those.

## Running tests

```bash
pip install -r requirements-dev.txt
pytest
```
