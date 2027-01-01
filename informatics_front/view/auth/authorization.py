from typing import Optional

from flask import current_app
from flask.views import MethodView
from marshmallow import fields
from werkzeug import exceptions as exc
from werkzeug.exceptions import BadRequest

from informatics_front.utils.auth.request_user import current_user
from informatics_front.model import db
from informatics_front.model.refresh_tokens import RefreshToken
from informatics_front.utils.args import parse_args
from informatics_front.utils.auth.middleware import login_required
from informatics_front.utils.auth.make_jwt import decode_jwt_token, generate_auth_token, generate_refresh_token
from informatics_front.utils.response import jsonify
from informatics_front.utils.services import moodle
from informatics_front.utils.sqla.race_handler import get_or_create
from informatics_front.view.auth.serializers.auth import UserAuthSerializer


class LoginApi(MethodView):
    post_args = {
        'username': fields.String(required=True),
        'password': fields.String(required=True)
    }

    def post(self):

        args = parse_args(self.post_args)

        moodle_user = moodle.fetch_user(args['username'], args['password'])
        if moodle_user is None:
            raise exc.Forbidden('Неправильный логин или пароль')

        current_app.logger.debug(f'user_id={moodle_user["id"]} has logged in')

        token = generate_refresh_token(moodle_user['id'])
        refresh_token, _ = get_or_create(RefreshToken, token=token, user_id=moodle_user['id'])
        db.session.add(refresh_token)
        db.session.commit()

        user_data = UserAuthSerializer().dump({
            **moodle_user,
            'token': generate_auth_token(moodle_user['id'], moodle_user['firstname'],
                                         moodle_user['lastname'], moodle_user['roles']),
            'refresh_token': token,
        })

        return jsonify(user_data)


class LogoutApi(MethodView):
    post_args = {
        'refresh_token': fields.String(required=True),
    }

    @login_required
    def post(self):
        args = parse_args(self.post_args)

        db.session.query(RefreshToken).filter_by(user_id=current_user.id,
                                                 token=args.get('refresh_token')).delete()
        db.session.commit()

        current_app.logger.debug(f'user_id={current_user.id} has logged out')

        return jsonify({}, 200)


class RefreshTokenApi(MethodView):
    post_args = {
        'refresh_token': fields.String(required=True),
    }

    @staticmethod
    def _validate_token(token) -> Optional[RefreshToken]:
        payload = decode_jwt_token(token)

        if not payload or not payload.get('user_id'):
            return None

        refresh_token = db.session.query(RefreshToken) \
            .filter_by(user_id=payload['user_id'], token=token, valid=True) \
            .one_or_none()

        if refresh_token is None:
            return None

        return refresh_token

    def post(self):
        args = parse_args(self.post_args)
        token = args.get('refresh_token')

        refresh_token = self._validate_token(token)
        # Ask Moodle again: roles may have changed, or the user may be gone.
        moodle_user = refresh_token and moodle.fetch_user_by_id(refresh_token.user_id)
        if moodle_user is None:
            current_app.logger.warning(f'Someone has sent invalid refresh token')
            raise exc.Forbidden('Токен для обновления сессии недействителен')

        excludes = ('refresh_token',)
        serializer = UserAuthSerializer(exclude=excludes)
        user_data = serializer.dump({
            **moodle_user,
            'token': generate_auth_token(moodle_user['id'], moodle_user['firstname'],
                                         moodle_user['lastname'], moodle_user['roles']),
        })

        current_app.logger.debug(f'user_id={moodle_user["id"]} token has been refreshed')

        return jsonify(user_data)


class PasswordResetApi(MethodView):
    """Has Moodle mail a password reset link for an email or a username. Moodle changes the password.
    """
    post_args = {
        'email': fields.String(load_default=None),
        'username': fields.String(load_default=None),
    }

    def post(self):
        args = parse_args(self.post_args)

        email, username = args.get('email'), args.get('username')
        if not any((email, username)):
            raise BadRequest()

        if not moodle.request_password_reset(username=username, email=email):
            raise BadRequest('Запрос не выполнен. Или пользователь с такими  '
                             'данными не найден, или у найденого пользователя нет email')

        return jsonify({})
