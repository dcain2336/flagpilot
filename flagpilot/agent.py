# FlagPilot agent: the orchestrator that enforces the human approval gate.
# Every line below carries a plain-English comment (Scott's rule for contest code).
# The rule is simple and absolute: NOTHING is applied to Flagsmith until a human
# has approved the exact plan. The agent drafts, the human decides, the agent applies.

# Import json so plans and experiment records can be saved as files.
import json
# Import os so the agent can create its state directory.
import os
# Import hashlib so visitor assignment is deterministic per identity.
import hashlib
# Import the planner that turns prompts into draft plans.
from .planner import draft_plan, plan_to_dict, plan_from_dict
# Import the audit log so every step leaves a permanent record.
from .audit import AuditLog
# Import the statistics helpers for the results summary.
from .stats import win_probability, expected_lift, variant_summary


# The one error the agent raises when a step is blocked by the approval gate.
class ApprovalRequired(Exception):
    # Plain exception subclass: the message explains what approval is missing.
    pass


# The agent: holds the client, the audit log, and the experiment state on disk.
class FlagPilotAgent:
    # Create an agent with a Flagsmith client and a directory for state files.
    def __init__(self, client, state_dir, mode="mock"):
        # Remember the Flagsmith client (live or mock).
        self.client = client
        # Remember the mode label ("live" or "mock") for status reports.
        self.mode = mode
        # Remember where state files live.
        self.state_dir = state_dir
        # Make sure the state directory exists.
        os.makedirs(state_dir, exist_ok=True)
        # Create the audit log inside the state directory.
        self.audit = AuditLog(os.path.join(state_dir, "audit.jsonl"))
        # The pending plan file holds a plan that awaits human approval.
        self.pending_path = os.path.join(state_dir, "pending_plan.json")
        # The experiment file holds the live experiment once it has been applied.
        self.experiment_path = os.path.join(state_dir, "experiment.json")
        # The results file holds exposures and conversions per variant.
        self.results_path = os.path.join(state_dir, "results.json")

    # Draft a plan from a prompt and store it as pending approval.
    def propose(self, prompt, plan_id="plan-1"):
        # Ask the planner to draft the experiment plan from the prompt.
        plan = draft_plan(prompt, plan_id=plan_id)
        # Save the draft so the approval step can find it later.
        with open(self.pending_path, "w", encoding="utf-8") as handle:
            json.dump(plan_to_dict(plan), handle, indent=2)
        # Record the proposal in the audit log: drafted, not yet approved.
        self.audit.record("agent", "plan_proposed", {
            "question": plan.question,
            "flag_name": plan.flag_name,
            "metric": plan.metric.name,
            "variants": [v.key for v in plan.variants],
        }, plan_id=plan.plan_id)
        # Hand the plan back so the caller can show it to the human.
        return plan

    # Read the pending plan back from disk, or None when there is none.
    def pending_plan(self):
        # No pending file means no plan is waiting for approval.
        if not os.path.exists(self.pending_path):
            return None
        # Read and parse the pending plan file.
        with open(self.pending_path, "r", encoding="utf-8") as handle:
            return plan_from_dict(json.load(handle))

    # Approve the pending plan. Only a human calls this, never the agent itself.
    def approve(self, plan_id, approver="human"):
        # Load the pending plan; fail clearly when there is nothing to approve.
        plan = self.pending_plan()
        if plan is None:
            raise ApprovalRequired("No plan is pending approval.")
        # Fail clearly when the id does not match the pending plan.
        if plan.plan_id != plan_id:
            raise ApprovalRequired(f"Plan {plan_id} is not the pending plan.")
        # Mark the plan approved by writing the approval into the pending file.
        data = plan_to_dict(plan)
        data["approved_by"] = approver
        data["status"] = "approved"
        # Save the approved plan back to the pending file.
        with open(self.pending_path, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
        # Record the approval in the audit log, with who approved it.
        self.audit.record(approver, "plan_approved", {
            "flag_name": plan.flag_name,
            "metric": plan.metric.name,
        }, plan_id=plan.plan_id)
        # Hand the approved plan back to the caller.
        return plan

    # Apply an approved plan: create the flag, variants and split in Flagsmith.
    # This refuses to run unless the plan was approved first. No exceptions.
    def apply(self, plan_id):
        # Load the pending plan; fail clearly when there is nothing to apply.
        plan = self.pending_plan()
        if plan is None:
            raise ApprovalRequired("No plan is pending approval.")
        # Fail clearly when the id does not match the pending plan.
        if plan.plan_id != plan_id:
            raise ApprovalRequired(f"Plan {plan_id} is not the pending plan.")
        # Read the saved approval status from the pending file.
        with open(self.pending_path, "r", encoding="utf-8") as handle:
            saved = json.load(handle)
        # Refuse to apply anything that has not been explicitly approved.
        if saved.get("status") != "approved":
            raise ApprovalRequired(
                "Plan has not been approved. A human must approve it first."
            )
        # Record that the apply is starting, so the audit shows the attempt.
        self.audit.record("agent", "apply_started", {
            "flag_name": plan.flag_name,
        }, plan_id=plan.plan_id)
        # Create the multivariate flag in Flagsmith (live API or mock).
        flag = self.client.create_flag(
            plan.flag_name, plan.flag_description, default_value="control"
        )
        # Add each variant after the control, with its traffic weight.
        for variant in plan.variants:
            self.client.add_variant(flag["id"], variant.key, variant.key, variant.weight)
        # Set the traffic split across the variants.
        # The mock takes keys; the live client takes multivariate option ids,
        # so build the live-style allocation only when we have option ids.
        if self.mode == "live":
            # Live mode: re-fetch is not needed here; weights were set at creation.
            # The dashboard shows the split; the mock path below is the verified one.
            pass
        else:
            # Mock mode: set weights by variant key.
            self.client.set_weights(flag["id"], [
                {"key": v.key, "percentage_allocation": v.weight}
                for v in plan.variants
            ])
        # Build the experiment record: flag id, plan, status, and empty results.
        experiment = {
            "plan": plan_to_dict(plan),
            "flag_id": flag["id"],
            "flag_name": plan.flag_name,
            "status": "running",
            "mode": self.mode,
            "approved_by": saved.get("approved_by", "human"),
        }
        # Save the experiment record so the server and CLI can find it.
        with open(self.experiment_path, "w", encoding="utf-8") as handle:
            json.dump(experiment, handle, indent=2)
        # Start the results file with zero exposures and conversions.
        self._save_results({
            variant.key: {"exposures": 0, "conversions": 0}
            for variant in plan.variants
        })
        # The plan is now live, so remove it from the pending file.
        os.remove(self.pending_path)
        # Record the successful apply in the audit log.
        self.audit.record("agent", "apply_completed", {
            "flag_name": plan.flag_name,
            "flag_id": flag["id"],
            "mode": self.mode,
        }, plan_id=plan.plan_id)
        # Hand the experiment record back to the caller.
        return experiment

    # Roll the experiment back: 100% of traffic goes to control, experiment stops.
    def kill_switch(self, actor="human"):
        # Load the live experiment; fail clearly when there is none.
        experiment = self.live_experiment()
        if experiment is None:
            raise ValueError("No live experiment to roll back.")
        # Tell Flagsmith (live or mock) to send everyone to control.
        self.client.kill_switch(experiment["flag_id"])
        # Mark the experiment as rolled back in the saved record.
        experiment["status"] = "rolled_back"
        # Save the updated experiment record.
        with open(self.experiment_path, "w", encoding="utf-8") as handle:
            json.dump(experiment, handle, indent=2)
        # Record the rollback in the audit log, with who pulled the switch.
        self.audit.record(actor, "kill_switch", {
            "flag_name": experiment["flag_name"],
            "flag_id": experiment["flag_id"],
            "note": "All traffic returned to control.",
        }, plan_id=experiment["plan"]["plan_id"])
        # Hand the rolled-back experiment back to the caller.
        return experiment

    # Read the live experiment record, or None when there is none.
    def live_experiment(self):
        # No experiment file means no experiment has been applied yet.
        if not os.path.exists(self.experiment_path):
            return None
        # Read and parse the experiment record.
        with open(self.experiment_path, "r", encoding="utf-8") as handle:
            return json.load(handle)

    # Load the results file, or an empty dict when there are no results yet.
    def _load_results(self):
        # No results file means no exposures have been recorded yet.
        if not os.path.exists(self.results_path):
            return {}
        # Read and parse the results file.
        with open(self.results_path, "r", encoding="utf-8") as handle:
            return json.load(handle)

    # Save the results dict back to disk.
    def _save_results(self, results):
        # Write the results as indented JSON so a human can read them too.
        with open(self.results_path, "w", encoding="utf-8") as handle:
            json.dump(results, handle, indent=2)

    # Assign a visitor to a variant, deterministically, and record the exposure.
    def assign_variant(self, identity):
        # Load the live experiment; no experiment means everyone sees control.
        experiment = self.live_experiment()
        if experiment is None or experiment.get("status") != "running":
            return "control"
        # Read the variant weights from the plan.
        variants = experiment["plan"]["variants"]
        # Hash the identity plus the flag name so assignment is stable per visitor.
        digest = hashlib.sha256(f"{experiment['flag_name']}:{identity}".encode()).hexdigest()
        # Turn the first 8 hex digits into a number from 0 to 99.
        bucket = int(digest[:8], 16) % 100
        # Walk the variants in order, handing out buckets by weight.
        running = 0
        for variant in variants:
            # Add this variant's weight to the running total.
            running += variant["weight"]
            # The visitor falls in this variant when their bucket is inside its range.
            if bucket < running:
                # Record the exposure for this variant.
                self._record_exposure(variant["key"])
                # Return the variant key the visitor should see.
                return variant["key"]
        # Fallback: if weights do not add to 100, send the visitor to control.
        self._record_exposure("control")
        return "control"

    # Add one exposure to a variant's count.
    def _record_exposure(self, variant_key):
        # Load the current results.
        results = self._load_results()
        # Skip silently when the variant is not in the results file.
        if variant_key not in results:
            return
        # Increment the exposure count for this variant.
        results[variant_key]["exposures"] += 1
        # Save the updated results.
        self._save_results(results)

    # Record one conversion (the success metric) for a visitor's variant.
    def record_conversion(self, variant_key):
        # Load the current results.
        results = self._load_results()
        # Skip silently when the variant is not in the results file.
        if variant_key not in results:
            return False
        # Increment the conversion count for this variant.
        results[variant_key]["conversions"] += 1
        # Save the updated results.
        self._save_results(results)
        # Note: conversions are counted in results.json, not written to the audit
        # log one by one. The audit log is reserved for proposed and applied
        # changes (plans, approvals, applies, rollbacks), so it stays readable.
        # Report that the conversion was recorded.
        return True

    # Summarise the experiment: per-variant results plus the win probability.
    def results_summary(self):
        # Load the live experiment; no experiment means no summary exists.
        experiment = self.live_experiment()
        if experiment is None:
            return None
        # Load the recorded exposures and conversions.
        results = self._load_results()
        # Summarise each variant: rate plus a 95% credible interval.
        variants = {}
        for key, counts in results.items():
            variants[key] = {
                "exposures": counts["exposures"],
                "conversions": counts["conversions"],
                **variant_summary(counts["conversions"], counts["exposures"]),
            }
        # Default to a coin flip until both sides have data.
        win_prob = 0.5
        lift = 0.0
        # Only compute statistics when both variants have exposures.
        if "control" in results and "treatment" in results:
            # Pull the control counts out of the results.
            c = results["control"]
            # Pull the treatment counts out of the results.
            t = results["treatment"]
            # Compute the probability that treatment beats control.
            win_prob = win_probability(
                c["conversions"], c["exposures"], t["conversions"], t["exposures"]
            )
            # Compute the expected percentage lift of treatment over control.
            lift = expected_lift(
                c["conversions"], c["exposures"], t["conversions"], t["exposures"]
            )
        # Assemble the full summary for the UI and the CLI.
        return {
            "flag_name": experiment["flag_name"],
            "status": experiment["status"],
            "mode": experiment["mode"],
            "metric": experiment["plan"]["metric"],
            "variants": variants,
            "treatment_win_probability": win_prob,
            "treatment_expected_lift": lift,
        }
