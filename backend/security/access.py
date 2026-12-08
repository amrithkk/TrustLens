from dataclasses import dataclass

@dataclass(frozen=True)
class Actor:
    user_id: str
    role: str
    customer_id: str | None = None

def authorize(actor, operation, owner):
    allowed = {
        "customer": {"read_customer", "answer"},
        "analyst": {"read", "assess", "review"},
        "supervisor": {"read", "assess", "review", "override"},
        "auditor": {"read", "timeline"},
    }
    if operation not in allowed.get(actor.role, set()):
        raise PermissionError("operation denied")
    if actor.role == "customer" and (not owner or actor.customer_id != owner):
        raise PermissionError("object access denied")
