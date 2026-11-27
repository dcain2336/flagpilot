# FlagPilot demo server: a tiny stdlib-only web server for the A/B demo.
# Every line below carries a plain-English comment (Scott's rule for contest code).
# It serves the demo page and a small JSON API: plan, approve, apply, kill-switch,
# visit, signup, simulate, results, audit. No third-party packages are needed.

# Import json so the server can read request bodies and write JSON replies.
import json
# Import os so the server can find its own files and state directory.
import os
# Import random so the traffic simulator can flip weighted coins.
import random
# Import the HTTP server pieces from the standard library.
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
# Import the URL parser so the server can read query strings.
from urllib.parse import urlparse, parse_qs
# Import the agent that enforces the approval gate and runs the experiment.
from .agent import FlagPilotAgent, ApprovalRequired
# Import the client factory so the server picks live or mock mode from env vars.
from .flagsmith_client import client_from_env


# Read one JSON object from the body of an incoming request.
def _read_json(handler):
    # Read the Content-Length header so we know how many bytes to read.
    length = int(handler.headers.get("Content-Length", 0) or 0)
    # No body means an empty dict, not an error.
    if length == 0:
        return {}
    # Read exactly that many bytes from the request body.
    raw = handler.rfile.read(length).decode("utf-8")
    # Parse the JSON body into a dict; an empty body becomes an empty dict.
    return json.loads(raw) if raw.strip() else {}


# The request handler: one small class that answers every route.
class FlagPilotHandler(BaseHTTPRequestHandler):
    # The agent is attached to the server object so every request can reach it.
    @property
    def agent(self):
        # The server instance carries the agent on its "agent" attribute.
        return self.server.agent

    # Send a JSON reply with the given HTTP status code.
    def _send_json(self, payload, status=200):
        # Serialise the payload to JSON bytes.
        body = json.dumps(payload).encode("utf-8")
        # Send the status line (200 OK by default).
        self.send_response(status)
        # Tell the browser the reply is JSON.
        self.send_header("Content-Type", "application/json")
        # Tell the browser how many bytes to expect.
        self.send_header("Content-Length", str(len(body)))
        # Finish the headers.
        self.end_headers()
        # Write the JSON body.
        self.wfile.write(body)

    # Send a plain-text or HTML reply with the given status code.
    def _send_text(self, body, content_type="text/html", status=200):
        # Encode the body text to bytes.
        data = body.encode("utf-8")
        # Send the status line.
        self.send_response(status)
        # Tell the browser what kind of content this is.
        self.send_header("Content-Type", content_type)
        # Tell the browser how many bytes to expect.
        self.send_header("Content-Length", str(len(data)))
        # Finish the headers.
        self.end_headers()
        # Write the body.
        self.wfile.write(data)

    # Keep the server log quiet: one line per request is enough.
    def log_message(self, fmt, *args):
        # Print the request line to stdout, like a normal access log.
        print(f"{self.address_string()} - {fmt % args}")

    # Answer GET requests: the demo page, status, results, and audit log.
    def do_GET(self):
        # Split the path from the query string.
        parsed = urlparse(self.path)
        # The root path serves the demo page.
        if parsed.path == "/":
            # Find the ui.html file next to this server module.
            ui_path = os.path.join(os.path.dirname(__file__), "ui.html")
            # Read the page and send it as HTML.
            with open(ui_path, "r", encoding="utf-8") as handle:
                self._send_text(handle.read())
            return
        # The status route reports the mode, experiment, and pending plan.
        if parsed.path == "/api/status":
            # Load the live experiment, if one exists.
            experiment = self.agent.live_experiment()
            # Load the pending plan, if one is waiting for approval.
            pending = self.agent.pending_plan()
            # Import plan_to_dict here so the status reply can serialise the plan.
            from .planner import plan_to_dict
            # Build the status payload.
            self._send_json({
                "mode": self.agent.mode,
                "experiment": experiment,
                "pending_plan": plan_to_dict(pending) if pending else None,
                "audit_entries": self.agent.audit.count(),
            })
            return
        # The results route returns the per-variant summary and win probability.
        if parsed.path == "/api/results":
            # Ask the agent for the summary; None means no experiment yet.
            summary = self.agent.results_summary()
            # Send the summary, or a friendly message when there is nothing yet.
            self._send_json(summary or {"message": "No experiment running yet."})
            return
        # The audit route returns every audit entry, oldest first.
        if parsed.path == "/api/audit":
            # Send the full audit log as JSON.
            self._send_json({"entries": self.agent.audit.entries()})
            return
        # Any other GET path is unknown.
        self._send_json({"error": "Not found."}, status=404)

    # Answer POST requests: plan, approve, apply, kill-switch, visit, signup, simulate.
    def do_POST(self):
        # Split the path from the query string.
        parsed = urlparse(self.path)
        # Read the JSON body of the request.
        body = _read_json(self)
        # The plan route drafts an experiment plan from a natural-language prompt.
        if parsed.path == "/api/plan":
            # The prompt is required; complain clearly when it is missing.
            prompt = (body.get("prompt") or "").strip()
            if not prompt:
                self._send_json({"error": "A prompt is required."}, status=400)
                return
            # Ask the agent to draft the plan and store it as pending.
            plan = self.agent.propose(prompt)
            # Import plan_to_dict here so the reply can serialise the plan.
            from .planner import plan_to_dict
            # Send the draft plan back; it is NOT applied yet.
            self._send_json({"plan": plan_to_dict(plan), "status": "awaiting_approval"})
            return
        # The approve route records a human's approval of the pending plan.
        if parsed.path == "/api/approve":
            # The plan id is required so we approve the right plan.
            plan_id = body.get("plan_id", "")
            # The approver's name defaults to "human" when not given.
            approver = body.get("approver", "human")
            # Approve through the agent, which checks the plan is really pending.
            try:
                plan = self.agent.approve(plan_id, approver=approver)
            # The agent raises ApprovalRequired when there is nothing to approve.
            except ApprovalRequired as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            # Import plan_to_dict here so the reply can serialise the plan.
            from .planner import plan_to_dict
            # Confirm the approval to the caller.
            self._send_json({"plan": plan_to_dict(plan), "status": "approved"})
            return
        # The apply route creates the flag and starts the experiment.
        if parsed.path == "/api/apply":
            # The plan id is required so we apply the right plan.
            plan_id = body.get("plan_id", "")
            # Apply through the agent, which refuses unapproved plans.
            try:
                experiment = self.agent.apply(plan_id)
            # The agent raises ApprovalRequired when the plan was never approved.
            except ApprovalRequired as exc:
                self._send_json({"error": str(exc)}, status=403)
                return
            # Confirm the experiment is now live.
            self._send_json({"experiment": experiment, "status": "running"})
            return
        # The kill-switch route rolls the experiment back to control.
        if parsed.path == "/api/killswitch":
            # The actor's name defaults to "human" when not given.
            actor = body.get("actor", "human")
            # Roll back through the agent; it fails clearly with no live experiment.
            try:
                experiment = self.agent.kill_switch(actor=actor)
            except ValueError as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            # Confirm the rollback to the caller.
            self._send_json({"experiment": experiment, "status": "rolled_back"})
            return
        # The visit route assigns a visitor to a variant and records the exposure.
        if parsed.path == "/api/visit":
            # The visitor identity defaults to "anonymous" when not given.
            identity = body.get("identity", "anonymous")
            # Ask the agent which variant this visitor sees.
            variant = self.agent.assign_variant(identity)
            # Tell the caller the variant and the identity used.
            self._send_json({"identity": identity, "variant": variant})
            return
        # The signup route records one conversion for a visitor's variant.
        if parsed.path == "/api/signup":
            # The variant is required so the conversion lands on the right side.
            variant = body.get("variant", "")
            # Record the conversion through the agent.
            ok = self.agent.record_conversion(variant)
            # Report whether the conversion was recorded.
            self._send_json({"recorded": ok, "variant": variant})
            return
        # The simulate route generates fake visitors to show results quickly.
        if parsed.path == "/api/simulate":
            # How many fake visitors to generate; default is 200.
            count = int(body.get("count", 200))
            # The assumed true sign-up rate for the control; default is 10%.
            control_rate = float(body.get("control_rate", 0.10))
            # The assumed true sign-up rate for the treatment; default is 14%.
            treatment_rate = float(body.get("treatment_rate", 0.14))
            # Cap the simulation at 5000 visitors so one click cannot flood the log.
            count = max(1, min(count, 5000))
            # Create a random generator for the simulation coin flips.
            rng = random.Random()
            # Generate the requested number of fake visitors.
            for i in range(count):
                # Give each fake visitor a unique identity.
                identity = f"sim-{i}-{rng.randint(0, 10**9)}"
                # Assign the visitor to a variant, which records the exposure.
                variant = self.agent.assign_variant(identity)
                # Pick the true conversion rate for the assigned variant.
                rate = treatment_rate if variant == "treatment" else control_rate
                # Flip a weighted coin: convert with the variant's true rate.
                if rng.random() < rate:
                    # Record the conversion for this variant.
                    self.agent.record_conversion(variant)
            # Send back the updated summary so the UI can refresh at once.
            self._send_json(self.agent.results_summary() or {"message": "No experiment running."})
            return
        # Any other POST path is unknown.
        self._send_json({"error": "Not found."}, status=404)


# Build the server: pick the client from env vars and wire up the agent.
def build_server(host, port, state_dir):
    # Build the Flagsmith client (live when a key is set, mock otherwise).
    mode, client = client_from_env(state_dir)
    # Build the agent around that client.
    agent = FlagPilotAgent(client, state_dir, mode=mode)
    # Create the threaded HTTP server with our handler class.
    server = ThreadingHTTPServer((host, port), FlagPilotHandler)
    # Attach the agent to the server so handlers can reach it.
    server.agent = agent
    # Hand the ready server back to the caller.
    return server


# Run the demo server on 127.0.0.1:8765 with state in ./state by default.
def main():
    # Read the host from the environment, defaulting to localhost only.
    host = os.environ.get("FLAGPILOT_HOST", "127.0.0.1")
    # Read the port from the environment, defaulting to 8765.
    port = int(os.environ.get("FLAGPILOT_PORT", "8765"))
    # Read the state directory from the environment, defaulting to ./state.
    state_dir = os.environ.get("FLAGPILOT_STATE_DIR", "state")
    # Build the server with those settings.
    server = build_server(host, port, state_dir)
    # Print the mode and URL so the operator knows what started.
    print(f"FlagPilot demo running in {server.agent.mode} mode at http://{host}:{port}/")
    # Serve requests until the operator stops the server with Ctrl+C.
    try:
        server.serve_forever()
    # Catch Ctrl+C so the server stops with a friendly message.
    except KeyboardInterrupt:
        print("\nFlagPilot demo stopped.")
