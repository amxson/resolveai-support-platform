# Triage evaluation set

`tickets_labeled.csv` has 60 fictional tickets, each with one category and one priority. The tickets and first labels were written with an AI assistant. A second AI-assisted pass relabeled every ticket from its text alone, before any classifier output was looked at, and the differences were settled with the rules below. Nobody has labeled them by hand, so read the scores as a regression check, not as accuracy on real customer mail.

## Priority rules

These follow the escalation section of `legacy-cli/knowledge/support_policies.md`.

- **Urgent:** the customer needs it today, or says it is urgent.
- **High:** account access, money already taken or owed, safety, a delivery that will go missing or miss a stated date, or a bug that blocks a purchase.
- **Medium:** someone on the team has to act, but none of the above applies.
- **Low:** a question, or a minor bug with no loss.

When a ticket raises two problems, the category is the one with money at risk.

## Changes made in the second pass

Seventeen priorities changed and no categories did.

| Tickets | Change | Why |
| --- | --- | --- |
| 002, 003, 006 | High to Medium | The bug does not block a purchase |
| 007 | Medium to Low | The customer calls it a minor bug |
| 013, 014, 017 | Medium to High | Money was taken or is owed |
| 018, 021 | Low to Medium | Someone has to process the return or refund |
| 026 | Medium to High | A user cannot sign in |
| 029 | Urgent to High | Safety risk, but no same-day request |
| 034 | High to Medium | Same as the other damaged items |
| 036, 051, 057 | High to Medium | Late, with no stated deadline |
| 038 | Medium to High | The parcel ships tomorrow to a wrong address |
| 053 | High to Medium | A normal cancel-and-refund request |

EVAL-054 (broken lamp, charged twice) could be Damaged Product or Payment Issue. It stays Payment Issue under the two-problem rule.
