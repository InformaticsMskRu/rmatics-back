from types import SimpleNamespace

import pytest

from flask import Flask

from informatics_front.model import User, db
from informatics_front.utils.auth.make_jwt import generate_auth_token

VALID_TIME = 100500


@pytest.yield_fixture
def token(app: Flask, users: dict):
    user = db.session.query(User).get(users[0]['id'])

    previous_config_data = app.config.get('JWT_TOKEN_EXP')
    app.config['JWT_TOKEN_EXP'] = VALID_TIME

    token = generate_auth_token(user.id, user.firstname, user.lastname, ['student'])
    yield token

    app.config['JWT_TOKEN_EXP'] = previous_config_data


@pytest.yield_fixture
def expired_token(app: Flask, users: dict):
    user = db.session.query(User).get(users[0]['id'])

    previous_config_data = app.config.get('JWT_TOKEN_EXP')
    app.config['JWT_TOKEN_EXP'] = -1

    token = generate_auth_token(user.id, user.firstname, user.lastname, ['student'])
    yield token

    app.config['JWT_TOKEN_EXP'] = previous_config_data


@pytest.fixture(autouse=True)
def moodle(mocker):
    """The login view asks Moodle who the user is; the tests must not need a live Moodle.

    Set `token_response` or `user_response` to change what the fake Moodle answers.
    """
    fake = SimpleNamespace(token_response={'token': 'moodle-token'}, user_response=None,
                           roles=['student', 'editingteacher'], calls=[])

    def post(url, data, timeout):
        fake.calls.append((url, data))
        response = mocker.Mock()
        if 'password' in data:
            fake.username = data['username']
            response.json.return_value = fake.token_response
        elif fake.user_response is not None:
            response.json.return_value = fake.user_response
        else:
            if data['wsfunction'] == 'local_pynformatics_get_user':
                user = db.session.query(User).filter_by(id=data['userid']).one()
            else:
                user = db.session.query(User).filter_by(username=fake.username).one()
            response.json.return_value = {
                'id': user.id, 'username': user.username, 'firstname': 'Ivan', 'lastname': 'Petrov',
                'email': 'ivan@example.com', 'roles': fake.roles,
            }
        return response

    mocker.patch('informatics_front.utils.services.moodle.requests.post', side_effect=post)
    return fake
