from flask_migrate import Migrate

from informatics_front.utils.services.internal_rmatics import InternalRmatics

internal_rmatics = InternalRmatics()
migrate = Migrate()
