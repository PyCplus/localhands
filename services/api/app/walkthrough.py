"""Fictional walkthrough listings ranked with the production skill matcher."""
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import Request
from pydantic import BaseModel, Field

from .community_domain import LOCALITIES
from .recruitment_engine import allocate, fit


class DemoProfile(BaseModel):
    skills: list[Literal['Programming', 'Teaching', 'Gardening', 'Carpentry', 'Logistics', 'Coordination']] = Field(max_length=6)


LISTINGS = (
    ('code-lab', 'Saturday Code Lab', 'Education', 'Claremont Library',
     'Help students build their first program in pairs at the library.', 'Maya Rivera',
     'Coding mentor', ('Programming',), 'Workshop helper', 'notebooks'),
    ('garden-day', 'Maple Street Garden Day', 'Environment', 'Maple Street Community Garden',
     'Plant seedlings and build raised beds for a shared neighborhood garden.', 'Priya Patel',
     'Garden bed builder', ('Carpentry',), 'Planting crew', 'seedling trays'),
    ('pantry', 'Community Pantry Pack', 'Food & essentials', 'Claremont Community Center',
     'Sort donations and pack grocery bags for local households.', 'Casey Morgan',
     'Packing coordinator', ('Logistics',), 'Pantry helper', 'reusable grocery bags'),
    ('seedlings', 'Saturday Seed Swap', 'Environment', 'Claremont Community Garden',
     'Show neighbors how to start their own herbs and vegetables.', 'Priya Patel',
     'Seedling guide', ('Gardening',), 'Swap table helper', 'plant pots'),
    ('reading', 'Library Reading Circle', 'Education', 'Claremont Library',
     'Lead small reading groups for children learning to read.', 'Maya Rivera',
     'Reading coach', ('Teaching',), 'Book table helper', 'bookmarks'),
    ('repair', 'Neighborhood Repair Café', 'Neighborhood', 'Claremont Community Center',
     'Help neighbors check in and find the right station for their repairs.', 'Casey Morgan',
     'Check-in lead', ('Coordination',), 'Welcome team', 'rolls of masking tape'),
)


def recommendations(skills, today):
    location = next(city for city in LOCALITIES if city['city'] == 'Claremont')
    person = {'id': 'guest', 'name': 'Guest volunteer', 'remaining': 240, 'profile': {
        **location, 'skills': skills, 'radius_km': 25, 'matching_available': True,
    }}
    matches = []
    for index, (key, title, category, venue, goal, host, specialist, required, beginner, supply) in enumerate(LISTINGS):
        start = (today + timedelta(days=7 + index)).replace(hour=17, minute=0, second=0, microsecond=0)
        event = {'id': key, 'title': title, 'category': category, 'goal': goal, 'host': host,
                 'location': {**location, 'venue': venue}, 'starts_at': start.isoformat(),
                 'ends_at': (start + timedelta(hours=2)).isoformat(), 'timezone': 'America/Los_Angeles',
                 'supply': supply}
        for role_id, role_title, requirements in [('specialist', specialist, required), ('beginner', beginner, ())]:
            role = {'id': role_id, 'title': role_title, 'description': goal, 'minutes': 120,
                    'slots': 3, 'skills': list(requirements)}
            match = fit(event, role, person)
            if match:
                matches.append({'event': event, 'role': role, 'reason': match['reason'],
                                'score': match['score'] + (120 if requirements else 0)})
    matches.sort(key=lambda item: (-item['score'], item['event']['starts_at']))
    return matches


def install(app, rate):
    @app.post('/v1/walkthrough/recommendations')
    def demo_recommendations(body: DemoProfile, request: Request):
        rate(('walkthrough', request.client.host), 60, 60)
        return recommendations(body.skills, datetime.now(timezone.utc))

    @app.post('/v1/walkthrough/pantry-repair')
    def pantry_repair(request: Request):
        rate(('walkthrough', request.client.host), 60, 60)
        today = datetime.now(timezone.utc)
        state = {'location':next(city for city in LOCALITIES if city['city']=='Claremont'),
                 'starts_at':(today+timedelta(days=5)).isoformat(),'ends_at':(today+timedelta(days=5,hours=2)).isoformat()}
        roles = [{'id':'intake','title':'Intake coordinator','description':'Organize the intake table.',
                  'minutes':90,'slots':1,'vacancies':1,'skills':['Logistics']},
                 {'id':'sorting','title':'Sorting table helper','description':'Sort food alongside the team.',
                  'minutes':90,'slots':1,'vacancies':0,'skills':[]}]
        people = [{'id':'alex','name':'Alex Kim','remaining':180,'profile':{**state['location'],
                    'skills':['Logistics'],'radius_km':25,'matching_available':True}},
                  {'id':'taylor','name':'Taylor Morgan','remaining':120,'profile':{**state['location'],
                    'skills':['Logistics','Coordination'],'radius_km':25,'matching_available':True}},
                  {'id':'dev','name':'Dev Singh','remaining':100,'profile':{**state['location'],
                    'skills':['Logistics'],'radius_km':25,'matching_available':True}},
                  {'id':'jamie','name':'Jamie Rivera','remaining':180,'profile':{**state['location'],
                    'skills':[],'radius_km':25,'matching_available':True}}]
        candidates=[candidate for person in people if (candidate:=fit(state,roles[0],person))]
        result=allocate(roles,candidates)
        return {'preserved':{'name':'Maya Rivera','role':'Sorting table helper'},
                'proposals':result['proposals'],'candidates':sorted(candidates,key=lambda c:-c['score']),
                'coverage_status':result['coverage_status']}
