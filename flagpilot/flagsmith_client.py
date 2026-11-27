# FlagPilot Flagsmith client: one interface, two backends (live API and local mock).
# Every line below carries a plain-English comment (Scott's rule for contest code).
# Live mode talks to the Flagsmith Management API at https://api.flagsmith.com.
# Mock mode stores flags in a JSON file and pretends to be the API, so the demo
# runs fully offline. Pick the backend with FLAGSMITH_MODE=live|mock (mock is default).

# Import json so we can encode request bodies and decode API responses.
import json
# Import os so we can read configuration from environment variables.
import os
# Import urllib.request so live mode can make HTTPS calls with no extra packages.
import urllib.request
# Import urllib.error so live mode can report HTTP failures cleanly.
import urllib.error


# The default base URL for Flagsmith Cloud's Management API.
DEFAULT_API_URL = "https://api.flagsmith.com"


# A small error type for anything the Flagsmith API (or mock) refuses to do.
class FlagsmithError(Exception):
    # Plain exception subclass: the message is the error text.
    pass


# The live client: talks to the real Flagsmith Management API over HTTPS.
# Auth: an Organisation API token sent as "Authorization: Api-Key <token>".
# Create one at app.flagsmith.com -> Organisation name -> API Access -> Create API Key.
class LiveFlagsmithClient:
    # Create a live client for one project, in one environment.
    def __init__(self, api_key, project_id, environment_key, api_url=None):
        # Remember the API token; it is never printed or written to disk.
        self.api_key = api_key
        # Remember the numeric project id the flags belong to.
        self.project_id = project_id
        # Remember the environment key (the public SDK key for the environment).
        self.environment_key = environment_key
        # Use the given API URL, or the Flagsmith Cloud default.
        self.api_url = (api_url or DEFAULT_API_URL).rstrip("/")

    # Make one authenticated HTTP call and return the parsed JSON body.
    def _request(self, method, path, body=None):
        # Build the full URL from the base URL and the API path.
        url = self.api_url + path
        # Encode the body as JSON bytes when one is given.
        data = json.dumps(body).encode("utf-8") if body is not None else None
        # Build the request with the HTTP method and URL.
        req = urllib.request.Request(url, data=data, method=method)
        # Attach the Organisation API token as the Authorization header.
        req.add_header("Authorization", f"Api-Key {self.api_key}")
        # Tell the server the body is JSON.
        req.add_header("Content-Type", "application/json")
        # Ask for JSON back.
        req.add_header("Accept", "application/json")
        # Send the request and handle any HTTP error.
        try:
            # Open the URL and read the whole response.
            with urllib.request.urlopen(req, timeout=30) as resp:
                # An empty body (for example a 204) parses as None.
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else None
        # Catch HTTP errors (4xx/5xx) and turn them into a readable message.
        except urllib.error.HTTPError as exc:
            # Read the error body, which usually explains what went wrong.
            detail = exc.read().decode("utf-8", errors="replace")
            raise FlagsmithError(f"Flagsmith API {exc.code} on {method} {path}: {detail}")

    # Create a multivariate flag (feature) in this project.
    def create_flag(self, name, description, default_value="control"):
        # POST the new feature to the project's features endpoint.
        # Docs: POST /api/v1/projects/{project_id}/features/
        return self._request("POST", f"/api/v1/projects/{self.project_id}/features/", {
            "name": name,
            "project": self.project_id,
            "description": description,
            "default_enabled": True,
            "initial_value": default_value,
        })

    # Add one multivariate variant (option) to an existing flag.
    def add_variant(self, feature_id, key, value, weight):
        # POST the option to the feature's multivariate-options endpoint.
        # Docs: POST /api/v1/features/{feature_id}/mv-options/
        # The option's string value is what the SDK returns for that variant.
        return self._request("POST", f"/api/v1/features/{feature_id}/mv-options/", {
            "multivariate_feature_option": {
                "feature": feature_id,
                "type": "unicode",
                "string_value": value,
                "default_percentage_allocation": weight,
            },
        })

    # List the feature states (per-environment flag settings) for this environment.
    def list_feature_states(self):
        # GET the environment's feature states, which carry the state ids.
        # Docs: GET /api/v1/environments/{environment_key}/featurestates/
        data = self._request("GET", f"/api/v1/environments/{self.environment_key}/featurestates/")
        # The API paginates with a "results" list; return just that list.
        return data.get("results", data) if isinstance(data, dict) else data

    # Find the feature-state id for one flag in this environment.
    def _feature_state_id(self, feature_id):
        # List all feature states in the environment.
        for state in self.list_feature_states():
            # Match on the nested feature id.
            if state.get("feature", {}).get("id") == feature_id:
                # Return the state id, which updates target this flag.
                return state["id"]
        # No state exists yet, so there is nothing to update.
        raise FlagsmithError(f"No feature state found for feature {feature_id}.")

    # Set the traffic weights for a flag's variants in this environment.
    def set_weights(self, feature_id, allocations):
        # allocations is a list of {"multivariate_feature_option": id, "percentage_allocation": n}.
        # Look up the feature-state id for this flag first.
        state_id = self._feature_state_id(feature_id)
        # PUT the new state: enabled, control value, and the variant weights.
        # Docs: PUT /api/v1/features/featurestates/{feature_state_id}/
        return self._request("PUT", f"/api/v1/features/featurestates/{state_id}/", {
            "enabled": True,
            "feature_state_value": "control",
            "multivariate_feature_state_values": allocations,
        })

    # Enable or disable a flag in this environment.
    def set_enabled(self, feature_id, enabled):
        # Look up the feature-state id for this flag first.
        state_id = self._feature_state_id(feature_id)
        # PUT just the enabled switch, leaving the value and weights alone.
        return self._request("PUT", f"/api/v1/features/featurestates/{state_id}/", {
            "enabled": enabled,
        })

    # Kill-switch: send 100% of traffic to control and disable the experiment.
    def kill_switch(self, feature_id):
        # Look up the feature-state id for this flag first.
        state_id = self._feature_state_id(feature_id)
        # PUT the state with the control value and no variant weights:
        # every visitor now sees the control, which is the rollback.
        return self._request("PUT", f"/api/v1/features/featurestates/{state_id}/", {
            "enabled": True,
            "feature_state_value": "control",
            "multivariate_feature_state_values": [],
        })

    # Fetch the organisation audit log for this project (read-only, for the UI).
    def audit(self, limit=20):
        # GET the project's audit entries, newest first.
        # Docs: GET /api/v1/projects/{project_id}/audit/?page_size={limit}
        data = self._request("GET", f"/api/v1/projects/{self.project_id}/audit/?page_size={limit}")
        # Return the paginated results list.
        return data.get("results", data) if isinstance(data, dict) else data


# The mock client: behaves like the live client but stores flags in a JSON file.
# Use it when no Flagsmith API key is configured, so the demo runs offline.
class MockFlagsmithClient:
    # Create a mock client backed by one JSON state file.
    def __init__(self, state_path):
        # Remember where the mock state lives on disk.
        self.state_path = state_path
        # Load any previously saved mock flags, or start empty.
        self._state = self._load()

    # Load the mock state file, returning an empty store when it is missing.
    def _load(self):
        # Start with an empty store: no flags yet, next id is 1.
        if not os.path.exists(self.state_path):
            return {"next_id": 1, "flags": {}}
        # Read and parse the saved state file.
        with open(self.state_path, "r", encoding="utf-8") as handle:
            return json.load(handle)

    # Save the current mock state back to disk.
    def _save(self):
        # Make sure the state file's directory exists.
        os.makedirs(os.path.dirname(self.state_path) or ".", exist_ok=True)
        # Write the state as indented JSON so a human can read it too.
        with open(self.state_path, "w", encoding="utf-8") as handle:
            json.dump(self._state, handle, indent=2)

    # Create a multivariate flag in the mock store and return its record.
    def create_flag(self, name, description, default_value="control"):
        # Take the next free id and advance the counter.
        flag_id = self._state["next_id"]
        self._state["next_id"] += 1
        # Build the flag record in the same shape the live API returns.
        flag = {
            "id": flag_id,
            "name": name,
            "description": description,
            "type": "MULTIVARIATE",
            "default_value": default_value,
            "enabled": True,
            "variants": [],
            "weights": {},
            "experiment_active": False,
        }
        # Store the flag under its id (as a string, since JSON keys are strings).
        self._state["flags"][str(flag_id)] = flag
        # Persist the new flag immediately.
        self._save()
        # Hand the flag record back to the caller.
        return flag

    # Add one multivariate variant to a mock flag.
    def add_variant(self, feature_id, key, value, weight):
        # Look the flag up by id; fail clearly if it does not exist.
        flag = self._state["flags"].get(str(feature_id))
        if flag is None:
            raise FlagsmithError(f"Mock flag {feature_id} not found.")
        # Build the variant record with its key, value and traffic weight.
        variant = {"key": key, "value": value, "weight": weight}
        # Append it to the flag's variant list.
        flag["variants"].append(variant)
        # Record the weight in the flag's weight map too.
        flag["weights"][key] = weight
        # Persist the change.
        self._save()
        # Hand the variant back to the caller.
        return variant

    # List all mock flags.
    def list_feature_states(self):
        # Return the flag records as a plain list.
        return list(self._state["flags"].values())

    # Set the traffic weights for a mock flag's variants.
    def set_weights(self, feature_id, allocations):
        # allocations is a list of {"key": variant_key, "percentage_allocation": n}.
        # Look the flag up by id; fail clearly if it does not exist.
        flag = self._state["flags"].get(str(feature_id))
        if flag is None:
            raise FlagsmithError(f"Mock flag {feature_id} not found.")
        # Replace the flag's weight map with the new allocations.
        flag["weights"] = {
            item["key"]: item["percentage_allocation"] for item in allocations
        }
        # Mark the experiment as active now that traffic is flowing.
        flag["experiment_active"] = True
        # Persist the change.
        self._save()
        # Hand the flag back to the caller.
        return flag

    # Enable or disable a mock flag.
    def set_enabled(self, feature_id, enabled):
        # Look the flag up by id; fail clearly if it does not exist.
        flag = self._state["flags"].get(str(feature_id))
        if flag is None:
            raise FlagsmithError(f"Mock flag {feature_id} not found.")
        # Flip the enabled switch.
        flag["enabled"] = enabled
        # Persist the change.
        self._save()
        # Hand the flag back to the caller.
        return flag

    # Kill-switch: send 100% of traffic to control and mark the experiment stopped.
    def kill_switch(self, feature_id):
        # Look the flag up by id; fail clearly if it does not exist.
        flag = self._state["flags"].get(str(feature_id))
        if flag is None:
            raise FlagsmithError(f"Mock flag {feature_id} not found.")
        # Reset every variant weight to zero except control, which gets 100.
        flag["weights"] = {key: (100 if key == "control" else 0) for key in flag["weights"]}
        # Mark the experiment as no longer active.
        flag["experiment_active"] = False
        # Persist the rollback.
        self._save()
        # Hand the flag back to the caller.
        return flag

    # The mock has no server-side audit log; return an empty list.
    def audit(self, limit=20):
        # FlagPilot keeps its own audit log, so the mock returns nothing here.
        return []


# Build the right client from the environment: live when a key is set, mock otherwise.
def client_from_env(state_dir):
    # Read the mode: "live" for the real API, anything else means mock.
    mode = os.environ.get("FLAGSMITH_MODE", "mock").lower()
    # Read the Flagsmith Cloud API URL, defaulting to the public cloud.
    api_url = os.environ.get("FLAGSMITH_API_URL", DEFAULT_API_URL)
    # Read the Organisation API token, if one was provided.
    api_key = os.environ.get("FLAGSMITH_API_KEY", "")
    # Read the numeric project id the flags belong to.
    project_id = os.environ.get("FLAGSMITH_PROJECT_ID", "")
    # Read the environment key for the demo environment.
    environment_key = os.environ.get("FLAGSMITH_ENVIRONMENT_KEY", "")
    # Live mode needs all three credentials; if any is missing, fall back to mock.
    if mode == "live" and api_key and project_id and environment_key:
        # All credentials are present, so build the live client.
        return "live", LiveFlagsmithClient(api_key, project_id, environment_key, api_url)
    # Anything else means mock mode: no key needed, demo runs offline.
    mock_path = os.path.join(state_dir, "mock_flagsmith.json")
    # Build the mock client backed by its state file.
    return "mock", MockFlagsmithClient(mock_path)
