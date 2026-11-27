# How assignment optimization works

For each unfinished task and eligible person, CP-SAT creates a binary assignment variable. Eligibility requires every declared skill, opt-in, availability, and no recorded task/person decline. Each task is assigned once or explicitly uncovered. Each person's unfinished work plus completed effort cannot exceed their project budget. Pending invitations and accepted commitments are fixed assignments, so recovery preserves them.

First maximize task coverage, with equal task priority in the current UI. If that stage proves optimal, fix the coverage and minimize a second integer objective: maximum utilization (0–1000) minus 1001 times retained valid previous proposals. One retained proposal therefore takes priority over any possible utilization improvement. Worker count is one; stages share a five-second budget. A feasible result is labeled feasible rather than proven optimal if any required optimization stage remains unproven.

An independent tiny-instance enumeration test compares coverage to the exact best coverage across random small problems. A deliberate greedy trap verifies why simply assigning the first eligible person is insufficient. Tests also check locked commitments, no overbooking, and completed-effort accounting.

Graph dependencies define execution order. They do not prevent assignment of a future task; completion is rejected while a prerequisite remains unfinished. This model allocates effort, not calendar time. Capacity is project-specific, not a promise that the person has no conflicts elsewhere.

Unmatched explanations distinguish missing eligibility from competition/capacity. They do not claim every uncovered task is impossible in all plans. Explanations are built from actual solver inputs and outputs, not invented by a language model.

Reference: [OR-Tools CP-SAT documentation](https://developers.google.com/optimization/cp/cp_solver/).
