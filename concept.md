# Concept — Toggle Wars: The Flagsmith Experimentation Hackathon (WeMakeDevs)

**Event:** Nov 26–29, 2026 (hacking starts 8 AM IST Nov 26; submissions close 8 PM IST Nov 29 = 9:30 AM EST Nov 29)
**Format:** Online, free, solo or team, worldwide. Register with a free WeMakeDevs account on the event page.
**URL:** https://www.wemakedevs.org/hackathons/flagsmith
**Prizes:** Track 01 "Test Something Real" $2,000 cash; Track 02 "AI Agents and Feature Flags" $1,000 cash; Track 03 "Build on Open Source Flagsmith" PS5 + GTA 6 bundle; bonus AirPods for one random GitHub star of Flagsmith.
**Verified live 2026-11-11** on the official WeMakeDevs page + organizer LinkedIn (Nov 8–9). No government-affiliation exclusion seen.

## Concept: "FlagPilot" — Track 02 (primary)

An agent that sets up Flagsmith experiments from a natural-language prompt, with a **human approval gate before any flag change** — the ARC mesh's council-gate pattern, applied to feature flags.

- User: "Test whether the new onboarding flow beats the old one for sign-ups."
- Agent: drafts the multivariate flag, picks the success metric (sign-up event), proposes the traffic split, and presents the plan for human approval. Nothing changes until approved.
- After approval: agent creates the flag + metric + experiment via the Flagsmith API/CLI/MCP server, wires the code into the app, and reports the win probability as results come in.
- Kill-switch: one command rolls the experiment back and restores the control variant.

**Why it fits:** Track 02's own judging notes are "Flagsmith CLI, API or MCP server; saves real time; a human approves changes; clear output." That is a verbatim description of ARC's deployment discipline (council-gated deploys, kill-switches, audit trail). Reuse: the mesh's approval-gate + audit-log patterns; the red-cell eval harness for the demo's "what could go wrong" section.

**Demo plan (2–3 min video):** prompt → plan → human approves → experiment live → traffic splits → Flagsmith shows win probability → winner rolls out via the same flag. One real A/B comparison, end to end, on a small demo app.

## Fallback: Track 01 "Test Something Real"
Run a real A/B test with Flagsmith Experimentation on an existing ARC surface (e.g. two variants of a dashboard card or onboarding step), with a clear question, versions behind a flag, a metric from real events, and results explained. Only if Track 02 stalls — do not split the 4-day build across both tracks.

## Build window
- Nov 26–29, 2026 (4 days). Prep before Nov 26: Flagsmith Cloud free account, read the setup-prompt docs, pick the demo app. No building the submission before the window opens (standard hackathon rule — check the event rules tab at registration).
- Registration: free WeMakeDevs account → Register now on the event page. Spots are limited — register before Nov 26.

## Submission requirements (confirm on the event page at registration)
- Project built with Flagsmith as a core part; demo video showing the problem, the build, and how Flagsmith fits.
- Track 02 judging: CLI/API/MCP use, real time saved, human approval step, clear output.

## DemonRoute idea pass (2026-11-11, logged per standing step)
Prompt: FlagPilot angles for Track 02. Returned 4 angles: (1) ARC council-gated deploy + audit-trail integration via Flagsmith API; (2) live demo with dynamic toggles adjusting in real time on user feedback; (3) CLI integration for real-time efficiency; (4) human approval gateway before any flag change. Quality judged later by periodic blind review — no score assigned now. Angles 1 + 4 reinforce the concept's core (approval gate + audit trail); angle 2 is a demo-flourish candidate only.
