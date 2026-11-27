# LocalHands Supabase settings

Use a dedicated LocalHands project. Follow the [account setup and verification guide](../../docs/account-workflow.md) for the order of operations.

| Auth email | Suggested subject | HTML to paste |
| --- | --- | --- |
| Confirm sign up | Confirm your LocalHands email | [confirm.html](confirm.html) |
| Reset password | Reset your LocalHands password | [recovery.html](recovery.html) |

Set the project's Site URL to the LocalHands origin, with no trailing slash. The link places the single-use token in the URL fragment so the browser does not send it with the page request. LocalHands removes the fragment and presents a confirmation button or password form. Opening the email link alone leaves the token unused.

For a new hosted PostgreSQL database, apply [private-schema.sql](private-schema.sql) once as the database administrator. It creates the app tables, enables row-level security, and grants the `relaygraph_app` role only the access the API needs. The role starts without login access. In an administrator `psql` session, use `\password relaygraph_app` to set a password without putting it in a SQL file or command history, then run `alter role relaygraph_app login;`.

Use the session pooler host from the project’s Connect panel if direct IPv6 is unavailable. In session mode, connect as `relaygraph_app.<project-ref>` on port 5432. Set `DATABASE_SCHEMA=relaygraph` and the TLS-verified connection URI in the API environment. Keep the schema out of Supabase’s exposed schemas. The API is responsible for project and user authorization.

Use the publishable key for Auth requests. LocalHands does not require the Supabase service-role key. Keep PostgreSQL and SMTP credentials in their respective server-side settings.
