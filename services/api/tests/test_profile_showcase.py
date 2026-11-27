from fastapi.testclient import TestClient

from test_api import account, app
from test_community import action, create, signup
from test_neighbors import get, post


def test_member_controls_their_introduction_and_can_feature_only_earned_badges():
    host, _ = account('Host')
    volunteer, member = account('Volunteer')
    viewer, _ = account('Visitor')
    path = f"/members/{member['id']}"
    edit = '/members/me/showcase'
    draft = {'about':'I help beginners feel welcome.', 'featured_badge_ids':['first-step']}
    post(TestClient(app),edit,draft,401)
    post(viewer,edit,{**draft,'user_id':member['id']},422)
    post(volunteer,edit,draft,422)

    event = create(host)
    offer = signup(volunteer,event)
    assert action(host,event,'confirm_role',{'signup_id':offer['id']}).status_code==200
    assert action(host,event,'attendance',{'signup_id':offer['id'],'minutes':60}).status_code==200
    post(volunteer,edit,{**draft,'featured_badge_ids':['first-step','first-step']},422)
    post(volunteer,edit,{**draft,'about':'x'*281},422)
    assert post(volunteer,edit,{**draft,'about':'  '+draft['about']+'  '})==draft
    assert get(volunteer,path)['showcase']==draft
    get(viewer,path,404)

    post(volunteer,'/profile',{'public_profile':True})
    profile = get(viewer,path)
    assert profile['showcase']==draft and [badge['id'] for badge in profile['badges']]==['first-step']
    post(volunteer,edit,{'about':'','featured_badge_ids':[]})
    assert get(viewer,path)['showcase']=={'about':'','featured_badge_ids':[]}


def test_private_showcase_is_hidden_even_in_friend_profiles():
    first, member = account('Neighbor')
    friend, other = account('Friend')
    path = f"/members/{member['id']}"
    post(first,'/profile',{'public_profile':True})
    post(friend,f'{path}/connection',{'action':'request'})
    post(first,f"/members/{other['id']}/connection",{'action':'accept'})
    about = {'about':'My introduction.', 'featured_badge_ids':[]}
    post(first,'/members/me/showcase',about)
    assert get(friend,path)['showcase']==about
    post(first,'/profile',{'public_profile':False})
    assert get(friend,path)['showcase'] is None
    assert get(first,path)['showcase']==about
