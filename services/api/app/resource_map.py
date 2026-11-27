"""Public, privacy-safe projections of canonical community projects."""
import copy
from datetime import datetime, timedelta, timezone
from math import isfinite
from typing import Annotated, Literal

from fastapi import HTTPException, Query, Request
from pydantic import AnyHttpUrl, Field, model_validator
from sqlalchemy import func, literal_column, select
from sqlalchemy.exc import IntegrityError

from .community_domain import (
    CleanModel, ITEM_CATEGORIES, LOCALITIES, distance_km, normalize, supply_quantities,
)
from .db import Project, ResourceOrganization, ResourcePublication, SessionLocal, resource_map_available
from .domain import SKILLS
from .campaign_status import is_closed
from .inventory import FRESHNESS
from .kits import projection as kit_projection
from .pantry_campaign import project_campaign
from .role_offers import expired

ORGANIZATION_KINDS = ('Pantry', 'Library', 'School', 'Community group', 'Nonprofit')
PRIORITY_WEIGHT = {'low': 0, 'normal': .5, 'high': 1}
PRESSURE_WINDOW = timedelta(days=3)
Need = Literal['high', 'moderate', 'low', 'unknown']
Kind = Literal['giving', 'volunteer']


class OrganizationClaim(CleanModel):
    name: str = Field(min_length=3, max_length=100)
    kind: Literal['Pantry', 'Library', 'School', 'Community group', 'Nonprofit']
    website: AnyHttpUrl | None = None

    @model_validator(mode='after')
    def validate_website(self):
        if self.website and (self.website.username or self.website.password or len(str(self.website)) > 300):
            raise ValueError('Enter a public website without credentials, up to 300 characters.')
        return self


class Publish(CleanModel):
    revision: int = Field(ge=0)
    priority: Literal['low', 'normal', 'high'] = 'normal'
    expires_at: datetime
    logistics: str = Field(min_length=10, max_length=500)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    public_location: Literal[True]

    @model_validator(mode='after')
    def validate_location(self):
        if self.expires_at.utcoffset() is None:
            raise ValueError('Choose a deadline with a timezone.')
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError('Enter both public venue coordinates or leave both blank.')
        return self


def utcnow():
    return datetime.now(timezone.utc)


def score_need(shortage, deadline, now, priority, confirmed):
    if confirmed is None or now - confirmed > FRESHNESS or shortage is None:
        return 'unknown', None
    pressure = max(0., min(1., 1 - (deadline - now) / PRESSURE_WINDOW))
    score = round(100 * (.5 * shortage + .3 * pressure + .2 * PRIORITY_WEIGHT[priority]))
    return ('high' if score >= 67 else 'moderate' if score >= 34 else 'low'), score


def outstanding_need(fraction, amount, scale):
    """Blend the share still missing with the size of the outstanding request."""
    return .55 * fraction + .45 * amount / (amount + scale)


def volunteer_places(state, at=None):
    at=at or utcnow()
    roles = {role['id']: {**role, 'accepted': 0, 'pending': 0, 'attended': 0}
             for role in state['roles']}
    for signup in state['role_signups']:
        role = roles.get(signup['role_id'])
        if role and signup['status'] in {'requested', 'confirmed', 'attended'}:
            role['pending' if signup['status'] == 'requested' else 'accepted'] += 1
            role['attended'] += signup['status'] == 'attended'
    for invitation in state.get('role_invite_reservations', []):
        if invitation['role_id'] in roles and not expired(invitation.get('expires_at'),at):
            roles[invitation['role_id']]['pending'] += 1
    for role in roles.values():
        role['unfilled'] = max(0, role['slots'] - role['accepted'])
        role['available'] = max(0, role['unfilled'] - role['pending'])
    return roles


def bbox_values(value):
    try:
        west, south, east, north = map(float, value.split(','))
    except ValueError:
        raise HTTPException(422, 'Provide west, south, east and north bounds.') from None
    if not (all(map(isfinite, (west, south, east, north))) and -180 <= west < east <= 180
            and -90 <= south < north <= 90 and east-west <= 80 and north-south <= 45):
        raise HTTPException(422, 'Zoom into one region to search the map.')
    return west, south, east, north


def bounded_query(now):
    return (select(Project, ResourcePublication, ResourceOrganization)
            .join(ResourcePublication, ResourcePublication.project_id == Project.id)
            .join(ResourceOrganization, ResourceOrganization.owner_id == ResourcePublication.organization_id)
            .where(ResourceOrganization.owner_id == Project.owner_id, ResourceOrganization.verified_at.is_not(None),
                   ResourcePublication.expires_at > (now-FRESHNESS).isoformat(),
                   Project.state['visibility'].as_string() == 'public',
                   Project.state['demo'].as_boolean().is_not(True),
                   Project.state['help_request'].as_boolean().is_not(True)))


def location_match(db, query, bounds):
    west, south, east, north = bounds
    if db.bind.dialect.name == 'postgresql':
        spatial = func.extensions
        srid = literal_column('4326')
        point = spatial.st_setsrid(spatial.st_makepoint(ResourcePublication.longitude, ResourcePublication.latitude), srid)
        return query.where(spatial.st_intersects(point, spatial.st_makeenvelope(west, south, east, north, srid)))
    return query.where(ResourcePublication.longitude.between(west, east), ResourcePublication.latitude.between(south, north))


def organization_json(org):
    if org is None:
        return None
    return {'name': org.name, 'kind': org.kind, 'website': org.website, 'verified_at': org.verified_at}


def publication_json(pub):
    if pub is None:
        return None
    return {key: getattr(pub, key) for key in ('latitude', 'longitude', 'priority', 'logistics', 'confirmed_at', 'expires_at')}


def find_city(location):
    return next((place for place in LOCALITIES if all(place[key].casefold() == location.get(key, '').casefold()
                                                      for key in ('city', 'region', 'country'))), None)


def public_features(project, pub, organization, now, *, kinds, skills, categories, needs, query, since, until,
                    distance, sandbox):
    state = normalize(project.state)
    if is_closed(state):return []
    mission = state.get('microtask')
    if mission and (mission['work_mode']=='remote' or datetime.fromisoformat(mission['due_at'])<=now):
        return []
    if state['ends_at'] and datetime.fromisoformat(state['ends_at']) <= now:
        return []
    start = datetime.fromisoformat(state['starts_at']) if state['starts_at'] else None
    end = datetime.fromisoformat(state['ends_at']) if state['ends_at'] else None
    expiry = datetime.fromisoformat(pub.expires_at)
    expired_publication=expiry<=now
    if mission:
        expiry = min(expiry,datetime.fromisoformat(mission['due_at']))
    if (since and (end or expiry) < since) or (until and (start or now) > until):
        return []
    confirmed = datetime.fromisoformat(pub.confirmed_at)
    labels = state['location']
    common = {
        'project_id': project.id, 'revision': project.revision, 'project_title': state['title'],
        'organization': organization.name, 'organization_kind': organization.kind,
        'city': labels.get('city', ''), 'region': labels.get('region', ''),
        'country': labels.get('country', ''), 'public_venue': labels.get('venue', '') if not sandbox else '',
        'confirmed_at': pub.confirmed_at, 'expires_at': pub.expires_at, 'logistics': pub.logistics,
        'starts_at': state['starts_at'], 'timezone': state['timezone'], 'demo': sandbox,
        'distance_km': distance,
    }
    if mission:
        common['microtask'] = mission
    features = []

    def include(kind, suffix, title, text, shortage, deadline, **detail):
        if kind not in kinds:
            return
        searchable = ' '.join((organization.name, state['title'], state['goal'], labels.get('city', ''), title, text))
        if query and not all(word in searchable.casefold() for word in query.split()):
            return
        if expired_publication and kind!='giving':return
        level, score = ('unknown',None) if expired_publication else score_need(shortage,min(deadline,expiry),now,pub.priority,confirmed)
        if needs and level not in needs:
            return
        features.append({
            'type': 'Feature', 'id': f'{project.id}:{suffix}',
            'geometry': {'type': 'Point', 'coordinates': [pub.longitude, pub.latitude]},
            'properties': {**common, 'kind': kind, 'title': title, 'need': level, 'score': score, **detail},
        })

    stock=supply_quantities(state)
    items=list(stock.values())
    kit=kit_projection(state,stock)
    campaign=project_campaign(state,stock) if organization.kind=='Pantry' else None
    campaign_label={key:campaign[key] for key in ('id','title')} if campaign else None
    active = [item for item in items if item['unfulfilled'] and (not categories or item['item_category'] in categories)]
    if active:
        bottlenecks=set(kit['bottlenecks']) if kit else set()
        active.sort(key=lambda item:(item['id'] not in bottlenecks,-item['unfulfilled']/item['quantity'],-item['unfulfilled'],item['id']))
        scope = [item for item in items if not categories or item['item_category'] in categories]
        # Compare item lines independently: boxes and individual tools have different units.
        gaps = [outstanding_need(item['unfulfilled']/item['quantity'], item['unfulfilled'], 5)
                for item in scope]
        ratio = .5 * max(gaps) + .5 * sum(gaps)/len(gaps)
        include('giving', 'giving', 'Supplies and donations', ' '.join(item['title'] for item in scope),
                ratio, start if start and start > now else end or expiry, items=active[:3], item_count=len(active),item_categories=sorted(categories),
                accepting_pledges=not expired_publication and now-confirmed<=FRESHNESS,
                campaign=campaign_label if campaign and any(item['id'] in state['pantry_campaign']['supply_ids'] for item in active) else None,
                kit_progress=({key:kit[key] for key in ('title','target','assembled','bottlenecks')} if kit else None),
                need_policy='quantity_and_deadline_v2',verified_items=[{
                    'title': item['title'], 'unit': item['unit'], 'received': item['received'],
                } for item in scope if item['received']][:5])
    for role in volunteer_places(state,now).values():
        trip=role.get('delivery')
        if trip and (trip['status']!='open' or datetime.fromisoformat(trip['pickup_start'])<=now):
            continue
        if role['unfilled'] and (not skills or set(role['skills']) & skills):
            include('volunteer', 'role:'+role['id'], role['title'], ' '.join([role['description'], *role['skills']]),
                    outstanding_need(role['unfilled']/role['slots'], role['unfilled'] * role['minutes'], 120),
                    datetime.fromisoformat(trip['pickup_start']) if trip else (start if start and start > now else end) or expiry, role=role,
                    campaign=campaign_label if campaign and role['id'] in state['pantry_campaign']['role_ids'] else None)
    return features


def install(app, current, persist, event, rate):
    def require_map(db):
        if not resource_map_available(db):
            raise HTTPException(503, 'Resource map publishing is not enabled on this deployment yet.')

    def project_owner(db, project_id, user):
        project = db.get(Project, project_id)
        if project is None or user.id != project.owner_id:
            raise HTTPException(404, 'Opportunity not found.')
        return project

    @app.get('/v1/resource-map/organization')
    def my_organization(request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            require_map(db)
            return organization_json(db.get(ResourceOrganization, user.id))

    @app.post('/v1/resource-map/organization')
    def update_organization(body: OrganizationClaim, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            require_map(db)
            rate(('organization-claim', user.id), 10, 3600)
            if user.email.endswith('@example.invalid'):
                raise HTTPException(403, 'Sign in to a full account to request an organization review.')
            org = db.get(ResourceOrganization, user.id, with_for_update=True)
            fields = {'name': body.name, 'kind': body.kind, 'website': str(body.website or '')}
            if org is None:
                org = ResourceOrganization(owner_id=user.id, **fields)
                db.add(org)
            elif any(getattr(org, key) != value for key, value in fields.items()):
                for key, value in fields.items():
                    setattr(org, key, value)
                org.verified_at = None
                for pub in db.scalars(select(ResourcePublication).where(ResourcePublication.organization_id == user.id)):
                    db.delete(pub)
            try:
                db.commit()
            except IntegrityError:
                raise HTTPException(409, 'This claim changed. Refresh and try again.') from None
            return organization_json(org)

    @app.get('/v1/resource-map/publication/{project_id}')
    def get_publication(project_id: str, request: Request):
        with SessionLocal() as db:
            project = project_owner(db, project_id, current(request, db))
            require_map(db)
            return {'organization': organization_json(db.get(ResourceOrganization, project.owner_id)),
                    'publication': publication_json(db.get(ResourcePublication, project_id))}

    @app.post('/v1/resource-map/publication/{project_id}')
    def publish(project_id: str, body: Publish, request: Request):
        with SessionLocal() as db:
            user = current(request, db)
            project = project_owner(db, project_id, user)
            require_map(db)
            rate(('resource-publication', user.id), 30, 3600)
            org = db.get(ResourceOrganization, user.id, with_for_update=True)
            if not org or not org.verified_at:
                raise HTTPException(409, 'An approved organization is required to publish on the map.')
            if project.revision != body.revision:
                raise HTTPException(409, 'This opportunity changed. Refresh before publishing.')
            state = normalize(copy.deepcopy(project.state))
            if state['visibility'] != 'public' or state['demo'] or state.get('help_request'):
                raise HTTPException(422, 'Use a public organization event or goal.')
            if not (state['supplies'] or state['roles']):
                raise HTTPException(422, 'Add a supply request or volunteer role first.')
            mission = state.get('microtask')
            if mission and mission['work_mode']=='remote':
                raise HTTPException(422, 'Remote Skill Missions appear in Discover without a map pin.')
            now = utcnow()
            expiry = body.expires_at.astimezone(timezone.utc)
            if not (now < expiry <= now + timedelta(days=90)) or (
                state['ends_at'] and expiry > datetime.fromisoformat(state['ends_at'])
            ) or (
                mission and expiry>datetime.fromisoformat(mission['due_at'])
            ):
                raise HTTPException(422, 'Choose a deadline in the next 90 days and within the event window.')
            if body.latitude is None:
                city = find_city(state['location'])
                if not city:
                    raise HTTPException(422, 'Enter coordinates for an approved public facility in this area.')
                lat, lng = city['lat'], city['lng']
            else:
                lat, lng = body.latitude, body.longitude
            pub = db.get(ResourcePublication, project_id)
            if pub is None:
                pub = ResourcePublication(project_id=project_id, organization_id=user.id)
                db.add(pub)
            pub.latitude, pub.longitude = round(lat, 2), round(lng, 2)
            pub.logistics, pub.priority = body.logistics, body.priority
            pub.confirmed_at, pub.expires_at = now.isoformat(), expiry.isoformat()
            event(state, user, 'confirmed current needs for the resource map')
            state['recruitment'] = None
            try:
                persist(db, project, state, body.revision)
            except IntegrityError:
                raise HTTPException(409, 'This publication changed. Refresh and try again.') from None
            return {'revision': project.revision, 'publication': publication_json(pub)}

    @app.get('/v1/resource-map')
    def search(
        request: Request, bbox: Annotated[str, Query(max_length=120)],
        kind: Annotated[list[Kind], Query(max_length=2)] = ['giving', 'volunteer'],
        skill: Annotated[list[str], Query(max_length=20)] = [],
        item: Annotated[list[str], Query(max_length=15)] = [],
        need: Annotated[list[Need], Query(max_length=4)] = [],
        q: Annotated[str, Query(max_length=120)] = '',
        lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
        lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
        radius_km: Annotated[int, Query(ge=1, le=200)] = 25,
        since: datetime | None = None, until: datetime | None = None,
        sort: Literal['recommended', 'nearest', 'need', 'deadline', 'fresh'] = 'recommended',
        limit: Annotated[int, Query(ge=1, le=200)] = 100,
    ):
        bounds = bbox_values(bbox)
        if (lat is None) != (lng is None) or any(value not in SKILLS for value in skill) or any(
            value not in ITEM_CATEGORIES for value in item
        ):
            raise HTTPException(422, 'Use supported skills and item categories, and both search coordinates.')
        if any(d is not None and d.utcoffset() is None for d in (since, until)) or (since and until and since > until):
            raise HTTPException(422, 'Choose a valid time window with a timezone.')
        rate(('resource-map', request.client.host), 90, 60)
        now = utcnow()
        features = []
        with SessionLocal() as db:
            if not resource_map_available(db):
                return {'type': 'FeatureCollection', 'features': [], 'as_of': now.isoformat(),
                        'result_count': 0, 'truncated': False, 'available': False}
            candidates = location_match(db, bounded_query(now), bounds)
            rows = db.execute(candidates.order_by(ResourcePublication.confirmed_at.desc(),
                                                 ResourcePublication.project_id).limit(401)).all()
            for project, pub, org in rows[:400]:
                distance = distance_km(lat, lng, pub.latitude, pub.longitude) if lat is not None else None
                if distance is not None and distance > radius_km:
                    continue
                features.extend(public_features(
                    project, pub, org, now, kinds=set(kind), skills=set(skill), categories=set(item),
                    needs=set(need), query=q.strip().casefold(), since=since, until=until, distance=distance,
                    sandbox=bool(getattr(request.state, 'sandbox', None)),
                ))
        order = {
            'recommended': lambda p: (p['need'] == 'unknown', p['distance_km'] or 0, p['expires_at']),
            'nearest': lambda p: (p['distance_km'] or 0, p['need'] == 'unknown'),
            'need': lambda p: (-(p['score'] if p['score'] is not None else -1), p['expires_at']),
            'deadline': lambda p: (p['expires_at'], p['need'] == 'unknown'),
            'fresh': lambda p: (-datetime.fromisoformat(p['confirmed_at']).timestamp(),),
        }
        features.sort(key=lambda f: (*order[sort](f['properties']), f['id']))
        return {'type': 'FeatureCollection', 'features': features[:limit],
                'as_of': now.isoformat(), 'result_count': len(features),
                'truncated': len(features) > limit or len(rows) > 400, 'available': True}

    return publish
