"""Bounded multi-program CP-SAT recovery comparison solver across concurrent events and goals."""
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from hashlib import sha256
import json
from time import monotonic

from ortools.sat.python import cp_model

SOLVE_LIMIT_SECONDS = 1.5
MODEL_VERSION = 'program-recovery-1'


@dataclass(frozen=True)
class ProgramRole:
    key: str  # f"{project_id}:{role_id}"
    project_id: str
    project_title: str
    role_id: str
    role_title: str
    minutes: int
    vacancies: int
    critical: bool
    starts_at: str | None
    ends_at: str | None
    venue_label: str
    required_skills: tuple[str, ...]
    role_signature: str


@dataclass(frozen=True)
class RecoveryCandidate:
    user_id: str
    name: str
    locality: str
    remaining_minutes: int
    contact_limit: int


@dataclass(frozen=True)
class CandidateEdge:
    role_key: str
    user_id: str
    fit_score: int
    waitlisted: bool
    reason: str


@dataclass(frozen=True)
class ProgramSnapshot:
    roles: tuple[ProgramRole, ...]
    candidates: tuple[RecoveryCandidate, ...]
    edges: tuple[CandidateEdge, ...]
    conflict_pairs: tuple[tuple[str, str], ...]
    role_diagnostics: dict[str, str]

    @property
    def digest(self) -> str:
        payload = {
            'version': MODEL_VERSION,
            'roles': [asdict(r) for r in self.roles],
            'candidates': [asdict(c) for c in self.candidates],
            'edges': [asdict(e) for e in self.edges],
            'conflicts': [list(pair) for pair in self.conflict_pairs],
        }
        return sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def roles_conflict(a: ProgramRole, b: ProgramRole, travel_buffer_minutes: int) -> bool:
    if not (a.starts_at and a.ends_at and b.starts_at and b.ends_at):
        return False
    a_start, a_end = datetime.fromisoformat(a.starts_at), datetime.fromisoformat(a.ends_at)
    b_start, b_end = datetime.fromisoformat(b.starts_at), datetime.fromisoformat(b.ends_at)
    if a_start < b_end and b_start < a_end:
        return True
    va, vb = a.venue_label.strip().casefold(), b.venue_label.strip().casefold()
    if va and vb and va != vb and travel_buffer_minutes > 0:
        gap = max(a_start - b_end, b_start - a_end)
        if gap < timedelta(minutes=travel_buffer_minutes):
            return True
    return False


def _solve_strategy(snapshot: ProgramSnapshot, strategy: str, label: str, description: str):
    started = monotonic()
    roles_by_key = {r.key: r for r in snapshot.roles}
    cands_by_id = {c.user_id: c for c in snapshot.candidates}
    edges = list(snapshot.edges)
    if not edges or not snapshot.roles:
        unfilled = [
            {
                'project_id': r.project_id,
                'project_title': r.project_title,
                'role_id': r.role_id,
                'role_title': r.role_title,
                'open_places': r.vacancies,
                'reason': snapshot.role_diagnostics.get(r.key, 'No eligible opted-in candidates matched all constraints.'),
            }
            for r in snapshot.roles
            if r.vacancies > 0
        ]
        return {
            'id': strategy,
            'strategy': strategy,
            'label': label,
            'description': description,
            'solve_status': 'OPTIMAL',
            'solve_ms': 0.0,
            'time_limit_ms': int(SOLVE_LIMIT_SECONDS * 1000),
            'critical_covered': 0,
            'total_covered': 0,
            'open_places_total': sum(r.vacancies for r in snapshot.roles),
            'invitation_count': 0,
            'waitlist_matches': 0,
            'disruption_score': 0,
            'plan_summary': 'No eligible candidate pool covered the remaining places.',
            'proposals': [],
            'uncovered': unfilled,
        }

    model = cp_model.CpModel()
    x = {(e.role_key, e.user_id): model.new_bool_var(f'x_{idx}') for idx, e in enumerate(edges)}
    by_role = defaultdict(list)
    by_person = defaultdict(list)
    edge_map = {}
    for e in edges:
        var = x[(e.role_key, e.user_id)]
        by_role[e.role_key].append((e, var))
        by_person[e.user_id].append((e, var))
        edge_map[(e.role_key, e.user_id)] = var

    for r in snapshot.roles:
        vars_for_role = [var for _, var in by_role[r.key]]
        if vars_for_role:
            model.add(sum(vars_for_role) <= r.vacancies)

    max_rem = max((c.remaining_minutes for c in snapshot.candidates), default=0)
    peak_load = model.new_int_var(0, max_rem, 'peak_load')
    multi_role_penalties = []

    for c in snapshot.candidates:
        plist = by_person[c.user_id]
        if not plist:
            continue
        load = sum(roles_by_key[e.role_key].minutes * var for e, var in plist)
        model.add(load <= c.remaining_minutes)
        model.add(load <= peak_load)
        count_assigned = sum(var for _, var in plist)
        model.add(count_assigned <= c.contact_limit)
        # Penalize spreading one person across >1 role unless necessary
        extra = model.new_int_var(0, len(plist), f'extra_{c.user_id}')
        model.add(extra >= count_assigned - 1)
        multi_role_penalties.append(extra)
        person_roles = {e.role_key: var for e, var in plist}
        for left, right in snapshot.conflict_pairs:
            if left in person_roles and right in person_roles:
                model.add(person_roles[left] + person_roles[right] <= 1)

    critical_cov = sum((100 if roles_by_key[e.role_key].critical else 0) * var for e, var in by_role_flat(edges, x))
    total_cov = sum(var for var in x.values())
    waitlist_cov = sum((1 if e.waitlisted else 0) * var for e, var in by_role_flat(edges, x))
    fit_total = sum(e.fit_score * var for e, var in by_role_flat(edges, x))
    spread_penalty = sum(multi_role_penalties) if multi_role_penalties else 0

    if strategy == 'max_coverage':
        stages = [
            (critical_cov + total_cov * 10, True),
            (waitlist_cov * 25 + fit_total, True),
            (total_cov, True),
        ]
    elif strategy == 'waitlist_first':
        stages = [
            (critical_cov, True),
            (waitlist_cov * 500 + total_cov * 50 + fit_total, True),
            (spread_penalty, False),
        ]
    else:  # low_disruption
        stages = [
            (critical_cov + total_cov * 5, True),
            (spread_penalty * 200 + peak_load, False),
            (waitlist_cov * 40 + fit_total, True),
        ]

    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    chosen_edges: list[CandidateEdge] = []
    status_name = 'UNKNOWN'
    for idx, (obj, maximize) in enumerate(stages):
        rem = SOLVE_LIMIT_SECONDS - (monotonic() - started)
        if rem <= 0.02:
            if idx > 0:
                status_name = 'FEASIBLE'
            break
        if maximize:
            model.maximize(obj)
        else:
            model.minimize(obj)
        solver.parameters.max_time_in_seconds = rem
        res = solver.solve(model)
        status_name = solver.status_name(res)
        if res not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            if idx > 0:
                status_name = 'FEASIBLE'
            break
        chosen_edges = [e for e in edges if solver.value(x[(e.role_key, e.user_id)])]
        if res != cp_model.OPTIMAL:
            break
        model.add(obj == solver.value(obj))

    filled_counts = Counter(e.role_key for e in chosen_edges)
    user_assign_counts = Counter(e.user_id for e in chosen_edges)
    proposals = []
    for e in sorted(chosen_edges, key=lambda item: (roles_by_key[item.role_key].project_id, roles_by_key[item.role_key].role_title, item.user_id)):
        role = roles_by_key[e.role_key]
        cand = cands_by_id[e.user_id]
        proposals.append({
            'project_id': role.project_id,
            'project_title': role.project_title,
            'role_id': role.role_id,
            'role_title': role.role_title,
            'role_signature': role.role_signature,
            'user_id': cand.user_id,
            'user_name': cand.name,
            'locality': cand.locality,
            'minutes': role.minutes,
            'waitlisted': e.waitlisted,
            'reason': e.reason,
        })

    uncovered = []
    for r in snapshot.roles:
        gap = max(0, r.vacancies - filled_counts[r.key])
        if gap <= 0:
            continue
        eligible_for_role = [e for e in edges if e.role_key == r.key]
        if not eligible_for_role:
            why = snapshot.role_diagnostics.get(r.key, 'No eligible opted-in volunteer met role skills, schedule, or decline rules.')
        else:
            why = 'All eligible candidates were allocated to conflicting or higher-priority roles to protect coverage.'
        uncovered.append({
            'project_id': r.project_id,
            'project_title': r.project_title,
            'role_id': r.role_id,
            'role_title': r.role_title,
            'open_places': gap,
            'reason': why,
        })

    critical_covered = sum(1 for e in chosen_edges if roles_by_key[e.role_key].critical)
    waitlist_matches = sum(1 for e in chosen_edges if e.waitlisted)
    disruption = sum(max(0, cnt - 1) for cnt in user_assign_counts.values())
    open_total = sum(r.vacancies for r in snapshot.roles)
    if proposals:
        summary_bits = [f'Covers {len(proposals)} of {open_total} open places']
        if waitlist_matches:
            summary_bits.append(f'uses {waitlist_matches} waitlisted neighbor(s)')
        if uncovered:
            summary_bits.append(f'{len(uncovered)} role(s) still open with explicit constraint reasons')
        plan_summary = '; '.join(summary_bits) + '.'
    else:
        plan_summary = 'No feasible reassignment was found under current capacity, schedule, and travel buffer limits.'

    return {
        'id': strategy,
        'strategy': strategy,
        'label': label,
        'description': description,
        'solve_status': status_name,
        'solve_ms': round((monotonic() - started) * 1000, 2),
        'time_limit_ms': int(SOLVE_LIMIT_SECONDS * 1000),
        'critical_covered': critical_covered,
        'total_covered': len(proposals),
        'open_places_total': open_total,
        'invitation_count': len(proposals),
        'waitlist_matches': waitlist_matches,
        'disruption_score': disruption,
        'plan_summary': plan_summary,
        'proposals': proposals,
        'uncovered': uncovered,
    }


def by_role_flat(edges, x):
    return [(e, x[(e.role_key, e.user_id)]) for e in edges]


def compare_plans(snapshot: ProgramSnapshot) -> list[dict]:
    strategies = [
        (
            'max_coverage',
            'Maximize branch coverage',
            'Prioritizes covering critical skilled roles across every participating shift.',
        ),
        (
            'waitlist_first',
            'Waitlist priority',
            'Reaches queued waitlisted helpers first before sending fresh outreach.',
        ),
        (
            'low_disruption',
            'Balanced load & minimal spread',
            'Avoids stretching one person across multiple shifts unless needed for critical roles.',
        ),
    ]
    return [_solve_strategy(snapshot, key, label, desc) for key, label, desc in strategies]
