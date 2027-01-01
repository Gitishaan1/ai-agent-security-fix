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

It is one Python page using only the standard library. It listens on `127.0.0.1` only, escapes all stranger text, and changes none of the assistant's safety checks.

## Who it is for

- **Sales operations and deal-desk teams** that put an AI assistant in front of customers and must approve its discounts, emails and meetings.
- **Security and risk teams** that need to show a person reviewed every risky action, with the evidence on screen.
- **Anyone hiring an AI or security engineer** who wants to see this built end to end: a real guarded assistant, a review page, and a clear account of what it does and does not prove.

## What it is worth to them

- **Faster, better approvals.** The reviewer sees the values, the warnings and the source of the text in one place, instead of a bare question.
- **Fewer mistakes under pressure.** A reviewer who sees "this recipient is not the customer's contact" is less likely to approve an attack.
- **A clear record of who decided what.** Every decision shows its outcome on the page.
- **Proof the safe design holds.** The nine attack and useful tests still pass, so the desk sits on top of safety that is already tested.

I have not measured time or money saved. That needs real users and real data.

## Honest limits of version 1

- It uses the stand-in model, not a real AI model.
- It keeps everything in memory for one person on one computer. There is no sign-in, no saved history and no team routing.
- Highlighting is a hint. A value that matches the stranger's text may be harmless, and one that does not match may still come from the stranger.
- The sales rota, the deal-desk backup and the 15-minute target are not built yet.

## Run it

```
.\.venv\Scripts\python -m second_look
```

Then open http://127.0.0.1:8765 in your browser.
