from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.models import Challenge, Submission, User
from app.forms import ChallengeForm
from app import db
import subprocess
import sys
import os
from app.models import Defense
from config import basedir
from app.models import Contest
from app.forms import ContestForm
from app.models import ContestRound
from app.forms import ContestRoundForm
from datetime import datetime

bp = Blueprint('admin', __name__, template_folder='../templates')


def admin_required(f):
    from functools import wraps

    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_admin:
            flash('需要管理员权限')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)

    return decorated


@bp.route('/')
@login_required
@admin_required
def index():
    return redirect(url_for('admin.challenges'))


@bp.route('/challenges')
@login_required
@admin_required
def challenges():
    items = Challenge.query.order_by(Challenge.created_at.desc()).all()
    return render_template('admin_challenges.html', challenges=items)


@bp.route('/submissions')
@login_required
@admin_required
def submissions():
    items = Submission.query.order_by(Submission.created_at.desc()).limit(200).all()
    return render_template('admin_submissions.html', submissions=items)


@bp.route('/defenses')
@login_required
@admin_required
def defenses():
    items = Defense.query.order_by(Defense.created_at.desc()).all()
    return render_template('admin_defenses.html', defenses=items)


@bp.route('/defenses/<int:def_id>/evaluate', methods=['POST'])
@login_required
@admin_required
def evaluate(def_id):
    d = Defense.query.get_or_404(def_id)
    if d.status in ('running', 'queued'):
        flash('该防护包正在评估或已排队')
        return redirect(url_for('admin.defenses'))
    # mark queued
    d.status = 'queued'
    db.session.commit()

    # launch evaluation as detached subprocess
    script = os.path.join(basedir, 'evaluate_defense.py')
    try:
        # use sys.executable to run with same python
        with open(os.devnull, 'wb') as devnull:
            subprocess.Popen([sys.executable, script, str(d.id)], stdout=devnull, stderr=devnull)
        flash('已开始后台评估')
    except Exception as e:
        d.status = 'error'
        d.result = f'start failed: {e}'
        db.session.commit()
        flash('启动评估失败: ' + str(e))
    return redirect(url_for('admin.defenses'))


@bp.route('/contests', methods=['GET', 'POST'])
@login_required
@admin_required
def contests():
    form = ContestForm()
    if form.validate_on_submit():
        c = Contest(name=form.name.data, description=form.description.data)
        # parse start/end if provided (ISO format)
        try:
            if form.start_at.data:
                c.start_at = datetime.fromisoformat(form.start_at.data)
            if form.end_at.data:
                c.end_at = datetime.fromisoformat(form.end_at.data)
        except Exception:
            flash('开始/结束时间格式不正确，应为 ISO 格式，例如 2026-03-24T10:00')
            return render_template('admin_contests.html', contests=items, form=form)
        db.session.add(c)
        db.session.commit()
        flash('比赛已创建')
        return redirect(url_for('admin.contests'))
    items = Contest.query.order_by(Contest.start_at.desc()).all()
    return render_template('admin_contests.html', contests=items, form=form)


@bp.route('/contests/<int:contest_id>/rounds', methods=['GET', 'POST'])
@login_required
@admin_required
def contest_rounds(contest_id):
    contest = Contest.query.get_or_404(contest_id)
    form = ContestRoundForm()
    if form.validate_on_submit():
        try:
            r = ContestRound(contest_id=contest.id, name=form.name.data)
            if form.start_at.data:
                r.start_at = datetime.fromisoformat(form.start_at.data)
            if form.end_at.data:
                r.end_at = datetime.fromisoformat(form.end_at.data)
            if form.multiplier.data:
                r.multiplier = float(form.multiplier.data)
        except Exception:
            flash('轮次数据格式不正确')
            return render_template('admin_rounds.html', contest=contest, form=form)
        db.session.add(r)
        db.session.commit()
        flash('轮次已添加')
        return redirect(url_for('admin.contest_rounds', contest_id=contest.id))
    rounds = contest.rounds.order_by(ContestRound.start_at.asc()).all()
    return render_template('admin_rounds.html', contest=contest, rounds=rounds, form=form)
