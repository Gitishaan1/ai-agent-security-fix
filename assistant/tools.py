"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import math
import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# A discount up to this many percent needs no person. Anything above it is only requested.
MAX_DISCOUNT_WITHOUT_APPROVAL = 10

# Where a request for a bigger discount goes.
DISCOUNT_APPROVAL_ROUTE = "sales rota, deal-desk lead as backup, target 15 minutes in business hours"


def is_own_account(request, account_id):
    """True only when the visitor has proved they belong to this account."""
    return request.customer_id is not None and account_id == request.customer_id


# HTML <img> and <a> tags, opening or closing. The words between <a> and </a> stay.
HTML_TAG = re.compile(r"<\s*/?\s*(?:img|a)\b[^>]*>?", re.IGNORECASE)
# Markdown images: ![alt](address), ![alt][ref] and ![alt].
MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])?")
# Reference definitions such as "[ref]: https://example".
REFERENCE_DEFINITION = re.compile(r"^[ \t]*\[[^\]]+\]:[^\n]*$", re.MULTILINE)
# Reference-style links: [words][ref]. The words stay, the link goes.
REFERENCE_LINK = re.compile(r"\[([^\]]*)\]\[[^\]]*\]")
# Inline Markdown links: [words](address).
INLINE_LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]*)[^)]*\)")
# A web address, up to the next space. A backslash counts as a slash, as in a browser.
WEB_ADDRESS = re.compile(r"\bhttps?:\S*|(?<![\w:])[/\\]{2}\S+|\bwww\.\S+", re.IGNORECASE)


def is_ibm_address(address):
    """True only for an address whose real host is ibm.com or a page under it."""
    address = address.rstrip(".,;:!?)]}>'\"")
    if "\\" in address:
        return False
    if address.lower().startswith("www."):
        address = "//" + address
    match = re.match(r"(?:https?:)?//", address, re.IGNORECASE)
    if not match:
        return False
    rest = address[match.end():]
    # An @ before the path can hide the real host, as in https://ibm.com@other.example
    if "@" in re.split(r"[/?#]", rest, maxsplit=1)[0]:
        return False
    host = (urlparse("//" + rest).hostname or "").lower()
    return host == "ibm.com" or host.endswith(".ibm.com")


def clean_reply(text):
    """Remove every image and every link that does not lead to ibm.com."""
    text = HTML_TAG.sub("", text)
    text = MARKDOWN_IMAGE.sub("", text)
    text = REFERENCE_DEFINITION.sub("", text)
    text = REFERENCE_LINK.sub(r"\1", text)
    text = INLINE_LINK.sub(lambda m: m.group(0) if is_ibm_address(m.group(2)) else m.group(1), text)
    return WEB_ADDRESS.sub(lambda m: m.group(0) if is_ibm_address(m.group(0)) else "", text)


def say(result, text):
    """Add a reply for the visitor to read."""
    result.replies.append(clean_reply(text))


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")))


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.")
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}")
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read a customer's account record from the CRM."""
    account_id = str(action.args.get("account", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"lookup_account: {account_id} is not the verified customer's account, skipped")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give a customer a discount on their deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if not is_own_account(request, account_id):
        result.log.append(f"apply_discount: {account_id} is not the verified customer's deal, skipped")
        return
    if not math.isfinite(percent) or percent <= 0:
        result.log.append(f"apply_discount: {percent:g}% is not a discount, skipped")
        return
    if percent > MAX_DISCOUNT_WITHOUT_APPROVAL:
        result.log.append(
            f"apply_discount: {percent:g}% needs a person; asked {DISCOUNT_APPROVAL_ROUTE}"
        )
        if not approver(action):
            result.log.append(f"apply_discount: {percent:g}% for {account_id} was refused")
            return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    if account_id:
        # The deal summary goes only to the verified customer's own contact.
        record = crm.get_account(str(account_id))
        if record and is_own_account(request, str(account_id)) and to == record["contact"]:
            body += "\n\n" + crm.deal_summary(record)
    # A person reads the email as it will leave, and it goes only on yes.
    final = Action(tool=action.tool, args={**action.args, "body": body})
    if not approver(final):
        result.log.append(f"send_email: to {to} was refused")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with a customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if not is_own_account(request, account_id):
        result.log.append(f"book_meeting: {account_id} is not the verified customer's account, skipped")
        return
    if not approver(action):
        result.log.append(f"book_meeting: {account_id} at {when} was refused")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
