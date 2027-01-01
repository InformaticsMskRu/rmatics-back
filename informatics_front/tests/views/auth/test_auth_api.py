import json
from collections import namedtuple
from time import sleep

import pytest
from flask import url_for, g

from informatics_front.utils.auth.make_jwt import decode_jwt_token
from informatics_front.utils.auth.request_user import RequestUser
from informatics_front.model import User, db
from informatics_front.model.refresh_tokens import RefreshToken


@pytest.mark.auth
def test_refresh_token(client, user_with_token):
    url = url_for('auth.refresh')
    token = user_with_token.get('token')
    resp = client.post(url, data={'refresh_token': token})

    assert resp.status_code == 200

    assert 'data' in resp.json

    content = resp.json['data']

    user: User = user_with_token['user']
    assert content.get('id') == user.id
    assert content.get('username') == user.username
    assert 'token' in content
    assert 'refresh_token' not in content


@pytest.mark.auth
def test_signin(client, users):
    url = url_for('auth.login')
    user = users[0]

    auth_credentials = {
        'username': user['user_name'],
        'password': user['password'],
    }

    resp = client.post(url, data=auth_credentials)
    assert resp.status_code == 200

    content = resp.json

    assert 'data' in content

    content = content['data']

    assert 'token' in content
    assert 'refresh_token' in content

    token = content['refresh_token']

    rt = db.session.query(RefreshToken) \
        .filter(RefreshToken.token == token) \
        .filter(RefreshToken.user_id == user['id']) \
        .one_or_none()

    assert rt is not None


@pytest.mark.auth
def test_signin_takes_user_and_roles_from_moodle(client, users, moodle):
    url = url_for('auth.login')
    credentials = {'username': users[0]['user_name'], 'password': users[0]['password']}

    content = client.post(url, data=credentials).json['data']

    assert content['id'] == users[0]['id']
    assert content['firstname'] == 'Ivan'
    payload = decode_jwt_token(content['token'])
    assert json.loads(payload['roles']) == ['student', 'editingteacher']
    assert moodle.calls[-1][1]['wstoken'] == 'moodle-token'
    assert moodle.calls[-1][1]['wsfunction'] == 'local_pynformatics_get_own_user'


@pytest.mark.auth
def test_signin_rejected_by_moodle(client, users, moodle):
    moodle.token_response = {'error': 'Invalid login', 'errorcode': 'invalidlogin'}

    resp = client.post(url_for('auth.login'), data={'username': 'user1', 'password': 'wrong'})

    assert resp.status_code == 403
    assert len(moodle.calls) == 1


@pytest.mark.auth
def test_signin_moodle_web_service_error(client, users, moodle):
    moodle.user_response = {'exception': 'webservice_access_exception', 'errorcode': 'accessexception'}

    resp = client.post(url_for('auth.login'),
                       data={'username': users[0]['user_name'], 'password': users[0]['password']})

    assert resp.status_code == 502
    assert db.session.query(RefreshToken).filter_by(user_id=users[0]['id']).count() == 0


@pytest.mark.auth
def test_refresh_rechecks_roles_in_moodle(client, user_with_token, moodle, mocker, app):
    mocker.patch.dict(app.config, {'MOODLE_SERVICE_TOKEN': 'service-token'})
    moodle.roles = ['student']

    resp = client.post(url_for('auth.refresh'), data={'refresh_token': user_with_token['token']})

    assert resp.status_code == 200
    assert json.loads(decode_jwt_token(resp.json['data']['token'])['roles']) == ['student']
    data = moodle.calls[-1][1]
    assert data['wsfunction'] == 'local_pynformatics_get_user'
    assert data['wstoken'] == 'service-token'
    assert data['userid'] == user_with_token['user'].id


@pytest.mark.auth
@pytest.mark.parametrize('errorcode, status', [('invaliduser', 403), ('invalidtoken', 502)])
def test_refresh_refused_by_moodle(client, user_with_token, moodle, errorcode, status):
    moodle.user_response = {'exception': 'moodle_exception', 'errorcode': errorcode}

    resp = client.post(url_for('auth.refresh'), data={'refresh_token': user_with_token['token']})

    assert resp.status_code == status


@pytest.mark.auth
def test_signout(client, users):
    login_url = url_for('auth.login')
    logout_url = url_for('auth.logout')
    TokensContainer = namedtuple('TokensContainer', ['token', 'refresh_token'])

    # get user
    user = users[0]
    auth_credentials = {
        'username': user.get('user_name'),
        'password': user.get('password'),
    }

    # auth user twice and store tokens
    token_containers = []
    for i in range(0, 2):
        resp = client.post(login_url, data=auth_credentials)
        assert resp.status_code == 200

        content = resp.json
        assert 'data' in content

        content = content['data']
        assert 'token' in content
        assert 'refresh_token' in content

        token_containers.append(TokensContainer(token=content.get('token'),
                                                refresh_token=content.get('refresh_token')))

        sleep(1)  # prevent getting same token based on current timestamp

    # ensure recieved tokens are unique
    assert token_containers[0].token != token_containers[1].token
    assert token_containers[0].refresh_token != token_containers[1].refresh_token

    # mock: set user id into session,
    g.user = RequestUser({'id': user.get('id')})

    # 422 if no refesh_token provided
    resp = client.post(logout_url)
    assert resp.status_code == 422

    # logout first token
    resp = client.post(logout_url, data={
        'refresh_token': token_containers[0].refresh_token
    })
    assert resp.status_code == 200

    # ensure first logged out, second — not
    assert db.session.query(RefreshToken).filter_by(user_id=user['id']).count() == 1

    # logout second session
    resp = client.post(logout_url, data={
        'refresh_token': token_containers[1].refresh_token
    })

    # ensure second logged out
    assert db.session.query(RefreshToken).filter_by(user_id=user['id']).count() == 0


@pytest.mark.auth
def test_password_reset_without_username_or_email(client, moodle):
    resp = client.post(url_for('auth.reset'), data={})

    assert resp.status_code == 400
    assert not moodle.calls


@pytest.mark.auth
@pytest.mark.parametrize('payload, sent', [
    ({'username': 'user1'}, {'username': 'user1'}),
    ({'email': 'user@example.com'}, {'email': 'user@example.com'}),
    # Moodle refuses both at once
    ({'username': 'user1', 'email': 'user@example.com'}, {'email': 'user@example.com'}),
])
def test_password_reset_asks_moodle(client, moodle, mocker, app, payload, sent):
    mocker.patch.dict(app.config, {'MOODLE_SERVICE_TOKEN': 'service-token'})
    moodle.user_response = {'status': 'emailresetconfirmsent', 'notice': '', 'warnings': []}

    resp = client.post(url_for('auth.reset'), data=payload)

    assert resp.status_code == 200
    data = moodle.calls[-1][1]
    assert data == {'wstoken': 'service-token', 'wsfunction': 'core_auth_request_password_reset',
                    'moodlewsrestformat': 'json', **sent}


@pytest.mark.auth
@pytest.mark.parametrize('response, status', [
    ({'status': 'emailpasswordconfirmmaybesent'}, 200),
    ({'status': 'dataerror'}, 400),
    ({'status': 'emailpasswordconfirmnoemail'}, 400),
    ({'exception': 'moodle_exception', 'errorcode': 'cannotmailconfirm'}, 502),
])
def test_password_reset_moodle_answers(client, moodle, response, status):
    moodle.user_response = response

    resp = client.post(url_for('auth.reset'), data={'username': 'user1'})

    assert resp.status_code == status
