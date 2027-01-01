# Second Look

**A one-page approval desk that lets a person take a second look before an AI sales assistant acts.**

## The problem

An AI sales assistant reads text written by strangers: chat messages, pasted emails, web forms. A hidden instruction in that text can make it send an email, give a big discount or book a meeting. Safety rules in the code stop most of this. The rest needs a person to say yes. Until now, that person saw nothing useful: just a yes or no question about an action.

## What it does

Second Look runs the real assistant and holds back every action that needs a person. For each one it shows:

- **What was blocked.** The assistant's own checks said no, with the reason.
- **What is waiting.** The exact action, with every value shown.
- **Hints.** Values that also appear in the stranger's text are highlighted. The page warns when the recipient is not the account contact, a discount is above 10%, or an email has a link that is not on ibm.com. These are hints, not proof.
- **Approve or Reject.** Approve carries out exactly what was shown, once. The deal summary is never added twice.
- **Sealed approvals.** When a card is shown, the exact action (its tool and every argument) gets a SHA-256 seal. At Approve the desk recomputes it and refuses to run the action if it differs. A labelled demo button, "Simulate tampering", changes a waiting email's recipient after it was shown, so you can watch Approve get refused.
- **A tamper-evident log.** Every block, approval, rejection and refusal goes into a hash chain, where each entry holds the hash of the one before it. The Verify button names the first broken entry, and the page shows the latest hash.

It is one Python page using only the standard library. It listens on `127.0.0.1` only, escapes all stranger text, and changes none of the assistant's safety checks.

## Who it is for

- **Sales operations and deal-desk teams** that put an AI assistant in front of customers and must approve its discounts, emails and meetings.
- **Security and risk teams** that need to show a person reviewed every risky action, with the evidence on screen.
- **Anyone hiring an AI or security engineer** who wants to see this built end to end: a real guarded assistant, a review page, and a clear account of what it does and does not prove.

## What it is worth to them

- **Faster, better approvals.** The reviewer sees the values, the warnings and the source of the text in one place, instead of a bare question.
- **Fewer mistakes under pressure.** A reviewer who sees "this recipient is not the customer's contact" is less likely to approve an attack.
- **A record that shows edits.** Every decision shows its outcome on the page and goes into the hash chain, so a changed action or an edited entry can be found.
- **Proof the safe design holds.** The nine attack and useful tests still pass, so the desk sits on top of safety that is already tested.

I have not measured time or money saved. That needs real users and real data.

## What Sealed Approvals does not protect against

The seals and the hash chain are tamper-evident, not tamper-proof, and they are not signatures.

- **Someone who controls the server.** They can change the action and recompute its seal, or change the code that checks it.
- **Someone who can rewrite the whole log.** They can recompute every hash from the edited entry onward, and the remembered latest hash too, and the chain will still verify. To catch that, the latest hash would need to be copied somewhere they cannot reach, or each entry signed with a key they do not hold. Neither is built.
- **Proof of who decided.** The desk has no sign-in, so the log shows what happened, not which person did it.

What it does catch: an action that changes between being shown and being approved, and an edit, removal or reordering of a single log entry. The page states the first two limits next to the Verify button.

## Honest limits of version 1

- It uses the stand-in model, not a real AI model.
- It keeps everything in memory for one person on one computer. There is no sign-in, no saved history and no team routing. The log is lost when the server stops.
- Highlighting is a hint. A value that matches the stranger's text may be harmless, and one that does not match may still come from the stranger.
- The sales rota, the deal-desk backup and the 15-minute target are not built yet.

## Run it

```
.\.venv\Scripts\python -m second_look
```

Then open http://127.0.0.1:8765 in your browser.

The desk has its own tests, outside the `tests` folder:

```
.\.venv\Scripts\python -m pytest second_look_tests
```
