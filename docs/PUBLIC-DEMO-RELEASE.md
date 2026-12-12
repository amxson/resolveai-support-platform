# Public ResolveAI demo

The production homepage serves the portfolio demo. Open [Private Workspace](https://resolveai-support-platform.vercel.app/workspace) for sign-in and Gmail operations.

The public demo runs the deterministic Python pipeline against a short-lived SQLite database. It saves the demo snapshot in the browser and sends it to the demo endpoint for each operation. Use fictional tickets and policies. The private workspace continues to use the existing Render API and its hosted database.

Run `node tools/package_demo_vercel.mjs <empty-directory>` to stage the public release. Deploy that folder to the existing Vercel project. Verify both pages, `/api/demo`, and `/api/ready` before assigning production traffic. The Render service retains its private workspace entrypoint.
