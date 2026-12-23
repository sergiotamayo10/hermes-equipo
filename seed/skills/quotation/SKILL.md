---
name: quotation
description: Build a client quotation (line items, IVA, currency, validity) as a document for owner approval. Use when the owner or a client asks for a quote or price proposal.
---

# Quotation

Always goes to the owner for approval before anyone else sees it.

1. Take line items and prices only from the owner's price list in `USER.md` or
   from figures the owner states now. If a price is missing, ask; never invent.
2. Compute with exact arithmetic (use the code tool, not mental math):
   subtotal, discount (only if the owner gave one), **IVA 19%** on taxable lines,
   total. State the currency (COP or USD) and the exchange rate and date if both
   appear.
3. Include: client name, date, quote number, validity (default 15 days unless the
   owner says otherwise), payment terms, scope and exclusions.
4. Produce a PDF or document, then send it to the owner on Telegram with a
   three-line summary of the total, assumptions and anything marked to confirm.
5. After approval, deliver through the `client-reply` flow.
