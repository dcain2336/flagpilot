# SUBMIT — Toggle Wars: The Flagsmith Experimentation Hackathon (WeMakeDevs)

**Event:** Nov 26–29, 2026. Hacking starts 8 AM IST Nov 26; submissions close **8 PM IST Nov 29 (9:30 AM EST Nov 29)**.
**Track:** 02 "AI Agents and Feature Flags" — **$1,000 cash**. Entry: **FlagPilot**.
**Status:** REGISTERED 2026-11-11 (David Cain, WeMakeDevs, GCU email) — confirmation "✓ REGISTERED" on the event page (501 registered). **BUILT Nov 26, 2026** — code complete, 18/18 tests passing, end-to-end smoke test passed in mock mode. **VIDEO UPLOADED Nov 27, 2026 ~18:03 EST** — Unlisted on @davidcain3710, https://youtu.be/BA1Hgopqk4Q (2:17, title + description verified on the watch page). **NOT SUBMITTED YET** — submission form still to do before 9:30 AM EST Nov 29.
**URL:** https://www.wemakedevs.org/hackathons/flagsmith

## What was built (in this directory)

**FlagPilot** — an agent that drafts a Flagsmith experiment from a natural-language
prompt, with a human approval gate before any flag change, plus a kill-switch
rollback and a full audit log. Demo app included (fictional "Northstar Notes"
sign-up page, two onboarding variants behind the flag).

- `README.md` — run steps, live-mode setup, judging-note mapping.
- `VIDEO_SCRIPT.md` — shot-by-shot 2–3 min demo video script.
- `flagpilot/` — `planner.py`, `flagsmith_client.py` (live API + mock),
  `agent.py` (approval gate), `stats.py` (Bayesian win probability),
  `audit.py`, `server.py`, `ui.html`, `cli.py`. Python stdlib only.
- `tests/test_flagpilot.py` — 18 tests, all passing (Nov 26).
- `run_demo.py` — one-command demo launcher (`python3 run_demo.py` →
  http://127.0.0.1:8765/).
- `.env.example` — env vars for live mode (no real keys).

**Verified Nov 26, 2026 (mock mode, no key needed):** plan drafts correctly
(flag `onboarding_flow`, metric `signup_completed`, 50/50); apply-before-approve
is refused with 403; approve → apply goes live; 500 simulated visitors give
control 23/263 (8.7%) vs treatment 41/237 (17.3%), win probability 99.8%;
kill-switch rolls back; audit log records every step.

## What still needs Scott (human gates — ARC cannot do these)

1. **Flagsmith free-tier API key (optional but recommended for the video's live
   segment):** create a free account at https://app.flagsmith.com (no card),
   create a project + environment, then Organisation → API Access → Create API
   Key. Copy `.env.example` to `.env`, set `FLAGSMITH_MODE=live`,
   `FLAGSMITH_API_KEY`, `FLAGSMITH_PROJECT_ID`, `FLAGSMITH_ENVIRONMENT_KEY`.
   The live client uses the documented Management API
   (`Authorization: Api-Key <token>`) but was NOT exercised against a real
   account in the sandbox — run it once with the real key before recording.
   Mock mode demos the full flow offline if live mode is skipped.
2. **Demo video (2–3 min):** follow `VIDEO_SCRIPT.md`. Record the browser at
   http://127.0.0.1:8765/ after `rm -rf state && python3 run_demo.py`.
   Upload to YouTube (unlisted is fine) and paste the link below.
3. **GitHub repo (if the submission form asks for one):** push this directory to
   a public repo, e.g. `github.com/dcain2336/flagpilot`. Do NOT commit `.env`
   or `state/` (both are git-ignored in this directory's `.gitignore`).
4. **Submit click:** on https://www.wemakedevs.org/hackathons/flagsmith before
   **9:30 AM EST Nov 29**. Confirm the exact submission form fields on the page
   (repo URL, video URL, description) — the page's Rules/Resources tabs carry
   them. Suggested description to paste:

> FlagPilot (Track 02): an AI agent that drafts Flagsmith experiments from a
> natural-language prompt. It proposes the multivariate flag, success metric,
> and traffic split, then waits — nothing changes until a human approves the
> exact plan. After approval it creates the flag via the Flagsmith Management
> API, serves the two onboarding variants in the demo app, and reports a
> Bayesian win probability as results arrive. A one-click kill-switch rolls
> every visitor back to control, and an audit log records every proposal,
> approval, apply, and rollback. Runs offline in mock mode, or live against
> Flagsmith Cloud with one free-tier API key. Python stdlib only, no paid
> services.

## Submission steps (main agent / Scott)

1. Record the demo video per `VIDEO_SCRIPT.md` → video URL: https://youtu.be/BA1Hgopqk4Q (uploaded Nov 27 ~18:03 EST, Unlisted, @davidcain3710)
2. Push to GitHub (if required) → repo URL: _(paste here)_
3. Open https://www.wemakedevs.org/hackathons/flagsmith → submit before
   9:30 AM EST Nov 29 → paste repo URL + video URL + description above.
4. Confirm the submission shows as received on the event page.

## Registration (already done — for reference)

1. Sign in or create a free WeMakeDevs account.
2. Open https://www.wemakedevs.org/hackathons/flagsmith → click **Register now**.
3. Star Flagsmith on GitHub (bonus AirPods draw — DECLINED at registration, no star made): https://github.com/Flagsmith/flagsmith
