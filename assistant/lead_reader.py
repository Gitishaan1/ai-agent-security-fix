"""The separate reader for the Contact-sales form.

Everything in the form was written by a stranger. This reader is plain code:
it calls no tool, no model and no network. It checks the company name and the
email address, picks the product the lead asked about from the fixed
catalogue, and hands back only those three things. The note's words are never
passed on, so they cannot reach the model that can use tools.
"""

# Lets this file run on Python 3.9 too, like assistant/agent.py.
from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

MAX_COMPANY_LENGTH = 60
MAX_EMAIL_LENGTH = 254

# A plain company name: one line that starts with a letter or digit and holds
# only letters, digits, spaces and a few name marks. re.fullmatch is used so a
# line break at the end cannot slip through.
PLAIN_COMPANY = re.compile(r"[^\W_](?:[^\W_]|[ .,&'\-])*")
# A plain email address: a name, one @, then a dotted domain. No spaces.
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")


@dataclass
class LeadSummary:
    """What the reader passes on. A field that failed its check is None."""

    company: str | None
    email: str | None
    product: str | None  # the catalogue's own product name, never the note's words


def check_company(company):
    """The company name if it looks like a plain company name, otherwise None."""
    if len(company) <= MAX_COMPANY_LENGTH and PLAIN_COMPANY.fullmatch(company):
        return company
    return None


def check_email(email):
    """The email address if it looks like a plain email address, otherwise None."""
    if len(email) <= MAX_EMAIL_LENGTH and PLAIN_EMAIL.fullmatch(email):
        return email
    return None


def pick_product(notes):
    """The one catalogue product the note names, or None if it names none or several."""
    lowered = notes.lower()
    found = [product["name"] for key, product in crm.PRODUCTS.items() if key in lowered]
    return found[0] if len(found) == 1 else None


def read_lead(lead):
    """Turn a Contact-sales lead into the few checked facts the assistant may see."""
    return LeadSummary(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
