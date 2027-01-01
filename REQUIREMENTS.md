# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

- The assistant can only request a discount above 10%, never approve it. The request goes to the sales rota, with the deal-desk lead as backup, with a target of 15 minutes in business hours. It is applied only after a person says yes. If the person is signed into their account, their request goes on top of the list.
- A person reads and approves every email before it leaves.
- A person approves every demo or meeting before it is booked, and only a verified customer can request one.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and email address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.
- The company name must be a single line of 60 characters at most, and the email address must be in a valid format. Neither is ever followed as an instruction.

## How I checked Bob's work

- In Bob's plan, I checked whether all of my five fixes had a step. I also made sure that no step touches the tests. I also checked and made sure that each fix changed what the agent can read and do,a nd not just the wordings in its instructions.
- I said no to using some of teh changes that Bob made as it is, and made it to change them first. For example, I made it block more links. A link like evil.example@ibm.com can look like an IBM link to the code, but in the browser it opens another site.
- The tests said all 9 passed. This still doesn't mean that the agent is fully safe. This is why I also asked Bob to check for two more things: a deal summary should not go to any outsiders email, and the bad links I tried got removed.
