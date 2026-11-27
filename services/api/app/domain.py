"""Framework-independent graph validation and assignment optimization."""
from time import monotonic
from datetime import datetime, timezone
from ortools.sat.python import cp_model
from .role_offers import expired

SKILLS = ['Coordination', 'Programming', 'Teaching', 'Design', 'Outreach', 'Logistics', 'Gardening', 'Carpentry', 'Cooking', 'First aid',
          'Tutoring', '3D printing', 'Transportation', 'Translation', 'Physical labor', 'IT support', 'Packing and sorting']
_SKILL_LABELS = {label.casefold(): label for label in SKILLS} | {
    'coding': 'Programming', '3-d printing': '3D printing', 'first-aid': 'First aid',
}


def canonical_skills(values):
    labels = [_SKILL_LABELS.get(' '.join(value.split()).casefold()) for value in values]
    if None in labels:
        raise ValueError('Select supported skills.')
    return list(dict.fromkeys(labels))


ACTIVE = {'invited', 'accepted', 'completed'}

def validate_tasks(tasks):
    if not isinstance(tasks,list) or any(not isinstance(t,dict) for t in tasks):
        raise ValueError('Tasks must be a list of task objects.')
    if not 1 <= len(tasks) <= 20:
        raise ValueError('A plan needs between 1 and 20 tasks.')
    for t in tasks:
        if not isinstance(t.get('id'),str) or not t['id'] or len(t['id'])>100 or not isinstance(t.get('title'),str):
            raise ValueError('Every task needs a valid identifier and title.')
        if not isinstance(t.get('deps'),list) or any(not isinstance(d,str) for d in t['deps']):
            raise ValueError('Task dependencies must be a list of identifiers.')
        if not isinstance(t.get('skills'),list) or any(not isinstance(s,str) for s in t['skills']):
            raise ValueError('Required skills must be a list of supported skills.')
        if not isinstance(t.get('description',''),str) or len(t.get('description',''))>2000:
            raise ValueError('Task descriptions must be text up to 2000 characters.')
    ids = {t['id'] for t in tasks}
    if len(ids) != len(tasks):
        raise ValueError('Task identifiers must be unique.')
    visiting, done = set(), set()
    def visit(task_id):
        if task_id in visiting:
            raise ValueError('These dependencies form a cycle. Remove a dependency to continue.')
        if task_id in done:
            return
        task = next(t for t in tasks if t['id'] == task_id)
        if not task.get('title', '').strip() or len(task['title']) > 120:
            raise ValueError('Task titles must contain 1–120 characters.')
        if type(task.get('minutes')) is not int or not 15 <= task['minutes'] <= 2400:
            raise ValueError('Task effort must be 15–2400 whole minutes.')
        if not task.get('skills') or any(s not in SKILLS for s in task['skills']):
            raise ValueError('Select at least one supported skill for every task.')
        if len(task['deps']) != len(set(task['deps'])) or any(d not in ids for d in task['deps']):
            raise ValueError('Dependencies must refer to distinct tasks in this plan.')
        visiting.add(task_id)
        for dep in task['deps']:
            visit(dep)
        visiting.remove(task_id)
        done.add(task_id)
    for task in tasks:
        visit(task['id'])

def eligible(task, member, declines):
    return member['available'] and member['opted_in'] and all(s in member['skills'] for s in task['skills']) and [task['id'], member['id']] not in declines

def role_minutes(state,member_id,at=None):
    at=at or datetime.now(timezone.utc)
    roles={r['id']:r for r in state.get('roles',[])}
    confirmed=sum(s.get('verified_minutes',roles.get(s['role_id'],{}).get('minutes',0)) for s in state.get('role_signups',[]) if s['user_id']==member_id and s['status'] in {'confirmed','attended'})
    pending=sum(item['minutes'] for item in state.get('role_invite_reservations',[])
                if item['user_id']==member_id and not expired(item.get('expires_at'),at))
    return confirmed+pending

def match(state):
    validate_tasks(state['tasks'])
    started = monotonic()
    evaluated_at = datetime.now(timezone.utc)
    members, tasks = state['members'], state['tasks']
    unfinished = [t for t in tasks if not t['done']]
    model = cp_model.CpModel()
    x, uncovered = {}, {}
    fixed = {a['task_id']: a for a in state['assignments'] if a['status'] in {'invited', 'accepted'}}
    for t in unfinished:
        uncovered[t['id']] = model.new_bool_var('uncovered_'+t['id'])
        for m in members:
            if eligible(t, m, state['declines']):
                x[t['id'], m['id']] = model.new_bool_var(t['id']+'_'+m['id'])
        model.add(sum(x.get((t['id'], m['id']), 0) for m in members) + uncovered[t['id']] == 1)
        if t['id'] in fixed:
            pair = (t['id'], fixed[t['id']]['member_id'])
            if pair not in x:
                raise ValueError('An existing invitation or commitment is no longer eligible. Explicitly release it first.')
            model.add(x[pair] == 1)
    utilization = model.new_int_var(0, 1000, 'maximum_utilization')
    for m in members:
        completed = sum(t['minutes'] for t in tasks if t['done'] and any(a['task_id']==t['id'] and a['member_id']==m['id'] and a['status']=='completed' for a in state['assignments']))
        completed += role_minutes(state,m['id'],evaluated_at)
        load = sum(t['minutes'] * x.get((t['id'], m['id']), 0) for t in unfinished)
        model.add(load + completed <= m['capacity'])
        if m['capacity']:
            model.add((load + completed) * 1000 <= utilization * m['capacity'])
    coverage = sum(1 - v for v in uncovered.values())
    model.maximize(coverage)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 3
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        raise ValueError('Existing commitments exceed capacity or conflict. Release the affected work before matching.')
    first_status = solver.status_name(status)
    chosen = [(tid, mid) for (tid, mid), var in x.items() if solver.value(var)]
    covered = solver.value(coverage) if unfinished else 0
    if status == cp_model.OPTIMAL and unfinished:
        model.add(coverage == covered)
        previous = state.get('match', {}).get('proposals', []) if state.get('match') else []
        retained = sum(x.get((p['task_id'],p['member_id']),0) for p in previous)
        # One retained proposal dominates the full 0–1000 utilization range.
        model.minimize(utilization - 1001 * retained)
        solver.parameters.max_time_in_seconds = max(.01, 5 - (monotonic()-started))
        second = solver.solve(model)
        if second in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            chosen = [(tid,mid) for (tid,mid),var in x.items() if solver.value(var)]
            status = second
        else:
            # The first-stage incumbent remains valid, but the tie-break objective
            # has not been proven optimal within the shared budget.
            status = cp_model.FEASIBLE
    proposals=[]
    for tid,mid in chosen:
        task=next(t for t in tasks if t['id']==tid)
        member=next(m for m in members if m['id']==mid)
        proposals.append({'task_id':tid,'member_id':mid,'preserved':tid in fixed,'reason':f"{member['name']} has {', '.join(task['skills'])}. This task needs {task['minutes']//60:g}h {task['minutes']%60:g}m of their {member['capacity']//60:g}h project budget."})
    unmatched=[]
    for t in unfinished:
        if not any(p['task_id']==t['id'] for p in proposals):
            qualified=[m for m in members if eligible(t,m,state['declines'])]
            reason='No available, opted-in volunteer meets every required skill (or eligible people declined).' if not qualified else 'Eligible volunteers have limited remaining capacity or are needed for competing tasks.'
            unmatched.append({'task_id':t['id'],'reason':reason})
    return {'status':solver.status_name(status),'coverage_status':first_status,'proposals':proposals,'unmatched':unmatched,'seconds':round(monotonic()-started,3),'covered':covered,'total':len(unfinished)}

def starter_tasks():
    titles=['Define the curriculum','Book a community space','Create learning materials','Spread the word','Prepare laptops & software','Set up the space','Host the workshop','Collect feedback']
    descriptions=['Outline beginner-friendly goals and a practical coding exercise.','Confirm an accessible venue with reliable Wi-Fi for 30 students.','Build a hands-on worksheet and a simple starter project.','Invite students through schools, libraries, and local groups.','Check laptops, install tools, and test the starter project.','Arrange seats, check-in, signage, and accessibility.','Welcome students and guide them through their first program.','Ask participants what helped and share the lessons with the team.']
    skills=['Coordination','Logistics','Programming','Outreach','Programming','Logistics','Teaching','Coordination']
    deps=[[],[],['t1'],['t1','t2'],['t3'],['t2','t5'],['t3','t4','t6'],['t7']]
    return [{'id':f't{i+1}','title':title,'description':descriptions[i],'minutes':[120,120,240,180,180,120,240,60][i],'skills':[skills[i]],'deps':deps[i],'done':False} for i,title in enumerate(titles)]
