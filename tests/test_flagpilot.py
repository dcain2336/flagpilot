# FlagPilot tests: stdlib unittest, no third-party packages.
# Every line below carries a plain-English comment (Scott's rule for contest code).
# Run from the toggle-wars-flagsmith directory: python3 -m unittest discover -s tests -v

# Import os so tests can use temporary directories for state.
import os
# Import shutil so tests can delete temporary directories when done.
import shutil
# Import tempfile so each test gets its own throwaway state directory.
import tempfile
# Import threading so the server test can run the demo server in the background.
import threading
# Import unittest, the standard-library test framework.
import unittest
# Import urllib.request so the server test can make real HTTP calls.
import urllib.request
# Import urllib.error so the server test can catch HTTP error responses.
import urllib.error
# Import json so the server test can decode JSON replies.
import json

# Import the planner pieces under test.
from flagpilot.planner import draft_plan, pick_metric, pick_split
# Import the statistics pieces under test.
from flagpilot.stats import win_probability, variant_summary
# Import the mock client and its error type.
from flagpilot.flagsmith_client import MockFlagsmithClient, FlagsmithError
# Import the agent and its approval error.
from flagpilot.agent import FlagPilotAgent, ApprovalRequired
# Import the server builder for the end-to-end HTTP test.
from flagpilot.server import build_server


# Tests for the planner: prompt parsing, metric choice, and split parsing.
class TestPlanner(unittest.TestCase):
    # A sign-up prompt should pick the sign-up metric.
    def test_signup_metric(self):
        # Draft a plan from the classic onboarding prompt.
        plan = draft_plan("Test whether the new onboarding flow beats the old one for sign-ups.")
        # The metric should be the sign-up completion metric.
        self.assertEqual(plan.metric.name, "signup_completed")
        # The flag name should come from the subject: onboarding flow.
        self.assertEqual(plan.flag_name, "onboarding_flow")
        # The plan should have exactly two variants: control and treatment.
        self.assertEqual([v.key for v in plan.variants], ["control", "treatment"])

    # A purchase prompt should pick the purchase metric instead.
    def test_purchase_metric(self):
        # Draft a plan from a checkout prompt.
        plan = draft_plan("Does the new checkout beat the old one for purchases?")
        # The metric should be the purchase completion metric.
        self.assertEqual(plan.metric.name, "purchase_completed")

    # An explicit 70/30 split in the prompt should be honoured.
    def test_explicit_split(self):
        # Parse a prompt that states a 70/30 split.
        control, treatment = pick_split("Run it 70/30 in favour of control.")
        # The control share should be 70.
        self.assertEqual(control, 70)
        # The treatment share should be 30.
        self.assertEqual(treatment, 30)

    # A prompt with no split should default to an even 50/50 split.
    def test_default_split(self):
        # Parse a prompt with no split mentioned.
        control, treatment = pick_split("Test the new headline.")
        # Both shares should be 50.
        self.assertEqual((control, treatment), (50, 50))

    # An empty prompt should be refused with a clear error.
    def test_empty_prompt_rejected(self):
        # Drafting from an empty prompt should raise ValueError.
        with self.assertRaises(ValueError):
            draft_plan("   ")


# Tests for the Bayesian statistics: sanity checks on known cases.
class TestStats(unittest.TestCase):
    # With no data at all, the win probability must be a coin flip.
    def test_no_data_is_coin_flip(self):
        # Both variants have zero exposures, so the answer is 0.5.
        self.assertEqual(win_probability(0, 0, 0, 0), 0.5)

    # A much better treatment should win with high probability.
    def test_strong_treatment_wins(self):
        # Control converts 10 of 100; treatment converts 40 of 100.
        prob = win_probability(10, 100, 40, 100)
        # The win probability should be above 99%.
        self.assertGreater(prob, 0.99)

    # Identical results should give a win probability near a half.
    def test_identical_results_near_half(self):
        # Both variants convert 20 of 100.
        prob = win_probability(20, 100, 20, 100)
        # The win probability should sit between 0.4 and 0.6.
        self.assertTrue(0.4 < prob < 0.6)

    # A variant summary with no exposures should report zeros.
    def test_empty_variant_summary(self):
        # Summarise a variant that nobody has seen yet.
        summary = variant_summary(0, 0)
        # The rate and interval should all be zero.
        self.assertEqual(summary, {"rate": 0.0, "ci_low": 0.0, "ci_high": 0.0})


# Tests for the mock Flagsmith client: create, variants, weights, kill-switch.
class TestMockClient(unittest.TestCase):
    # Create a fresh temporary directory before each test.
    def setUp(self):
        # Make a throwaway directory for the mock state file.
        self.tmp = tempfile.mkdtemp()
        # Build a mock client backed by a state file inside it.
        self.client = MockFlagsmithClient(os.path.join(self.tmp, "mock.json"))

    # Delete the temporary directory after each test.
    def tearDown(self):
        # Remove the whole throwaway directory and its contents.
        shutil.rmtree(self.tmp)

    # Creating a flag should return a record with an id and the given name.
    def test_create_flag(self):
        # Create a flag in the mock store.
        flag = self.client.create_flag("onboarding_flow", "Test flag.")
        # The flag should have id 1, the first id issued.
        self.assertEqual(flag["id"], 1)
        # The flag name should match what was requested.
        self.assertEqual(flag["name"], "onboarding_flow")

    # The kill-switch should send 100% of traffic to control.
    def test_kill_switch_returns_to_control(self):
        # Create a flag and add two variants at 50/50.
        flag = self.client.create_flag("onboarding_flow", "Test flag.")
        self.client.add_variant(flag["id"], "control", "control", 50)
        self.client.add_variant(flag["id"], "treatment", "treatment", 50)
        # Start the experiment at 50/50.
        self.client.set_weights(flag["id"], [
            {"key": "control", "percentage_allocation": 50},
            {"key": "treatment", "percentage_allocation": 50},
        ])
        # Pull the kill-switch.
        rolled_back = self.client.kill_switch(flag["id"])
        # Control should now hold 100% of the traffic.
        self.assertEqual(rolled_back["weights"]["control"], 100)
        # Treatment should now hold 0%.
        self.assertEqual(rolled_back["weights"]["treatment"], 0)
        # The experiment should be marked inactive.
        self.assertFalse(rolled_back["experiment_active"])

    # Updating a flag that does not exist should fail clearly.
    def test_unknown_flag_fails(self):
        # Setting weights on a missing flag should raise FlagsmithError.
        with self.assertRaises(FlagsmithError):
            self.client.set_weights(999, [])


# Tests for the agent: the approval gate, the apply flow, and the kill-switch.
class TestAgent(unittest.TestCase):
    # Create a fresh agent with a mock client before each test.
    def setUp(self):
        # Make a throwaway directory for the agent's state files.
        self.tmp = tempfile.mkdtemp()
        # Build a mock client backed by a state file inside it.
        client = MockFlagsmithClient(os.path.join(self.tmp, "mock.json"))
        # Build the agent around that client.
        self.agent = FlagPilotAgent(client, self.tmp, mode="mock")

    # Delete the temporary directory after each test.
    def tearDown(self):
        # Remove the whole throwaway directory and its contents.
        shutil.rmtree(self.tmp)

    # Applying without approval must be refused, and nothing must change.
    def test_apply_without_approval_blocked(self):
        # Propose a plan, but do not approve it.
        plan = self.agent.propose("Test the new onboarding flow for sign-ups.")
        # Applying the unapproved plan should raise ApprovalRequired.
        with self.assertRaises(ApprovalRequired):
            self.agent.apply(plan.plan_id)
        # No experiment should exist after the blocked apply.
        self.assertIsNone(self.agent.live_experiment())

    # Approve then apply should create a running experiment.
    def test_approve_then_apply_works(self):
        # Propose a plan.
        plan = self.agent.propose("Test the new onboarding flow for sign-ups.")
        # Approve it as a human.
        self.agent.approve(plan.plan_id, approver="tester")
        # Apply it to the mock Flagsmith.
        experiment = self.agent.apply(plan.plan_id)
        # The experiment should be running.
        self.assertEqual(experiment["status"], "running")
        # The flag name should match the plan.
        self.assertEqual(experiment["flag_name"], "onboarding_flow")

    # The kill-switch should stop a running experiment and restore control.
    def test_kill_switch_rolls_back(self):
        # Propose, approve, and apply a plan.
        plan = self.agent.propose("Test the new onboarding flow for sign-ups.")
        self.agent.approve(plan.plan_id, approver="tester")
        self.agent.apply(plan.plan_id)
        # Pull the kill-switch.
        rolled_back = self.agent.kill_switch(actor="tester")
        # The experiment should now be rolled back.
        self.assertEqual(rolled_back["status"], "rolled_back")

    # Assigning the same identity twice should always give the same variant.
    def test_assignment_is_deterministic(self):
        # Propose, approve, and apply a plan.
        plan = self.agent.propose("Test the new onboarding flow for sign-ups.")
        self.agent.approve(plan.plan_id, approver="tester")
        self.agent.apply(plan.plan_id)
        # Assign the same identity twice.
        first = self.agent.assign_variant("user-123")
        second = self.agent.assign_variant("user-123")
        # Both assignments must agree.
        self.assertEqual(first, second)

    # The audit log should record the proposal, approval, and apply.
    def test_audit_log_records_flow(self):
        # Propose, approve, and apply a plan.
        plan = self.agent.propose("Test the new onboarding flow for sign-ups.")
        self.agent.approve(plan.plan_id, approver="tester")
        self.agent.apply(plan.plan_id)
        # Read the audit entries back.
        actions = [e["action"] for e in self.agent.audit.entries()]
        # The log should contain all three steps, in order.
        self.assertEqual(
            actions,
            ["plan_proposed", "plan_approved", "apply_started", "apply_completed"],
        )


# End-to-end test: drive the real HTTP server through its JSON API.
class TestServer(unittest.TestCase):
    # Start a real server on a throwaway port before each test.
    def setUp(self):
        # Make a throwaway directory for the server's state files.
        self.tmp = tempfile.mkdtemp()
        # Force mock mode so the test never touches the live API.
        os.environ["FLAGSMITH_MODE"] = "mock"
        # Build the server on port 0, which asks the OS for a free port.
        self.server = build_server("127.0.0.1", 0, self.tmp)
        # Read the port the OS actually assigned.
        self.port = self.server.server_address[1]
        # Run the server in a background thread so tests can call it.
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        # Start the background thread.
        self.thread.start()

    # Stop the server and delete the temporary directory after each test.
    def tearDown(self):
        # Shut the server down cleanly.
        self.server.shutdown()
        # Close the listening socket.
        self.server.server_close()
        # Remove the whole throwaway directory and its contents.
        shutil.rmtree(self.tmp)

    # Helper: POST a JSON body to the server and return the parsed reply.
    def _post(self, path, body):
        # Build the full URL for the local server.
        url = f"http://127.0.0.1:{self.port}{path}"
        # Encode the body as JSON bytes.
        data = json.dumps(body).encode("utf-8")
        # Build a POST request with a JSON content type.
        req = urllib.request.Request(url, data=data, method="POST",
                                     headers={"Content-Type": "application/json"})
        # Send it and parse the JSON reply.
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    # Helper: GET a path from the server and return the parsed reply.
    def _get(self, path):
        # Build the full URL for the local server.
        url = f"http://127.0.0.1:{self.port}{path}"
        # Send the GET and parse the JSON reply.
        with urllib.request.urlopen(url) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    # The full flow over HTTP: plan, approve, apply, visit, results.
    def test_full_flow_over_http(self):
        # Draft a plan through the API.
        status, reply = self._post("/api/plan", {
            "prompt": "Test whether the new onboarding flow beats the old one for sign-ups.",
        })
        # The plan should be accepted (HTTP 200).
        self.assertEqual(status, 200)
        # The plan should be awaiting approval, not applied.
        self.assertEqual(reply["status"], "awaiting_approval")
        # Applying before approval must be refused with HTTP 403.
        try:
            self._post("/api/apply", {"plan_id": "plan-1"})
            # If no error was raised, the gate failed.
            self.fail("Apply before approval should have failed.")
        except urllib.error.HTTPError as exc:
            # The refusal should be HTTP 403 Forbidden.
            self.assertEqual(exc.code, 403)
        # Approve the plan through the API.
        status, reply = self._post("/api/approve", {"plan_id": "plan-1"})
        # The approval should be accepted.
        self.assertEqual(status, 200)
        # Apply the approved plan through the API.
        status, reply = self._post("/api/apply", {"plan_id": "plan-1"})
        # The apply should be accepted.
        self.assertEqual(status, 200)
        # The experiment should be running.
        self.assertEqual(reply["status"], "running")
        # Simulate 200 visitors through the API.
        status, reply = self._post("/api/simulate", {
            "count": 200, "control_rate": 0.10, "treatment_rate": 0.14,
        })
        # The simulation should be accepted.
        self.assertEqual(status, 200)
        # Both variants should have recorded exposures.
        self.assertGreater(reply["variants"]["control"]["exposures"], 0)
        self.assertGreater(reply["variants"]["treatment"]["exposures"], 0)
        # The win probability should be a number between 0 and 1.
        self.assertTrue(0.0 <= reply["treatment_win_probability"] <= 1.0)
        # Pull the kill-switch through the API.
        status, reply = self._post("/api/killswitch", {"actor": "tester"})
        # The rollback should be accepted.
        self.assertEqual(status, 200)
        # The experiment should be rolled back.
        self.assertEqual(reply["status"], "rolled_back")


# Run the tests when this file is executed directly.
if __name__ == "__main__":
    # Hand control to unittest's command-line runner.
    unittest.main()
