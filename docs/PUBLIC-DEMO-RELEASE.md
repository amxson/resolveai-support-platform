# Public ResolveAI demo

The production homepage serves the portfolio demo. Open [Private Workspace](https://resolveai-support-platform.vercel.app/workspace) for sign-in and Gmail operations.

The public demo runs the Python triage service against a short-lived SQLite database. It saves the demo snapshot in the browser and sends it to the demo endpoint for each operation. Use fictional tickets and policies. The private workspace continues to use the existing Render API and its hosted database.

Run `node tools/package_demo_vercel.mjs <empty-directory>` to stage the public release. Deploy that folder to the existing Vercel project. Verify both pages, `/api/demo`, and `/api/ready` before assigning production traffic. The Render service retains its private workspace entrypoint.

## Live AI triage

Without a key the demo runs on keyword rules. To turn the model on:

1. In the [OpenAI platform](https://platform.openai.com/), create a key in a project used only for this demo. Use prepaid credit and leave auto-recharge off.
2. In the Vercel project, add `TRIAGE_OPENAI_API_KEY` as a sensitive environment variable, then redeploy.
3. Create a ticket and check that its engine is `gpt-6-luna`. "Rules fallback" means the call failed, and the ticket's audit events give the reason.

| Variable | Default | Purpose |
| --- | --- | --- |
| `TRIAGE_OPENAI_API_KEY` | empty | Turns live triage on |
| `TRIAGE_MODEL` | `gpt-6-luna` | OpenAI model |
| `TRIAGE_CALLS_PER_CLIENT_HOUR` | `10` | Calls per visitor IP address |
| `TRIAGE_CALLS_PER_DAY` | `200` | Calls in total |

Vercel can run several copies of the function and each copy counts separately, so these limits slow abuse but do not cap the bill. The prepaid credit does: when it runs out, the demo goes back to keyword rules.

To turn the model off, remove the key and redeploy.
