from logging.config import dictConfig

from flask import Flask

from informatics_front import cli
from informatics_front.model import db
from informatics_front.plugins import migrate, internal_rmatics
from informatics_front.utils.auth.middleware import authenticate
from informatics_front.utils.error_handlers import register_error_handlers
from informatics_front.view.auth.routes import auth_blueprint
from informatics_front.view.course.contest.route import contest_blueprint, run_blueprint
from informatics_front.view.course.monitor.route import monitor_blueprint
from informatics_front.view.course.workshop.route import workshop_blueprint


def create_app(config):
    dictConfig({
        'version': 1,
        'formatters': {'default': {
            'format': '[%(asctime)s] %(levelname)s in %(module)s: %(message)s',
        }},
        'handlers': {'stdout': {
            'class': 'logging.StreamHandler',
            'stream': 'ext://flask.logging.wsgi_errors_stream',
            'formatter': 'default'
        }},
        'root': {
            'level': 'INFO',
            'handlers': ['stdout']
        }
    })

    app = Flask(__name__)
    app.config.from_object(config)
    if not app.config.get('SECRET_KEY'):
        # It signs the login tokens: a default here would let anyone forge them.
        raise RuntimeError('SECRET_KEY is not set')
    app.url_map.strict_slashes = False
    app.logger.info(f'Running with {config} module')

    db.init_app(app)
    migrate.init_app(app, db)
    internal_rmatics.init_app(app)

    app.before_request(authenticate)
    register_error_handlers(app)

    app.register_blueprint(auth_blueprint)
    app.register_blueprint(run_blueprint)
    app.register_blueprint(contest_blueprint)
    app.register_blueprint(workshop_blueprint)
    app.register_blueprint(monitor_blueprint)

    app.cli.add_command(cli.test)

    return app