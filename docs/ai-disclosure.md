# AI-use disclosure — draft for the team to review

Codex assisted with product planning, architecture, the AGENTS.md guide, interface design, application code, backend domain rules, tests, and documentation. The team should review this statement, add any other assistants/tools used, and describe the work and decisions they personally performed before submitting it.

The later community-platform expansion was also assisted by Codex: opportunity discovery, event/goal details, volunteer roles, supplies, private profiles/location filters, contribution recognition, badges, rankings, and targeted in-app announcements. The included community-garden, workshop, and food-drive examples are explicitly labeled sample/template content. Their artwork is hand-authored SVG in source, not evidence of real events. Real contribution totals come from host-confirmed database entries rather than generated examples.

The current application includes manual planning and a labeled programming-workshop template. It has an optional planning-service adapter boundary, but no live AI provider is configured or verified. Do not describe the starter template as AI planning during the demo.

Volunteer assignment is computed by Google's OR-Tools CP-SAT mathematical optimizer. It is not an AI-generated list. The backend enforces required skills, capacity, project participation, declined-task exclusions, and preserved commitments. Humans approve invitations and accept work.

Codex performed TypeScript/build checks, automated Python domain/API tests, and browser inspection. These checks do not replace team understanding, real-user testing, hosted deployment verification, or native device testing.

Before submission, the team should be able to explain: what a directed acyclic graph is; how cycles are detected; what the solver variables/constraints mean; how proposal, invitation, and commitment differ; why accepted work stays fixed during recovery; what data is persisted; and what remains incomplete.

Technologies used: TypeScript, React, React Native/Expo/Expo Router (web export), CSS, Lucide icons, Python, FastAPI, Pydantic, SQLAlchemy, SQLite, Supabase PostgreSQL, OR-Tools CP-SAT, Pytest, httpx, pnpm, uv, Google Fonts (DM Sans and Manrope), and prepared Docker/GitHub Actions configuration. The hackathon demo uses a temporary SQLite database. Codex helped implement its fictional fixtures and verify the signup, recommendations, host recruitment, and recovery flows through the app.
