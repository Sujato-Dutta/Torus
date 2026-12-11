"""Stable execution contracts shared by approvals, routing and independent reviews."""

from . import db


def contract_signature(task):
    return db.digest({key: task.get(key) for key in (
        "id", "title", "description", "acceptance", "dependencies", "budget_usd",
        "deadline", "role", "acceptance_revision", "orchestration",
    )})
