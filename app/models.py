from app import db, login
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    is_admin = db.Column(db.Boolean, default=False)
    score = db.Column(db.Float, default=0.0)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login.user_loader
def load_user(id):
    return User.query.get(int(id))


class Challenge(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text)
    flag = db.Column(db.String(200))
    points = db.Column(db.Integer, default=100)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    # exp_cmd: command to run the official exploit against a running target
    exp_cmd = db.Column(db.String(500))
    # contest relationship
    contest_id = db.Column(db.Integer, db.ForeignKey('contest.id'))


class Contest(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text)
    start_at = db.Column(db.DateTime)
    end_at = db.Column(db.DateTime)
    challenges = db.relationship('Challenge', backref='contest', lazy='dynamic')


class ContestRound(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    contest_id = db.Column(db.Integer, db.ForeignKey('contest.id'), nullable=False)
    name = db.Column(db.String(140), nullable=False)
    start_at = db.Column(db.DateTime)
    end_at = db.Column(db.DateTime)
    multiplier = db.Column(db.Float, default=1.0)

    contest = db.relationship('Contest', backref=db.backref('rounds', lazy='dynamic'))


class ContestRoundScore(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    round_id = db.Column(db.Integer, db.ForeignKey('contest_round.id'), nullable=False)
    score = db.Column(db.Float, default=0.0)

    user = db.relationship('User', backref=db.backref('round_scores', lazy='dynamic'))
    round = db.relationship('ContestRound', backref=db.backref('scores', lazy='dynamic'))


class ContestScore(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    contest_id = db.Column(db.Integer, db.ForeignKey('contest.id'), nullable=False)
    score = db.Column(db.Float, default=0.0)

    user = db.relationship('User', backref=db.backref('contest_scores', lazy='dynamic'))
    contest = db.relationship('Contest', backref=db.backref('scores', lazy='dynamic'))
    __table_args__ = (db.UniqueConstraint('user_id', 'contest_id', name='_user_contest_uc'),)


class Submission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenge.id'), nullable=False)
    submitted_flag = db.Column(db.String(500))
    correct = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('submissions', lazy='dynamic'))
    challenge = db.relationship('Challenge', backref=db.backref('submissions', lazy='dynamic'))


class Defense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    challenge_id = db.Column(db.Integer, db.ForeignKey('challenge.id'), nullable=False)
    filename = db.Column(db.String(260))
    image_name = db.Column(db.String(200))
    status = db.Column(db.String(64), default='uploaded')
    result = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('defenses', lazy='dynamic'))
    challenge = db.relationship('Challenge', backref=db.backref('defenses', lazy='dynamic'))
