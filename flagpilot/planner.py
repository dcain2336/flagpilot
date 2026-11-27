# FlagPilot planner: turns a plain-English prompt into a draft experiment plan.
# Every line below carries a plain-English comment (Scott's rule for contest code).
# No network calls here: the planner is pure rule-based parsing, so it works offline.

# Import the regex module so we can search prompts for patterns like "80/20".
import re
# Import the dataclass helper so a plan can be a small typed record.
from dataclasses import dataclass, field


# A single experiment variant: one version of the thing being tested.
@dataclass
class Variant:
    # The short machine-safe key for this variant (for example "control").
    key: str
    # The human-readable label shown in the plan and the demo (for example "Old onboarding").
    label: str
    # The share of traffic this variant gets, as a whole-number percent.
    weight: int


# The success metric: the one event that decides whether a variant wins.
@dataclass
class Metric:
    # The short machine-safe name of the metric (for example "signup_completed").
    name: str
    # The event name the app sends when the metric happens (for example "signup").
    event: str
    # A plain-English sentence explaining what the metric measures.
    description: str


# A full draft experiment plan, produced by the planner and shown for approval.
@dataclass
class Plan:
    # A short id for this plan, used to approve and apply it later.
    plan_id: str
    # The original prompt the human typed, kept verbatim for the audit trail.
    question: str
    # The one-sentence hypothesis the experiment tests.
    hypothesis: str
    # The short machine-safe name for the Flagsmith flag (for example "onboarding_flow").
    flag_name: str
    # A plain-English description of what the flag controls.
    flag_description: str
    # The list of variants, always starting with the control.
    variants: list = field(default_factory=list)
    # The success metric that decides the winner.
    metric: Metric = None
    # The share of traffic that enters the experiment at all (100 means everyone).
    traffic_percent: int = 100
    # The environment the experiment runs in (for example "production").
    environment: str = "production"
    # Short notes on what could go wrong, shown with the plan.
    risks: list = field(default_factory=list)


# Known metric keywords: each maps words in a prompt to a metric definition.
# The first match wins, so put the most specific patterns first.
METRIC_PATTERNS = [
    # Words about signing up map to the sign-up completion metric.
    (["sign-up", "signup", "sign up", "register", "registration", "onboard"], Metric(
        name="signup_completed",
        event="signup",
        description="Share of visitors who complete sign-up.",
    )),
    # Words about buying map to the purchase completion metric.
    (["purchase", "buy", "checkout", "order", "subscribe"], Metric(
        name="purchase_completed",
        event="purchase",
        description="Share of visitors who complete a purchase.",
    )),
    # Words about clicking map to the click-through metric.
    (["click", "cta", "call to action"], Metric(
        name="cta_clicked",
        event="cta_click",
        description="Share of visitors who click the main call to action.",
    )),
    # Words about coming back map to the 7-day return metric.
    (["retention", "return", "come back", "churn"], Metric(
        name="user_returned_7d",
        event="user_returned",
        description="Share of users who return within 7 days.",
    )),
]


# Turn free text into a short machine-safe slug (lowercase, underscores, no spaces).
def slugify(text):
    # Lowercase everything so the slug is consistent.
    text = text.lower()
    # Replace any run of non-letters/digits with a single underscore.
    text = re.sub(r"[^a-z0-9]+", "_", text)
    # Strip leading and trailing underscores left over from the replacement.
    text = text.strip("_")
    # Fall back to a generic name if nothing usable survived.
    return text or "experiment"


# Pick the success metric by scanning the prompt for known keywords.
def pick_metric(prompt):
    # Lowercase the prompt once so keyword matching is case-insensitive.
    lowered = prompt.lower()
    # Walk the known patterns in order and take the first match.
    for keywords, metric in METRIC_PATTERNS:
        # Check each keyword for this metric against the prompt.
        for keyword in keywords:
            # If the keyword appears, this is the metric to use.
            if keyword in lowered:
                return metric
    # No keyword matched, so default to the sign-up metric.
    return METRIC_PATTERNS[0][1]


# Look for an explicit split like "80/20" or "70-30" in the prompt.
def pick_split(prompt):
    # Search for two numbers separated by a slash or a dash.
    match = re.search(r"(\d{1,3})\s*[/\-]\s*(\d{1,3})", prompt)
    # If no split was written, fall back to an even 50/50 split.
    if not match:
        return 50, 50
    # Read the first number as the control share.
    first = int(match.group(1))
    # Read the second number as the treatment share.
    second = int(match.group(2))
    # Only accept splits that add up to 100 percent.
    if first + second != 100:
        return 50, 50
    # Return the two shares as whole numbers.
    return first, second


# Pull the "new thing" phrase out of a prompt like "new onboarding flow beats the old one".
def pick_subject(prompt):
    # Match "new <words>" and stop at a comparison or filler word (beat/beats, vs, for, to, the...),
    # at a number (a split like 70/30), at punctuation, or at the end of the prompt.
    # The match is lazy, so it takes the shortest phrase that still reaches a stop word.
    match = re.search(
        r"new\s+([a-z][a-z\- ]*?)(?:\s+(?:beats?|vs|versus|outperforms|compared|for|to|that|in|on|with|the)\b|\s+\d|\s*[.,!?]|$)",
        prompt,
        re.I,
    )
    # If that pattern matched, clean the captured words up and use them as the subject.
    if match:
        return match.group(1).strip()
    # Nothing found, so fall back to a generic subject.
    return "feature"


# Build a full draft experiment plan from one natural-language prompt.
def draft_plan(prompt, plan_id="plan-1", environment="production"):
    # Clean up stray whitespace at the ends of the prompt.
    prompt = prompt.strip()
    # Refuse an empty prompt: an experiment needs a real question.
    if not prompt:
        raise ValueError("Prompt must not be empty.")
    # Pick the success metric from the prompt's keywords.
    metric = pick_metric(prompt)
    # Pick the traffic split, defaulting to 50/50.
    control_weight, treatment_weight = pick_split(prompt)
    # Pull the subject being tested out of the prompt.
    subject = pick_subject(prompt)
    # Build the flag name from the subject, so it reads like "onboarding_flow".
    flag_name = slugify(subject)
    # Write a one-sentence hypothesis from the prompt and the metric.
    hypothesis = (
        f"The new {subject} improves {metric.description.lower()} "
        f"compared with the current version."
    )
    # Draft the two variants: the current version and the new version.
    variants = [
        # The control is the current version, shown to the control share of traffic.
        Variant(key="control", label=f"Current {subject}", weight=control_weight),
        # The treatment is the new version, shown to the treatment share of traffic.
        Variant(key="treatment", label=f"New {subject}", weight=treatment_weight),
    ]
    # List the honest risks so the approver sees them before saying yes.
    risks = [
        # A small sample can produce a misleading "winner" by chance.
        "Small samples can mislead: wait for enough conversions before calling a winner.",
        # The metric only counts what the app actually sends, so instrumentation must work.
        "The metric only counts events the app really sends; check the event fires.",
        # A rollback is one click, but users mid-flow may see the old variant change.
        "Rollback is instant, but a visitor mid-sign-up may see the variant change.",
    ]
    # Assemble the plan record and hand it back to the caller.
    return Plan(
        plan_id=plan_id,
        question=prompt,
        hypothesis=hypothesis,
        flag_name=flag_name,
        flag_description=f"Multivariate flag for the {subject} experiment.",
        variants=variants,
        metric=metric,
        traffic_percent=100,
        environment=environment,
        risks=risks,
    )


# Convert a plan into a plain dict so it can be saved as JSON or sent over HTTP.
def plan_to_dict(plan):
    # Build the dict field by field, keeping the same names as the Plan record.
    return {
        "plan_id": plan.plan_id,
        "question": plan.question,
        "hypothesis": plan.hypothesis,
        "flag_name": plan.flag_name,
        "flag_description": plan.flag_description,
        "variants": [
            {"key": v.key, "label": v.label, "weight": v.weight}
            for v in plan.variants
        ],
        "metric": {
            "name": plan.metric.name,
            "event": plan.metric.event,
            "description": plan.metric.description,
        },
        "traffic_percent": plan.traffic_percent,
        "environment": plan.environment,
        "risks": list(plan.risks),
    }


# Rebuild a Plan record from a dict produced by plan_to_dict.
def plan_from_dict(data):
    # Rebuild the metric first, since the Plan needs a Metric object.
    metric = Metric(
        name=data["metric"]["name"],
        event=data["metric"]["event"],
        description=data["metric"]["description"],
    )
    # Rebuild each variant as a Variant object.
    variants = [
        Variant(key=v["key"], label=v["label"], weight=v["weight"])
        for v in data["variants"]
    ]
    # Assemble the Plan record from the dict fields.
    return Plan(
        plan_id=data["plan_id"],
        question=data["question"],
        hypothesis=data["hypothesis"],
        flag_name=data["flag_name"],
        flag_description=data["flag_description"],
        variants=variants,
        metric=metric,
        traffic_percent=data.get("traffic_percent", 100),
        environment=data.get("environment", "production"),
        risks=list(data.get("risks", [])),
    )
