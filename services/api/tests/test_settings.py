from fastapi.testclient import TestClient

from test_api import account, app


def test_account_settings_are_private_and_survive_profile_updates():
    first, _ = account('Settings owner')
    second, _ = account('Another account')
    assert TestClient(app).get('/v1/settings').status_code == 401
    assert first.get('/v1/settings').json() == {
        'theme': 'light',
        'theme_saved': False,
        'event_reminders_in_app': True,
        'message_alerts_in_app': True,
        'event_reminders_email': False,
        'message_alerts_email': False,
        'email_delivery_available': False,
        'email_verification_available': False,
    }
    draft = {'theme': 'dark', 'event_reminders_in_app': False, 'message_alerts_in_app': False,
             'event_reminders_email': True, 'message_alerts_email': True}
    saved = first.post('/v1/settings', json=draft)
    assert saved.status_code == 200
    assert first.post('/v1/profile', json={'city': 'Claremont'}).status_code == 200
    assert first.get('/v1/settings').json() == {**draft, 'theme_saved': True, 'email_delivery_available': False, 'email_verification_available': False}
    assert second.get('/v1/settings').json()['theme'] == 'light'
    assert first.post('/v1/settings', json={'theme': 'light'}).json()['theme_saved'] is True
    assert first.get('/v1/settings').json()['theme_saved'] is True
    assert first.post('/v1/settings', json={'theme': 'system'}).status_code == 422
    assert first.post('/v1/settings', json={'user_id': 'other'}).status_code == 422
