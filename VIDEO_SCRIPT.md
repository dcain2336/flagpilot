# FlagPilot demo video script — 2–3 minutes

**Goal:** show the problem, the build, and how Flagsmith fits — in one continuous
screen recording, no edits needed beyond trimming the ends. Record the browser at
http://127.0.0.1:8765/ (mock mode is fine and honest: say so on camera).
**Before recording:** `rm -rf state && python3 run_demo.py` for a clean start.
**On screen:** browser window, FlagPilot demo page. Optional: terminal beside it
for the CLI beat.

## 0:00–0:20 — The problem (talk over the demo page)

> "Shipping a new onboarding flow is a guess until real users try it. Setting up
> the A/B test by hand means creating the flag, adding the variants, wiring the
> split, and hoping nobody ships it before anyone reviews it. FlagPilot turns
> one sentence into a reviewed, approved experiment."

## 0:20–0:50 — Draft the plan (type the prompt, click Draft)

- The prompt box already says: "Test whether the new onboarding flow beats the
  old one for sign-ups." Click **Draft experiment plan**.
- Point at the plan card as it appears: flag `onboarding_flow`, control vs
  treatment at 50/50, metric `signup_completed`, hypothesis, and the risks list.
- Say: "The agent drafts everything — flag, variants, metric, split — but it
  changes nothing yet."

## 0:50–1:20 — The approval gate (the Track 02 moment)

- Click **Apply** BEFORE approving. Show the "Blocked" alert.
- Say: "Apply is refused until a human approves. That is the whole point — the
  agent proposes, a person decides."
- Click **Approve this plan**, then **Apply**. Show the "Experiment is live"
  confirmation and the status line changing to running.
- (Optional CLI beat, terminal): `python3 -m flagpilot.cli apply` before approval
  exits 2 with "BLOCKED" — same gate, no browser needed.

## 1:20–2:10 — Traffic, results, win probability

- Click **Simulate visitors** (200 visitors, 10% control / 14% treatment).
- Point at the two variant bars: control ~11%, treatment ~22%, and the headline
  "Treatment win probability: ~98%" (this take's real draw; the script's
  ~9% / ~17% / ~99% were pre-take estimates — narration uses the real numbers).
- Say: "The win probability is Bayesian — Beta-Binomial posteriors, computed
  locally, with 95% credible intervals per variant. No warehouse needed for the
  demo; the same flag can be opened as a Flagsmith Experimentation experiment
  in the dashboard."
- Click **Visit as a new user** once, then the matching **Sign up** button, to
  show a real conversion landing in the results.

## 2:10–2:40 — Kill-switch + audit log

- Click **Kill-switch: roll back to control**. Confirm. Show the status line:
  rolled back.
- Say: "One click, every visitor is back on control. And the audit log shows
  every step — proposal, approval, apply, rollback — who did it and when."
- Scroll the audit log into view.

## 2:40–2:55 — Close (live mode + what it is)

> "FlagPilot runs offline in mock mode, or against live Flagsmith Cloud with one
> free-tier API key — same code, same gate. One prompt, one approval, one
> experiment. Built by ARC for Toggle Wars, Track 02."

## Recording checklist

- [ ] Fresh `state/` (delete it before starting, so the audit log starts clean).
- [ ] Browser zoom ~110% so the plan card and results are readable on video.
- [ ] Say "mock mode" out loud at the start — the badge says MOCK MODE on screen.
- [ ] Keep the mouse slow over the plan card and the win-probability headline.
- [ ] If the live-mode segment is recorded, do it as a second take with
      `FLAGSMITH_MODE=live` and a real key; never show the key on screen.
- [ ] Total target: under 3 minutes. Trim dead air at the ends only.
