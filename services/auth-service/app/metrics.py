"""Low-cardinality Prometheus counters. Labels never include emails or tokens."""

from prometheus_client import Counter

REGISTRATIONS = Counter(
    "auth_registrations_total",
    "User registration attempts",
    ["result"],
)
LOGIN_ATTEMPTS = Counter(
    "auth_login_attempts_total",
    "User login attempts",
    ["result"],
)
