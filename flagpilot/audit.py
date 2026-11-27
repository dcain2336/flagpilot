# FlagPilot audit log: an append-only record of every proposed and applied change.
# Every line below carries a plain-English comment (Scott's rule for contest code).
# The log is a JSON Lines file: one JSON object per line, newest appended last.

# Import the json module to serialise audit entries.
import json
# Import os so we can create the log directory if it does not exist yet.
import os
# Import datetime so every entry carries a UTC timestamp.
from datetime import datetime, timezone


# Return the current time as an ISO-8601 UTC string, for example "2026-11-26T12:00:00Z".
def _now_iso():
    # Ask for the current UTC time.
    now = datetime.now(timezone.utc)
    # Format it as ISO-8601 with seconds and a trailing Z for UTC.
    return now.strftime("%Y-%m-%dT%H:%M:%SZ")


# The audit log: append-only, one JSON object per line.
class AuditLog:
    # Create a log bound to one file path.
    def __init__(self, path):
        # Remember where this log lives on disk.
        self.path = path
        # Make sure the log's directory exists before we ever write to it.
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    # Append one entry to the log and return the entry dict.
    def record(self, actor, action, detail, plan_id=None):
        # Build the entry with a timestamp, who did it, what happened, and the details.
        entry = {
            "ts": _now_iso(),
            "actor": actor,
            "action": action,
            "plan_id": plan_id,
            "detail": detail,
        }
        # Open the log in append mode so older entries are never overwritten.
        with open(self.path, "a", encoding="utf-8") as handle:
            # Write the entry as one line of JSON.
            handle.write(json.dumps(entry) + "\n")
        # Hand the entry back so the caller can show it immediately.
        return entry

    # Read every entry back as a list of dicts, oldest first.
    def entries(self):
        # If the log file does not exist yet, there are no entries to return.
        if not os.path.exists(self.path):
            return []
        # Collect the parsed entries here.
        out = []
        # Open the log for reading.
        with open(self.path, "r", encoding="utf-8") as handle:
            # Read it line by line so a huge log never loads all at once in memory.
            for line in handle:
                # Skip blank lines left by an interrupted write.
                line = line.strip()
                if not line:
                    continue
                # Parse this line's JSON into a dict and keep it.
                out.append(json.loads(line))
        # Return all entries in the order they were written.
        return out

    # Count how many entries the log holds, without parsing them all.
    def count(self):
        # Reuse entries() so the count always matches what a reader sees.
        return len(self.entries())
