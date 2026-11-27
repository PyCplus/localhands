"""Pure candidate eligibility, scoring and sparse maximum-coverage allocation."""
import hashlib
import heapq
import json
from datetime import datetime, timezone
from time import monotonic

from ortools.sat.python import cp_model

from .community_domain import distance_km, opportunity_ended

POOL_LIMIT = 200
SHORTLIST_LIMIT = 20
SOLVE_SECONDS = 1.0
ACTIVE_SIGNUPS = {'requested', 'confirmed', 'attended'}


def role_signature(state, role):
    stable_role = {key: role[key] for key in ('id', 'title', 'description', 'minutes', 'slots')}
    stable_role['skills'] = sorted(set(role['skills']))
    if role.get('credential'):
        stable_role['credential'] = role['credential']
    content = {
        'role': stable_role, 'starts_at': state['starts_at'],
        'ends_at': state['ends_at'], 'location': state['location'],
    }
    if state.get('microtask'):
        content['microtask'] = state['microtask']
    if role.get('delivery'):
        content['delivery'] = role['delivery']
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def ended(state):
    return opportunity_ended(state, datetime.now(timezone.utc))


def overlaps(first, second):
    if not first['starts_at'] or not second['starts_at']:
        return False
    return (datetime.fromisoformat(first['starts_at']) < datetime.fromisoformat(second['ends_at'])
            and datetime.fromisoformat(second['starts_at']) < datetime.fromisoformat(first['ends_at']))


def locality_fit(profile, location):
    if profile.get('lat') is not None and location.get('lat') is not None:
        distance = distance_km(profile['lat'], profile['lng'], location['lat'], location['lng'])
        if distance > profile['radius_km']:
            return None
        return max(0, 100 - round(100 * distance / profile['radius_km'])), 'Within your chosen travel radius'
    city = profile.get('city', '').strip().casefold()
    if not city or city != location.get('city', '').strip().casefold():
        return None
    for field in ('region', 'country'):
        own = profile.get(field, '').strip().casefold()
        target = location.get(field, '').strip().casefold()
        if own and target and own != target:
            return None
    return 65, 'Same city'


def fit(state, role, person, *, allow_unlocated=False):
    """person carries only input data. The result is safe for a host to read."""
    profile = person['profile']
    if role.get('credential') or not profile['matching_available'] or ended(state):
        return None
    trip=role.get('delivery')
    if trip:
        vehicle=profile.get('delivery',{})
        if trip['status']!='open' or datetime.fromisoformat(trip['pickup_start'])<=datetime.now(timezone.utc):return None
        if not vehicle.get('enabled') or any(vehicle[key]<trip[key] for key in ('kilograms','liters','lift_kilograms')):return None
        if not locality_fit(profile,trip['pickup_area']):return None
    if not set(role['skills']) <= set(profile['skills']):
        return None
    mission = state.get('microtask') or {}
    required_reviews=set(mission.get('organization_reviewed_skills',[]))
    if not required_reviews <= person.get('reviewed_skills',set()):
        return None
    if mission.get('work_mode') == 'remote':
        if not profile.get('matching_remote'):
            return None
        area = 65, 'Remote work enabled in your preferences'
    else:
        area = locality_fit(profile, state['location'])
    if area is None and allow_unlocated:
        area = 0, 'The host will share meeting details. Travel distance is unconfirmed'
    if area is None or person['remaining'] < role['minutes'] or person.get('conflict'):
        return None
    signature = role_signature(state, role)
    if (role['id'], signature) in person.get('exclusions', set()):
        return None
    score = 1000 + area[0] + min(100, person['remaining'] - role['minutes']) // 10 + 20*len(set(role['skills']))
    preferred = sorted(set(mission.get('preferred_skills', [])) & set(profile['skills']))
    score += 15 * len(preferred)
    required = ', '.join(role['skills']) or 'a beginner-friendly role'
    constraints_checked = [
        f"Required skills: {', '.join(sorted(role['skills']))}" if role['skills'] else 'No required skills (open role)',
        area[1],
        f"{role['minutes']}m fits within {person['remaining']}m remaining budget",
        'No recorded LocalHands event overlap',
        'Not excluded by prior decline or withdrawal',
    ]
    if required_reviews:
        constraints_checked.append('Organization skill reviews valid through work window')
    if trip:
        constraints_checked.append('Cargo limits and handoff windows fit delivery preferences')
    return {
        'user_id': person['id'], 'name': person['name'],
        'role_id': role['id'], 'role_title': role['title'], 'score': score,
        'skills': sorted(set(profile['skills']) & set(role['skills'])),
        'locality': profile.get('city', ''), 'role_signature': signature,
        'constraints_checked': constraints_checked,
        'reason': f"Meets the requirements for {required}. {area[1]}. "
                  f"{role['minutes']} minutes fits within {person['remaining']} remaining minutes for this opportunity."
                  + (f" Preferred skills: {', '.join(preferred)}." if preferred else '')
                  + (' Required organization reviews are valid through the work window.' if required_reviews else '')
                  + (' Both sites and the cargo fit your declared delivery preferences.' if trip else ''),
    }


def shortlist(candidates):
    return heapq.nlargest(SHORTLIST_LIMIT, candidates, key=lambda item: (item['score'], item['user_id']))


def allocate(roles, edges, new_member_capacity=None):
    """Maximum bipartite b-matching with a second, bounded fit objective."""
    started = monotonic()
    if not edges:
        return {'status': 'OPTIMAL', 'coverage_status': 'OPTIMAL', 'proposals': [], 'seconds': 0.0}
    model = cp_model.CpModel()
    variables = [model.new_bool_var(f'edge_{index}') for index in range(len(edges))]
    by_person, by_role = {}, {}
    for index, edge in enumerate(edges):
        by_person.setdefault(edge['user_id'], []).append(variables[index])
        by_role.setdefault(edge['role_id'], []).append(variables[index])
    for person_variables in by_person.values():
        model.add(sum(person_variables) <= 1)
    if new_member_capacity is not None:
        model.add(sum(variable for variable, edge in zip(variables, edges) if edge.get('new_member'))
                  <= new_member_capacity)
    for role in roles:
        model.add(sum(by_role.get(role['id'], [])) <= role['vacancies'])
    coverage = sum(variables)
    model.maximize(coverage)
    solver = cp_model.CpSolver()
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    solver.parameters.max_time_in_seconds = SOLVE_SECONDS / 2
    result = solver.solve(model)
    coverage_status = solver.status_name(result)
    if result not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return {'status': coverage_status, 'coverage_status': coverage_status, 'proposals': [],
                'seconds': round(monotonic() - started, 3)}
    selected = [edge for variable, edge in zip(variables, edges) if solver.value(variable)]
    final_status = coverage_status
    remaining = SOLVE_SECONDS - (monotonic() - started)
    if result == cp_model.OPTIMAL and remaining > 0.01:
        model.add(coverage == len(selected))
        model.maximize(sum(variable * edge['score'] for variable, edge in zip(variables, edges)))
        solver.parameters.max_time_in_seconds = remaining
        result = solver.solve(model)
        final_status = solver.status_name(result)
        if result in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            selected = [edge for variable, edge in zip(variables, edges) if solver.value(variable)]
        else:
            final_status = 'FEASIBLE'
    return {'status': final_status, 'coverage_status': coverage_status, 'proposals': selected,
            'seconds': round(monotonic() - started, 3)}
