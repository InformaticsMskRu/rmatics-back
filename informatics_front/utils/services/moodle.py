"""Moodle checks and resets passwords, and says who a user is and which roles they have."""
from typing import Optional

import requests
from flask import current_app
from werkzeug.exceptions import BadGateway

TIMEOUT = 10


def fetch_user(username: str, password: str) -> Optional[dict]:
    """Returns id, username, firstname, lastname, email and roles, or None if Moodle rejects the login."""
    # POST keeps the password and the token out of URLs. Neither may be logged.
    token_response = requests.post(current_app.config['MOODLE_URL'], data={
        'username': username,
        'password': password,
        'service': 'moodle_mobile_app',
    }, timeout=TIMEOUT).json()

    token = token_response.get('token')
    if token is None:
        current_app.logger.warning(f'username={username} failed to log in: {token_response.get("errorcode")}')
        return None

    return _call(token, 'local_pynformatics_get_own_user')


def fetch_user_by_id(user_id: int) -> Optional[dict]:
    """The same for a user without their password, or None if Moodle no longer lets them in."""
    return _call(current_app.config['MOODLE_SERVICE_TOKEN'], 'local_pynformatics_get_user', userid=user_id)


def request_password_reset(username: Optional[str] = None, email: Optional[str] = None) -> bool:
    """Asks Moodle to mail a reset link. False if there is nobody it can send one to.

    With Moodle's protectusernames setting on, it is True whether or not the account exists.
    """
    # Moodle accepts only one of the two.
    params = {'email': email} if email else {'username': username}
    result = _call(current_app.config['MOODLE_SERVICE_TOKEN'], 'core_auth_request_password_reset', **params)
    return result['status'] not in ('dataerror', 'emailpasswordconfirmnotsent', 'emailpasswordconfirmnoemail')


def _call(token: str, function: str, **params) -> Optional[dict]:
    result = requests.post(current_app.config['MOODLE_WS_URL'], data={
        'wstoken': token,
        'wsfunction': function,
        'moodlewsrestformat': 'json',
        **params,
    }, timeout=TIMEOUT).json()

    # Moodle reports web service errors in the body, with status 200.
    if 'exception' in result:
        # Deleted or suspended user
        if result.get('errorcode') == 'invaliduser':
            return None
        current_app.logger.error(f'Moodle web service error: {result.get("errorcode")} {result.get("message")}')
        raise BadGateway('Не удалось получить данные пользователя из Moodle')

    return result
