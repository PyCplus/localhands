from fastapi.testclient import TestClient

from test_api import account, app
from test_community import action, create
from test_neighbors import get, post


def test_bookmarks_are_private_idempotent_and_preserve_opportunity_permissions():
    host, _ = account('Host')
    volunteer, _ = account('Volunteer')
    other, _ = account('Another volunteer')
    guest = TestClient(app)
    listing = create(host)
    private = create(host, visibility='private')
    sample = create(host, demo=True)
    collection = '/saved-opportunities'
    path = f"{collection}/{listing['id']}"
    share_path = f"/projects/{listing['id']}/community"

    get(guest,collection,401)
    post(guest,path,{'saved':True},401)
    assert get(guest,share_path)['title']==listing['title']
    assert 'host' not in get(guest,share_path)
    for inaccessible in (private,sample):
        post(volunteer,f"{collection}/{inaccessible['id']}",{'saved':True},404)

    for _ in range(2):
        assert post(volunteer,path,{'saved':True})=={'saved':True}
    saved, = get(volunteer,collection)
    assert saved['id']==listing['id'] and 'host' not in saved
    assert get(host,collection)==get(other,collection)==[]
    assert not get(volunteer,share_path)['role_signups']
    assert not get(volunteer,'/impact')['community_points']

    post(other,path,{'saved':False})
    assert [item['id'] for item in get(volunteer,collection)]==[listing['id']]
    assert action(host,listing,'unpublish',{}).status_code==200
    assert get(volunteer,collection)==[]
    get(guest,share_path,404)
    post(volunteer,path,{'saved':True},404)
    assert post(volunteer,path,{'saved':False})=={'saved':False}
    assert post(volunteer,path,{'saved':False})=={'saved':False}
