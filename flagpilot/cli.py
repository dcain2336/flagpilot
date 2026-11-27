#!/usr/bin/env python3
# FlagPilot command-line interface: plan, approve, apply, kill-switch, results.
# Every line below carries a plain-English comment (Scott's rule for contest code).
# Run it from the toggle-wars-flagsmith directory: python3 -m flagpilot.cli <command>.
# The approval gate applies here too: "apply" refuses until "approve" has run.

# Import argparse so the CLI can parse subcommands and their arguments.
import argparse
# Import json so the CLI can print plans and results as readable JSON.
import json
# Import os so the CLI can find the state directory from the environment.
import os
# Import sys so the CLI can exit with a non-zero code on errors.
import sys
# Import the agent and its approval error from the package.
from .agent import FlagPilotAgent, ApprovalRequired
# Import the client factory so the CLI picks live or mock mode from env vars.
from .flagsmith_client import client_from_env
# Import plan_to_dict so the CLI can print a plan as JSON.
from .planner import plan_to_dict


# Build an agent from the environment, using ./state unless told otherwise.
def _build_agent(state_dir):
    # Build the Flagsmith client (live when a key is set, mock otherwise).
    mode, client = client_from_env(state_dir)
    # Build the agent around that client and hand it back with its mode.
    return FlagPilotAgent(client, state_dir, mode=mode), mode


# Print a dict as indented JSON, which is easy to read in a terminal.
def _print_json(data):
    print(json.dumps(data, indent=2))


# Entry point: parse the subcommand and run it.
def main(argv=None):
    # Create the argument parser with a short description of the tool.
    parser = argparse.ArgumentParser(
        description="FlagPilot: draft Flagsmith experiments from plain English."
    )
    # Add the subcommands: plan, approve, apply, killswitch, results, serve.
    sub = parser.add_subparsers(dest="command", required=True)
    # The "plan" subcommand drafts a plan from a prompt.
    p_plan = sub.add_parser("plan", help="Draft an experiment plan from a prompt.")
    # The prompt is the one required argument for "plan".
    p_plan.add_argument("prompt", help="Natural-language experiment question.")
    # The "approve" subcommand approves the pending plan.
    p_approve = sub.add_parser("approve", help="Approve the pending plan.")
    # The plan id to approve; defaults to plan-1.
    p_approve.add_argument("--plan-id", default="plan-1")
    # Who is approving; defaults to "human".
    p_approve.add_argument("--approver", default="human")
    # The "apply" subcommand applies an approved plan to Flagsmith.
    p_apply = sub.add_parser("apply", help="Apply an approved plan (creates the flag).")
    # The plan id to apply; defaults to plan-1.
    p_apply.add_argument("--plan-id", default="plan-1")
    # The "killswitch" subcommand rolls the live experiment back to control.
    sub.add_parser("killswitch", help="Roll back to control.")
    # The "results" subcommand prints the current results summary.
    sub.add_parser("results", help="Show the experiment results summary.")
    # The "serve" subcommand starts the demo web server.
    p_serve = sub.add_parser("serve", help="Start the demo web server.")
    # The host to bind; localhost only by default.
    p_serve.add_argument("--host", default="127.0.0.1")
    # The port to listen on; 8765 by default.
    p_serve.add_argument("--port", type=int, default=8765)
    # Parse the command line (or the given argv list, for tests).
    args = parser.parse_args(argv)
    # Read the state directory from the environment, defaulting to ./state.
    state_dir = os.environ.get("FLAGPILOT_STATE_DIR", "state")
    # Build the agent for this run.
    agent, mode = _build_agent(state_dir)
    # The "plan" command: draft the plan and print it for review.
    if args.command == "plan":
        # Ask the agent to draft and store the plan as pending.
        plan = agent.propose(args.prompt)
        # Print the plan so the human can read it before approving.
        _print_json(plan_to_dict(plan))
        # Tell the human the next step: approve, then apply.
        print(f"\nPlan stored as pending in {mode} mode. Next: approve, then apply.")
        return 0
    # The "approve" command: record the human's approval.
    if args.command == "approve":
        # Approve through the agent, which checks a plan is really pending.
        try:
            plan = agent.approve(args.plan_id, approver=args.approver)
        # The agent raises ApprovalRequired when there is nothing to approve.
        except ApprovalRequired as exc:
            print(f"Cannot approve: {exc}", file=sys.stderr)
            return 1
        # Confirm the approval to the operator.
        print(f"Plan {plan.plan_id} approved by {args.approver}. Next: apply.")
        return 0
    # The "apply" command: create the flag and start the experiment.
    if args.command == "apply":
        # Apply through the agent, which refuses unapproved plans.
        try:
            experiment = agent.apply(args.plan_id)
        # The agent raises ApprovalRequired when the plan was never approved.
        except ApprovalRequired as exc:
            print(f"BLOCKED: {exc}", file=sys.stderr)
            print("Run 'approve' first. Nothing was changed in Flagsmith.", file=sys.stderr)
            return 2
        # Confirm the experiment is live, with its flag name and mode.
        print(f"Experiment live in {mode} mode: flag '{experiment['flag_name']}' "
              f"(id {experiment['flag_id']}).")
        return 0
    # The "killswitch" command: roll the live experiment back to control.
    if args.command == "killswitch":
        # Roll back through the agent; it fails clearly with no live experiment.
        try:
            experiment = agent.kill_switch(actor="human")
        except ValueError as exc:
            print(f"Cannot roll back: {exc}", file=sys.stderr)
            return 1
        # Confirm the rollback to the operator.
        print(f"Rolled back: flag '{experiment['flag_name']}' now serves control to everyone.")
        return 0
    # The "results" command: print the current results summary.
    if args.command == "results":
        # Ask the agent for the summary; None means no experiment yet.
        summary = agent.results_summary()
        # Report clearly when there is no experiment to summarise.
        if summary is None:
            print("No experiment running yet.")
            return 0
        # Print the summary as readable JSON.
        _print_json(summary)
        return 0
    # The "serve" command: start the demo web server.
    if args.command == "serve":
        # Import the server builder here so the CLI stays light for other commands.
        from .server import build_server
        # Build the server with the requested host and port.
        server = build_server(args.host, args.port, state_dir)
        # Print the mode and URL so the operator knows what started.
        print(f"FlagPilot demo running in {mode} mode at http://{args.host}:{args.port}/")
        # Serve requests until the operator stops the server with Ctrl+C.
        try:
            server.serve_forever()
        # Catch Ctrl+C so the server stops with a friendly message.
        except KeyboardInterrupt:
            print("\nFlagPilot demo stopped.")
        return 0
    # No subcommand matched; argparse already prevents this, but stay safe.
    parser.print_help()
    return 1


# Run the CLI when this file is executed directly.
if __name__ == "__main__":
    # Pass the real command line through and exit with the returned code.
    sys.exit(main())
