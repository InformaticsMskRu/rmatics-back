import datetime
import json
from typing import List, Optional

import jwt
from flask import current_app

from informatics_front.utils.functions import utcnow


def generate_auth_token(user_id: int, firstname: str, lastname: str, roles: List[str]) -> str:
    expiration = utcnow() + datetime.timedelta(
        seconds=current_app.config.get('JWT_TOKEN_EXP'))

    d = {
        'id': user_id,
        'firstname': firstname,
        'lastname': lastname,
        # A JSON string, not a list: RequestUser.is_teacher relies on substring matching.
        'roles': json.dumps(roles),
        'exp': expiration,
    }
    return jwt.encode(d, current_app.config['SECRET_KEY'], algorithm='HS256')


def generate_refresh_token(user_id: int) -> str:
    expiration = utcnow() + datetime.timedelta(
        seconds=current_app.config.get('JWT_REFRESH_TOKEN_EXP', ))
    d = {
        'user_id': user_id,
        'exp': expiration,
    }
    return jwt.encode(d, current_app.config['SECRET_KEY'], algorithm='HS256')


def decode_jwt_token(token: str) -> Optional[dict]:
    token_options = {'require': ['exp']}
    try:
        return jwt.decode(token, current_app.config['SECRET_KEY'],
                          options=token_options, algorithms=['HS256'])
    except jwt.PyJWTError:
        return None
