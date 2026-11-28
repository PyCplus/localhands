# LocalHands AI-use disclosure

*Ethan Barrett · CSC Winter Sparkathon*

I made LocalHands’ product planning and architecture decisions and implemented its core algorithms for task validation, volunteer matching, and recovery after a cancellation. I used Google’s OR-Tools CP-SAT library to solve the constraint models I implemented.

## What I built

- **Task plan validation.** I wrote a dependency graph validator that follows each task’s prerequisites and detects cycles. It also rejects duplicate task IDs and references to tasks outside the plan. The application checks those prerequisites before allowing work to be marked complete. [Task validation source](../services/api/app/domain.py#L23)
- **Volunteer assignment.** I modeled each eligible task–volunteer pair as a yes-or-no decision. The solver maximizes the number of covered tasks subject to requirements such as skills, available time, and prior declines. Pending invitations and accepted assignments are fixed in the model, and completed work counts toward the volunteer’s time budget. [Assignment source](../services/api/app/domain.py#L74) · [Solver explanation](solver.md)
- **Replacement matching.** For a vacancy, I implemented checks for opt-in, required skills, remaining time, location fit, and known schedule conflicts. The solver seeks to fill as many open places as possible. If it proves that coverage is optimal and time remains, it seeks the best candidate fit at that coverage. Confirmed volunteers keep their assignments. The host decides whom to invite, and the replacement decides whether to accept. The Guided Demo shows this workflow when the fictional garden’s carpenter cancels. [Recruitment source](../services/api/app/recruitment_engine.py#L62) · [Guided Demo](https://localhands.ameliorateconditions.com/demo?demo=1&fresh=1)

## Where I used AI assistance

I used OpenAI Codex to help develop the interface and supporting application code, debug behavior, write tests and documentation, and build the demo’s fictional scenarios. Codex helped document my decisions in `AGENTS.md` and verify flows with TypeScript, Python, and browser checks.

The submitted app runs matching and recovery through OR-Tools with explicit constraints. The demo runs those algorithms on fictional records in an isolated database. Task plans can be created manually or started from a labeled workshop template. The optional generative AI planning adapter is unconfigured in the hosted app.
