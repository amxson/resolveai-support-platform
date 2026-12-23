# Triage evaluation

`tickets_labeled.csv` has 60 fictional tickets, each with one category and one priority. An AI assistant wrote the tickets and labels, and nobody has labeled them by hand. Read the scores as a regression check, not as accuracy on real customer mail.

```bash
python eval/run_eval.py          # keyword rules, no network
python eval/run_eval.py --live   # also the live model, needs TRIAGE_OPENAI_API_KEY
```

Both write `eval/results.json`. A live run makes 60 model calls. Tickets that fell back to the rules appear under `engines`, so check that count before quoting a live score.

| Engine | Category | Priority |
| --- | ---: | ---: |
| Keyword rules | 51 / 60 | 29 / 60 |
| `gpt-6-luna` (default) | 57 / 60 | 44 / 60 |
| `gpt-6.1-terra` | 55 / 60 | 43 / 60 |

Each model ran once, on December 23, 2026, and no call fell back to the rules. Differences of one or two tickets between the models are noise. `gpt-6-luna` is the default because it costs a tenth as much. `results.json` holds its answers.

`gpt-6-luna` cited a policy on 35 tickets and escalated the other 25 because no quote could be verified. The six demo policies do not cover topics such as tax, SSO or warranty. On priority, it rated five refund requests High where the label is Medium. The prompt was not changed after these results.

## Priority labels

- **Urgent:** the customer needs it today, or says it is urgent.
- **High:** account access, money already taken or owed, safety, a delivery that will go missing or miss a stated date, or a bug that blocks a purchase.
- **Medium:** someone on the team has to act, but none of the above applies.
- **Low:** a question, or a minor bug with no loss.

When a ticket raises two problems, the category is the one with money at risk. The model's prompt contains these same rules and the keyword rules do not, so the model has an advantage on priority.
