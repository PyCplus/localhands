"""M6 Partner-to-partner campaign coordination tests."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from fastapi.testclient import TestClient
from app.main import app, limits
from app.db import SessionLocal, ResourceOrganization


def make_org_host(name, email, org_name):
    client = TestClient(app)
    res = client.post('/v1/auth/register', json={
        'name': name, 'email': email, 'password': 'm6-password-2026', 'confirmation_password': 'm6-password-2026',
    })
    assert res.status_code == 200, res.text
    uid = res.json()['id']
    prof = client.get('/v1/profile').json()
    prof.update(city='Claremont', region='California', country='United States',
                onboarding_completed=True, onboarding_step=3, skills=['Coordination', 'Translation'])
    assert client.post('/v1/profile', json=prof).status_code == 200
    now_iso = datetime.now(timezone.utc).isoformat()
    with SessionLocal() as db:
        db.add(ResourceOrganization(
            owner_id=uid, name=org_name, kind='Community group',
            website='https://example.org', verified_at=now_iso,
        ))
        db.commit()
    return client, uid


def make_campaign(client, title, category='Education'):
    start = datetime.now(timezone.utc) - timedelta(minutes=20)
    end = start + timedelta(hours=3)
    res = client.post('/v1/community', json={
        'title': title,
        'goal': f'Coordinate community effort for {title} across neighborhood helpers.',
        'category': category,
        'visibility': 'public',
        'starts_at': start.isoformat(),
        'ends_at': end.isoformat(),
        'timezone': 'America/Los_Angeles',
        'location': {'venue': 'Civic Plaza', 'city': 'Claremont', 'region': 'California', 'country': 'United States'},
        'roles': [{'id': 'help', 'title': 'Helper', 'description': 'Support partner work.', 'slots': 1, 'minutes': 60, 'skills': []}],
        'supplies': [{'id': 'kits', 'title': 'Resource packets', 'kind': 'donate', 'quantity': 2, 'unit': 'boxes'}],
    })
    assert res.status_code == 200, res.text
    return res.json()['id']


def test_m6_partner_coordination_consent_cycles_privacy_revoke_and_single_count():
    limits.clear()
    tag = uuid4().hex[:8]
    org_a, _ = make_org_host('Host Alpha', f'alpha-{tag}@m6.test', 'Library Friends')
    org_b, _ = make_org_host('Host Beta', f'beta-{tag}@m6.test', 'Pantry Coalition')
    org_c, _ = make_org_host('Host Gamma', f'gamma-{tag}@m6.test', 'Garden Guild')
    vol, vid = make_org_host('Secret Volunteer Name', f'vol-{tag}@m6.test', 'Volunteer Only')

    pid_a = make_campaign(org_a, 'Campaign Alpha School Kits')
    pid_b = make_campaign(org_b, 'Campaign Beta Translation Guides', category='Food & essentials')
    pid_c = make_campaign(org_c, 'Campaign Gamma Storage Bins', category='Environment')

    # Same-org invitation rejected cleanly -> use preparation links
    pid_a2 = make_campaign(org_a, 'Campaign Alpha Second')
    same_org = org_a.post(f'/v1/projects/{pid_a}/partners', json={
        'action': 'invite', 'partner_project_id': pid_a2,
        'agreed_scope': 'Same org test dependency.', 'request_key': str(uuid4()),
    })
    assert same_org.status_code == 409

    # Alpha invites Beta
    inv_ab = org_a.post(f'/v1/projects/{pid_a}/partners', json={
        'action': 'invite', 'partner_project_id': pid_b,
        'agreed_scope': 'Prepare two boxes of bilingual resource packets.',
        'agreed_quantity': 2, 'blocks_kits': False, 'request_key': str(uuid4()),
    })
    assert inv_ab.status_code == 200, inv_ab.text
    link_ab = inv_ab.json()['link_id']

    # Alpha cannot self-accept; Gamma cannot accept or tamper
    assert org_a.post(f'/v1/projects/{pid_a}/partners', json={
        'action': 'accept', 'link_id': link_ab, 'request_key': str(uuid4()),
    }).status_code == 403
    assert org_c.post(f'/v1/projects/{pid_a}/partners', json={
        'action': 'accept', 'link_id': link_ab, 'request_key': str(uuid4()),
    }).status_code == 403

    # Beta sees incoming invitation and accepts
    inc_b = org_b.get(f'/v1/projects/{pid_b}/partners').json()['incoming_invitations']
    assert any(r['id'] == link_ab and r['status'] == 'invited' for r in inc_b)
    acc_b = org_b.post(f'/v1/projects/{pid_b}/partners', json={
        'action': 'accept', 'link_id': link_ab, 'parent_project_id': pid_a, 'request_key': str(uuid4()),
    })
    assert acc_b.status_code == 200, acc_b.text
    assert acc_b.json()['status'] == 'active'

    # Beta invites Gamma; then Gamma tries to invite Alpha (3-node cycle A->B->C->A) -> 409 Conflict
    inv_bc = org_b.post(f'/v1/projects/{pid_b}/partners', json={
        'action': 'invite', 'partner_project_id': pid_c,
        'agreed_scope': 'Provide weatherproof totes for guides.', 'request_key': str(uuid4()),
    })
    assert inv_bc.status_code == 200
    assert org_c.post(f'/v1/projects/{pid_c}/partners', json={
        'action': 'accept', 'link_id': inv_bc.json()['link_id'], 'request_key': str(uuid4()),
    }).status_code == 200
    cyc = org_c.post(f'/v1/projects/{pid_c}/partners', json={
        'action': 'invite', 'partner_project_id': pid_a,
        'agreed_scope': 'Create cycle back to Alpha.', 'request_key': str(uuid4()),
    })
    assert cyc.status_code == 409

    # Secret Volunteer fulfills role & receives work on Beta -> Alpha sees aggregate count once, NO volunteer name/ID
    rev_b = org_b.get(f'/v1/projects/{pid_b}/community').json()['revision']
    assert vol.post(f'/v1/projects/{pid_b}/community', json={
        'revision': rev_b, 'action': 'request_role', 'data': {'role_id': 'help'},
    }).status_code == 200
    hv_b = org_b.get(f'/v1/projects/{pid_b}/community').json()
    sid_b = hv_b['host']['role_signups'][0]['id']
    assert org_b.post(f'/v1/projects/{pid_b}/community', json={
        'revision': hv_b['revision'], 'action': 'confirm_role', 'data': {'signup_id': sid_b},
    }).status_code == 200
    rev_b2 = org_b.get(f'/v1/projects/{pid_b}/community').json()['revision']
    assert org_b.post(f'/v1/projects/{pid_b}/community', json={
        'revision': rev_b2, 'action': 'attendance', 'data': {'signup_id': sid_b, 'minutes': 60},
    }).status_code == 200

    mc_a = org_a.get(f'/v1/projects/{pid_a}/mission-control').json()
    assert mc_a['proof']['verified_minutes'] == 0  # Single counting: Beta's 60m stay on Beta
    assert mc_a['proof']['partner_verified_references'] == 1
    assert 'Secret Volunteer Name' not in str(mc_a)
    assert vid not in str(mc_a)

    # Gamma (unrelated org) reading Alpha partners sees zero volunteer names or internal notes
    c_reads_a = org_c.get(f'/v1/projects/{pid_a}/partners')
    assert c_reads_a.status_code == 200
    assert 'Secret Volunteer Name' not in c_reads_a.text

    # Alpha records partial outcome, then Beta revokes partner link -> outcome flagged needs_review, commitments safe!
    rev_a = org_a.get(f'/v1/projects/{pid_a}/community').json()['revision']
    out_a = org_a.post(f'/v1/projects/{pid_a}/outcome', json={
        'revision': rev_a, 'decision': 'partial',
        'explanation': 'Coordinating with Pantry Coalition.',
        'publish_explanation': True, 'request_key': str(uuid4()),
    })
    assert out_a.status_code == 200, out_a.text

    revk = org_b.post(f'/v1/projects/{pid_b}/partners', json={
        'action': 'revoke', 'link_id': link_ab, 'parent_project_id': pid_a,
        'reason': 'Schedule shifted to next month.', 'request_key': str(uuid4()),
    })
    assert revk.status_code == 200, revk.text
    assert revk.json()['status'] == 'revoked'

    # Prior outcome flagged stale/needs_review, Beta's volunteer signup stays attended, unpublished title redacted
    assert org_a.get(f'/v1/projects/{pid_a}/outcome').json()['latest']['needs_review'] is True
    assert org_b.get(f'/v1/projects/{pid_b}/community').json()['host']['role_signups'][0]['status'] == 'attended'
    assert 'Campaign Beta Translation Guides' not in [
        d['partner_title'] for d in org_c.get(f'/v1/projects/{pid_a}/partners').json()['dependencies']
    ] or any(d['revoked'] for d in org_c.get(f'/v1/projects/{pid_a}/partners').json()['dependencies'])
