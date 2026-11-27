"""Bounded, replayable assignment over already eligible Skill Mission pairs."""
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from time import monotonic

from ortools.sat.python import cp_model

MODEL_VERSION='mission-batch-1'
SOLVE_SECONDS=2.0


@dataclass(frozen=True)
class Mission:
    id:str
    minutes:int
    places:int
    priority:int
    member_places:int


@dataclass(frozen=True)
class Volunteer:
    id:str
    remaining_minutes:int
    max_missions:int


@dataclass(frozen=True,order=True)
class Pair:
    mission_id:str
    volunteer_id:str
    score:int
    new_member:bool


@dataclass(frozen=True)
class Batch:
    missions:tuple[Mission,...]
    volunteers:tuple[Volunteer,...]
    pairs:tuple[Pair,...]
    conflicts:tuple[tuple[str,str],...]

    @property
    def digest(self):
        encoded=json.dumps({'model':MODEL_VERSION,**asdict(self)},sort_keys=True,separators=(',',':'))
        return sha256(encoded.encode()).hexdigest()


def metrics(batch,selected):
    priorities={mission.id:mission.priority for mission in batch.missions}
    return {'weighted_coverage':sum(priorities[pair.mission_id] for pair in selected),
            'places':len(selected),'fit_score':sum(pair.score for pair in selected)}


def valid_assignment(batch,selected):
    people={person.id:person for person in batch.volunteers}
    missions={mission.id:mission for mission in batch.missions}
    conflicts=set(batch.conflicts)
    eligible=set(batch.pairs)
    minutes,work,filled,new_members=Counter(),defaultdict(set),Counter(),Counter()
    for pair in selected:
        if pair not in eligible:
            return False
        mid,vid=pair.mission_id,pair.volunteer_id
        if mid in work[vid] or any(tuple(sorted((mid,other))) in conflicts for other in work[vid]):
            return False
        work[vid].add(mid)
        minutes[vid]+=missions[mid].minutes
        filled[mid]+=1
        new_members[mid]+=int(pair.new_member)
        if (minutes[vid]>people[vid].remaining_minutes or len(work[vid])>people[vid].max_missions
            or filled[mid]>missions[mid].places or new_members[mid]>missions[mid].member_places):
            return False
    return True


def greedy(batch):
    """Priority first, then the highest available fit using the same hard rules."""
    priority={mission.id:mission.priority for mission in batch.missions}
    ranked=sorted(batch.pairs,key=lambda pair:(-priority[pair.mission_id],-pair.score,pair.mission_id,pair.volunteer_id))
    selected=[]
    for pair in ranked:
        if valid_assignment(batch,[*selected,pair]):
            selected.append(pair)
    return selected


def solve(batch):
    started=monotonic()
    baseline=greedy(batch)
    if not batch.pairs:
        return [],{'status':'OPTIMAL','coverage_status':'OPTIMAL','coverage_bound':0,
                   'objective':metrics(batch,[]),'greedy':metrics(batch,[]),'milliseconds':0}
    model=cp_model.CpModel()
    x={pair:model.new_bool_var(f'pair_{index}') for index,pair in enumerate(batch.pairs)}
    missions={m.id:m for m in batch.missions}
    by_mission,by_person=defaultdict(list),defaultdict(dict)
    for pair,var in x.items():
        by_mission[pair.mission_id].append((pair,var))
        by_person[pair.volunteer_id][pair.mission_id]=var
    for mission in batch.missions:
        pairs=by_mission[mission.id]
        model.add(sum(var for _,var in pairs)<=mission.places)
        model.add(sum(var for pair,var in pairs if pair.new_member)<=mission.member_places)
    peak=model.new_int_var(0,max(v.remaining_minutes for v in batch.volunteers),'peak_minutes')
    for person in batch.volunteers:
        pairs=by_person[person.id]
        load=sum(missions[mid].minutes*var for mid,var in pairs.items())
        model.add(load<=person.remaining_minutes)
        model.add(load<=peak)
        model.add(sum(pairs.values())<=person.max_missions)
        for left,right in batch.conflicts:
            if left in pairs and right in pairs:
                model.add(pairs[left]+pairs[right]<=1)

    baseline_set=set(baseline)
    for pair,var in x.items():
        model.add_hint(var,int(pair in baseline_set))
    coverage=sum(missions[pair.mission_id].priority*var for pair,var in x.items())
    quality=sum(pair.score*var for pair,var in x.items())
    solver=cp_model.CpSolver()
    solver.parameters.num_search_workers=1
    solver.parameters.random_seed=0
    stages=[(coverage,True),(sum(x.values()),True),(quality,True),(peak,False)]
    chosen=baseline
    status=coverage_status='UNKNOWN'
    bound=None
    for index,(objective,maximize) in enumerate(stages):
        remaining=SOLVE_SECONDS-(monotonic()-started)
        if remaining<=0.01:
            status='FEASIBLE' if index else 'UNKNOWN'
            break
        if maximize:
            model.maximize(objective)
        else:
            model.minimize(objective)
        solver.parameters.max_time_in_seconds=remaining
        result=solver.solve(model)
        status=solver.status_name(result)
        if index==0:
            coverage_status=status
            if result in (cp_model.OPTIMAL,cp_model.FEASIBLE):
                bound=solver.best_objective_bound
        if result not in (cp_model.OPTIMAL,cp_model.FEASIBLE):
            status='FEASIBLE' if index or result==cp_model.UNKNOWN else status
            break
        chosen=[pair for pair,var in x.items() if solver.value(var)]
        if result!=cp_model.OPTIMAL:
            break
        model.add(objective==solver.value(objective))
        model.clear_hints()
        selected=set(chosen)
        for pair,var in x.items():
            model.add_hint(var,int(pair in selected))

    # A valid greedy incumbent remains available if a bounded solve cannot beat it.
    current,reference=metrics(batch,chosen),metrics(batch,baseline)
    if not valid_assignment(batch,chosen) or tuple(current.values())<tuple(reference.values()):
        chosen=baseline
        status='FEASIBLE'
    return chosen,{'status':status,'coverage_status':coverage_status,'coverage_bound':bound,
                   'objective':metrics(batch,chosen),'greedy':reference,
                   'milliseconds':round((monotonic()-started)*1000,2)}
