from informatics_front.model.base import db
from informatics_front.utils.functions import utcnow


class Comment(db.Model):
    __tablename__ = "run_comments"
    __table_args__ = (
        db.Index('ix_run_comments_user', 'user_id', 'is_read', 'date'),
        {'schema': 'pynformatics'},
    )

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.DateTime, nullable=False, default=utcnow)
    run_id = db.Column(db.Integer, nullable=False, default=0)  # deprecated
    contest_id = db.Column(db.Integer, nullable=False, default=0)  # deprecated
    user_id = db.Column(db.Integer, nullable=False)
    author_user_id = db.Column(db.Integer, db.ForeignKey('moodle.mdl_user.id'), nullable=False, index=True)
    author_user = db.relation("User", uselist=False, lazy='select')
    lines = db.Column(db.Text, nullable=False, default='')
    comment = db.Column(db.Text, nullable=False, default='')
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    py_run_id = db.Column(db.BigInteger, index=True)
