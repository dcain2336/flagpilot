# FlagPilot — Track 02, Toggle Wars (WeMakeDevs × Flagsmith)

**Event:** Nov 26–29, 2026. Submissions close **8 PM IST Nov 29 = 9:30 AM EST Nov 29.**
**Track:** 02 "AI Agents and Feature Flags" — $1,000 cash prize.
**Registered:** David Cain, WeMakeDevs, GCU email (Nov 11, 2026).

## What it is

An agent that sets up Flagsmith experiments from a natural-language prompt — with a
**human approval gate before any flag change**. Nothing changes in Flagsmith until a
human approves the exact plan. After approval, the agent creates the multivariate
flag, variants, and traffic split via the Flagsmith API, and a kill-switch rolls
everything back to control in one click. Every proposed and applied change is
written to an audit log.

```
prompt → draft plan → HUMAN APPROVES → flag created → traffic splits
→ Bayesian win probability → winner rolls out / kill-switch rolls back
```

This is ARC's deployment discipline (council-gated deploys, kill-switches, audit
trail) applied to feature flags — exactly what Track 02's judging notes ask for:
"Flagsmith CLI, API or MCP server; saves real time; a human approves changes;
clear output."

## Run the demo (2 minutes, no key needed)

Mock mode is the default: it simulates the Flagsmith API locally, so the demo runs
fully offline. No account, no key, no spending.

```bash
cd toggle-wars-flagsmith
python3 run_demo.py            # starts http://127.0.0.1:8765/
```

Then in the browser:

1. **Ask for an experiment** — the prompt box is pre-filled with
   "Test whether the new onboarding flow beats the old one for sign-ups."
   Click **Draft experiment plan**.
2. **Approve it** — read the plan card (flag, variants, metric, risks), then click
   **Approve this plan**. Try **Apply** first if you like: it is blocked with a
   403 until approval — that is the gate working.
3. **Apply it** — the flag is created and the experiment goes live.
4. **Simulate visitors** — 200 visitors at 10% control / 14% treatment, or change
   the rates. Watch the win probability and per-variant rates update.
5. **Kill-switch** — one click rolls every visitor back to control.
6. **Audit log** — every proposal, approval, apply, and rollback, in order.

### CLI (same flow, no browser)

```bash
python3 -m flagpilot.cli plan "Test whether the new onboarding flow beats the old one for sign-ups."
python3 -m flagpilot.cli apply --plan-id plan-1        # BLOCKED: not approved yet
python3 -m flagpilot.cli approve --plan-id plan-1 --approver Scott
python3 -m flagpilot.cli apply --plan-id plan-1        # creates the flag, experiment live
python3 -m flagpilot.cli results
python3 -m flagpilot.cli killswitch                    # roll back to control
python3 -m flagpilot.cli serve                         # or start the web demo
```

### Tests

```bash
python3 -m unittest discover -s tests -v   # 18 tests, stdlib only
```

## Files

| File | What it does |
|---|---|
| `flagpilot/planner.py` | Prompt → draft plan: metric, variants, split, hypothesis, risks |
| `flagpilot/flagsmith_client.py` | Live Management API client + mock client (same interface) |
| `flagpilot/agent.py` | Orchestrator: propose → approve → apply → kill-switch; assignment + results |
| `flagpilot/stats.py` | Bayesian win probability + expected lift (Beta-Binomial Monte Carlo) |
| `flagpilot/audit.py` | Append-only JSONL audit log |
| `flagpilot/server.py` | Stdlib-only demo web server + JSON API |
| `flagpilot/ui.html` | The demo page: plan card, two onboarding variants, results, audit log |
| `flagpilot/cli.py` | Command-line interface for the same flow |
| `run_demo.py` | One-command demo launcher |
| `tests/test_flagpilot.py` | 18 unit + end-to-end tests |
| `.env.example` | Environment variables for live mode (no real keys) |
| `VIDEO_SCRIPT.md` | Shot-by-shot 2–3 minute demo video script |
| `SUBMIT.md` | Exact submission steps for the main agent / Scott |

State lives in `state/` (created on first run): `pending_plan.json`,
`experiment.json`, `results.json`, `mock_flagsmith.json`, `audit.jsonl`.
Delete `state/` to reset the demo.

## Live mode (one step: paste a free-tier API key)

1. Create a **free Flagsmith Cloud account** at https://app.flagsmith.com
   (no card required for the free tier).
2. Create a project and an environment (e.g. "FlagPilot demo").
3. Organisation name → **API Access** → **Create API Key** (Organisation API token).
4. Copy `.env.example` to `.env` and fill in:
   - `FLAGSMITH_MODE=live`
   - `FLAGSMITH_API_KEY=<the token>` (never commit it, never print it)
   - `FLAGSMITH_PROJECT_ID=<numeric project id>`
   - `FLAGSMITH_ENVIRONMENT_KEY=<environment key>`
5. Start the demo the same way: `python3 run_demo.py`. The badge reads LIVE MODE.

Live mode uses the documented Flagsmith Management API
(`https://api.flagsmith.com`, `Authorization: Api-Key <token>`):

- `POST /api/v1/projects/{project_id}/features/` — create the flag
- `POST /api/v1/features/{feature_id}/mv-options/` — add each variant
- `GET /api/v1/environments/{environment_key}/featurestates/` — find the flag state
- `PUT /api/v1/features/featurestates/{state_id}/` — set weights / kill-switch

Caveats, stated honestly:

- The **live client paths are the documented Management API endpoints**, but they
  were not exercised against a real Flagsmith account in this sandbox (no account
  was created — that step is Scott's). Run once with a real key before recording
  the video's live-mode segment; if an endpoint shape differs, the error is
  printed verbatim and the mock mode still demos the full flow.
- Flagsmith **Experimentation** (the built-in Bayesian engine + warehouse) is in
  beta and may not be on the free tier. FlagPilot does not depend on it: the flag,
  variants, and split are created through the Management API, and the win
  probability is computed locally by `stats.py` from the events the demo records.
  If Experimentation is available on the account, the same flag can be opened as
  an experiment in the dashboard with no code change.

## How the pieces map to the judging notes

| Judging note | Where it lives |
|---|---|
| Flagsmith API use | `flagsmith_client.py` (live) + mock with the same interface |
| Saves real time | One prompt replaces manual flag + variant + split setup |
| A human approves changes | `agent.apply()` refuses unapproved plans (403 in the API, exit 2 in the CLI); approval is recorded with the approver's name |
| Clear output | Plan card, results panel with win probability + 95% credible intervals, audit log |

## Design notes

- **Dependency-light:** Python 3 standard library only. No pip installs, no build
  step, no database. The demo runs on any machine with Python 3.8+.
- **Deterministic assignment:** visitors are bucketed by SHA-256 of
  `flag_name:identity`, so the same visitor always sees the same variant.
- **Original work:** all code written for this entry. Every line carries a
  plain-English comment (Scott's rule).
- **No EOD / weapons / tactical content anywhere.** The demo product is a fictional
  note-taking app ("Northstar Notes") sign-up page.
