# FlagPilot demo video — build checkpoint

## Step 1 — 2026-11-27 ~15:25 EST — DONE
- Read VIDEO_SCRIPT.md + SUBMIT.md in full.
- Tooling: ffmpeg 8.1.2 present; Playwright Chromium cached (chrome-headless-shell 153.0.8010.12); no Python playwright/websocket libs, no node playwright. Plan: pure-stdlib Python WebSocket CDP client + chrome-headless-shell screencast (real continuous screen recording).
- Voice: Aria (avocado_v2:MAI_01) — "Feminine, American, Friendly, Warm". NOT Scott's voice clone, per his instruction.
- Work dir: ~/workspace/goals/hackathon-entry-campaign/files/toggle-wars-flagsmith/video-build/
- Next: start demo server fresh, synthesize 6 narration segments, measure durations.

## Step 2 — 2026-11-27 ~15:30 EST — DONE
- Demo server running fresh: mock mode, clean state, audit 0.
- Narration synthesized with Aria (avocado_v2:MAI_01): seg1 22.51s, seg2 23.04s, seg3 16.99s, seg4 27.67s, seg5 10.03s, seg6 13.85s. Total 114.10s.
- Visual timeline planned (title 3s + beats 24/25/22/32/16/15 + end hold 2s = ~139s ≈ 2:19). Audio laid over with 0.5s lead per beat.
- Wrote pure-stdlib CDP driver (video-build/record.py); Chrome 153 headless on :9222.

## Step 3 — 2026-11-27 ~15:45 EST — RETRY (screencast) — DONE
- First recording run: all beats drove correctly (Blocked alert, approval, live experiment, treatment sign-up, kill-switch confirm + rollback) but the recorder DEADLOCKED after the rollback alert: the confirm's accept wiped the alert's queued open-event, so the next accept waited forever. Only 22 screencast frames landed (sparse — static holds emit few frames).
- Fix in record.py: accept_dialog_when_ready now only clears the recorded dialog if it is still the same one it waited on; added a 10s timeout; wait_with_pump now nudges scroll 1px every ~2s (skipped while a dialog is open) to force compositor frames during static holds.
- Server restarted fresh (mock, audit 0); old frames cleared.
- Re-run (record2): COMPLETED exit 0, 25 frames over 135.7s, all dialogs logged. BUT: headless screencast frames do NOT show native JS dialogs (renderer is blocked while a dialog is open; dialogs are browser UI, not compositor output). The Blocked alert — the Track 02 moment — would be invisible.
- Probe: Page.captureScreenshot also times out while a dialog is open (renderer blocked). Confirmed dialogs cannot be captured headless.
- New plan (Step 4): real X11 screen recording — Xvfb + headed Chrome + ffmpeg x11grab captures the browser UI including dialogs.

## Step 4 — 2026-11-27 ~16:35 EST — X11 SETUP
- Xvfb :99 up (1280x720x24); ffmpeg x11grab confirmed working.
- Muse Browser (/opt/meta-chromium/chrome, 157.0.8103.81) REFUSES to start standalone: "Hatch WebGL domain policy is required for browser startup". Out.
- Playwright Chrome for Testing 153 headed works. App mode (--app=URL) hides tab strip + address bar; only the "Chrome for Testing" infobar remains, exactly 57px tall (measured: navy header starts y=57).
- Plan: Xvfb 1280x777, Chrome app window 1280x777, crop top 57px in post → clean 1280x720 viewport, no distortion.
- Server is fresh (mock, audit 0) after restart; old chrome killed by PID.
- Next: restart Xvfb at 1280x777, relaunch Chrome app 1280x777, probe + verify crop, then run the x11 take.

## Step 5 — 2026-11-27 ~16:45 EST — X11 TAKE, ASSEMBLY, VERIFICATION — DONE
- Take 1 (run_take.sh): x11grab DIED at startup — libx264 yuv420p needs even height, 777 is odd ("height not divisible by 2"), screen.mp4 0 bytes. Driver still ran all beats (134.5s) but nothing was recorded. Guard added: run_take.sh now checks the grab PID is alive 3s after start and aborts before driving.
- Fix: Xvfb + Chrome window 1280x778, crop top 58px in assembly → clean 1280x720, no distortion (probe verified: crop top-left pixel navy (25,38,61)).
- Take 2: screen.mp4 7,405,946 bytes, 142.25s. All beats drove: Blocked alert 20:40:22, approved 20:40:25, live 20:40:28, visitor-385126 → control, sign-up recorded 20:40:56, kill-switch confirm 20:41:16, rolled back 20:41:18. Beat offsets (markers.json): b1 0.00, b2 24.84, b3 50.50, b4 71.06, b5 103.16, b6 119.21; content 134.56s.
- Assembly (assemble_x11.py): trim 7.36s, crop 58px, title 3s + content, narration delays from actual markers. First mux failed: audio inputs are 1..6, filter used [0:a] (video-only input) — fixed in assemble_x11.py AND assemble.py (same latent bug).
- Narration fix: this take's real draw was control 11%, treatment 22%, win prob 98.1% (97.2% after the real control sign-up) — the script's ~9%/~17%/~99% were pre-take estimates and did not match the screen. Re-synthesized seg4 with Aria (avocado_v2:MAI_01) to the real numbers (27.05s, fits the 31.5s window); VIDEO_SCRIPT.md lines 39-40 updated to the real numbers.
- FINAL FILE: flagpilot-demo-video.mp4 — 137.5s (2:17.5), 1280x720, h264 + aac, 3,604,583 bytes. Verified: title card, plan card, Blocked alert ("Blocked: Plan has not been approved. A human must approve it first."), results (98.1% win prob, 11%/22%), Rolled back alert, audit log (plan_proposed/plan_approved/apply_started/apply_completed/kill_switch with timestamps), close. Audio mean -23.8 to -27.2 dB in every sampled window (5-15s, 60-70s, 75-85s, 85-95s, 125-135s) — audible throughout. No infobar/browser chrome in any frame; no secrets; mock mode on screen + in narration; Aria standard voice (NOT Scott's voice clone).
- Server, Chrome, Xvfb stopped after delivery. Build artifacts kept in video-build/ (screen.mp4, markers.json, content.mp4, video-only-x11.mp4, audio/, verify-*.png).
- Next: parent handles YouTube upload + Toggle Wars submission (due Sat Nov 29, 9:30 AM EST). Do NOT upload.
