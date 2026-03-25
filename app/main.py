from flask import Blueprint, render_template, redirect, url_for, flash, request, Response
from flask_login import login_required, current_user
from app.models import Challenge, Submission, User, ContestScore, Contest, ContestRound, ContestRoundScore, Defense
from app.scoring import compute_awdp_award
from math import ceil
from datetime import timedelta
from datetime import datetime
from app.forms import ChallengeForm, SubmitFlagForm
from app import db
import os
from werkzeug.utils import secure_filename
from app.forms import DefenseUploadForm
from config import basedir
import tarfile
import os
import subprocess
import sys

bp = Blueprint('main', __name__, template_folder='../templates')


@bp.route('/')
def index():
    return render_template('index.html')


@bp.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')


@bp.route('/challenges')
def challenges():
    # show by contests
    contests = Contest.query.order_by(Contest.start_at.asc().nullsfirst()).all()
    uncat = Challenge.query.filter_by(contest_id=None).all()
    now = datetime.now()
    return render_template('challenges.html', contests=contests, uncat=uncat, now=now)


@bp.route('/defense/<int:def_id>/result')
def defense_result(def_id):
    d = Defense.query.get_or_404(def_id)
    # return HTML fragment for modal display
    return render_template('defense_result_fragment.html', defense=d)


@bp.route('/defense/<int:def_id>/download')
def defense_download(def_id):
    d = Defense.query.get_or_404(def_id)
    content = d.result or ''
    filename = f"defense_{def_id}_result.txt"
    return Response(content, mimetype='text/plain', headers={
        'Content-Disposition': f'attachment; filename={filename}'
    })


@bp.route('/challenge/<int:challenge_id>', methods=['GET', 'POST'])
def challenge_detail(challenge_id):
    c = Challenge.query.get_or_404(challenge_id)
    form = SubmitFlagForm()
    already_correct = False
    if current_user.is_authenticated:
        prev = Submission.query.filter_by(user_id=current_user.id, challenge_id=c.id, correct=True).first()
        already_correct = bool(prev)
    # limit submissions per team (user) to 10 attempts per challenge
    if current_user.is_authenticated and not current_user.is_admin:
        attempt_count = Submission.query.filter_by(user_id=current_user.id, challenge_id=c.id).count()
    else:
        attempt_count = 0
    if form.validate_on_submit():
        # enforce attempt limit for non-admin users
        if current_user.is_authenticated and not current_user.is_admin and attempt_count >= 10:
            flash('本题提交次数已达上限（10 次），无法继续提交。')
            return redirect(url_for('main.challenge_detail', challenge_id=c.id))
        if not current_user.is_authenticated:
            flash('请先登录后提交')
            return redirect(url_for('auth.login'))
        submitted = form.flag.data.strip()
        correct = (submitted == c.flag)
        sub = Submission(user_id=current_user.id, challenge_id=c.id, submitted_flag=submitted, correct=correct)
        db.session.add(sub)
        # award points only for first correct submission by this user
        if correct:
            prev_correct = Submission.query.filter_by(user_id=current_user.id, challenge_id=c.id, correct=True).first()
            if not prev_correct:
                # determine active round (if any)
                now_local = datetime.now()
                active_round = None
                if c.contest_id:
                    active_round = ContestRound.query.filter(ContestRound.contest_id == c.contest_id, ContestRound.start_at <= now_local, ContestRound.end_at >= now_local).first()

                awarded = compute_awdp_award(c, current_user, active_round=active_round)

                # award to contest-specific score if challenge belongs to a contest
                if c.contest_id:
                    cs = ContestScore.query.filter_by(user_id=current_user.id, contest_id=c.contest_id).first()
                    if not cs:
                        cs = ContestScore(user_id=current_user.id, contest_id=c.contest_id, score=0.0)
                        db.session.add(cs)
                    cs.score = (cs.score or 0.0) + awarded
                    # also update per-round score if applicable
                    if active_round:
                        rs = ContestRoundScore.query.filter_by(user_id=current_user.id, round_id=active_round.id).first()
                        if not rs:
                            rs = ContestRoundScore(user_id=current_user.id, round_id=active_round.id, score=0.0)
                            db.session.add(rs)
                        rs.score = (rs.score or 0.0) + awarded

                # always update global user.score as well
                try:
                    current_user.score = (current_user.score or 0.0) + awarded
                except Exception:
                    current_user.score = float(awarded)
        db.session.commit()
        if correct:
            flash(f'提交正确，得分 +{c.points}')
        else:
            flash('提交错误')
        return redirect(url_for('main.challenge_detail', challenge_id=c.id))
    # gather extra info for frontend: active round, contest/round/user scores, recent submissions and defenses
    active_round = None
    if c.contest_id:
        now_local = datetime.now()
        # try stored rounds first
        active_round = ContestRound.query.filter(ContestRound.contest_id == c.contest_id, ContestRound.start_at <= now_local, ContestRound.end_at >= now_local).first()
        # if no stored rounds, compute half-hour virtual rounds from contest start to end
        if not active_round:
            contest = Contest.query.get(c.contest_id)
            if contest and contest.start_at and contest.end_at:
                # compute which 30-min slot we're in
                total_seconds = (contest.end_at - contest.start_at).total_seconds()
                if total_seconds > 0:
                    slot = int((now_local - contest.start_at).total_seconds() // 1800)
                    if slot >= 0:
                        slot_start = contest.start_at + timedelta(minutes=30 * slot)
                        slot_end = min(contest.end_at, slot_start + timedelta(minutes=30))
                        if slot_start <= now_local <= slot_end:
                            # build a transient round-like object
                            class VRound:
                                pass
                            vr = VRound()
                            vr.id = None
                            vr.name = f"轮次 {slot + 1}"
                            vr.start_at = slot_start
                            vr.end_at = slot_end
                            vr.multiplier = 1.0
                            active_round = vr

    contest_score = None
    round_score = None
    user_global_score = None
    if current_user.is_authenticated:
        user_global_score = current_user.score or 0.0
        if c.contest_id:
            cs = ContestScore.query.filter_by(user_id=current_user.id, contest_id=c.contest_id).first()
            contest_score = cs.score if cs else 0.0
            if active_round:
                rs = ContestRoundScore.query.filter_by(user_id=current_user.id, round_id=active_round.id).first()
                round_score = rs.score if rs else 0.0

    recent_submissions = Submission.query.filter_by(challenge_id=c.id).order_by(Submission.created_at.desc()).limit(50).all()
    recent_defenses = Defense.query.filter_by(challenge_id=c.id).order_by(Defense.created_at.desc()).all()

    return render_template('challenge_detail.html', challenge=c, form=form, already_correct=already_correct,
                           active_round=active_round, contest_score=contest_score, round_score=round_score,
                           user_global_score=user_global_score, submissions=recent_submissions, defenses=recent_defenses)


@bp.route('/contest/<int:contest_id>')
def contest_detail(contest_id):
    contest = Contest.query.get_or_404(contest_id)
    # build virtual half-hour rounds list
    rounds = []
    if contest.start_at and contest.end_at:
        total_seconds = (contest.end_at - contest.start_at).total_seconds()
        if total_seconds > 0:
            n = int(ceil(total_seconds / 1800.0))
            for i in range(n):
                start = contest.start_at + timedelta(minutes=30 * i)
                end = min(contest.end_at, start + timedelta(minutes=30))
                rounds.append({'index': i + 1, 'start': start, 'end': end})
    # find active round
    now_local = datetime.now()
    active_idx = None
    for r in rounds:
        if r['start'] <= now_local <= r['end']:
            active_idx = r['index']
            active_end = r['end']
            break
    else:
        active_end = None

    return render_template('contest_detail.html', contest=contest, rounds=rounds, active_idx=active_idx, active_end=active_end)


@bp.route('/defend/<int:challenge_id>/upload', methods=['GET', 'POST'])
@login_required
def defend_upload(challenge_id):
    c = Challenge.query.get_or_404(challenge_id)
    form = DefenseUploadForm()
    if form.validate_on_submit():
        f = form.package.data
        fname = secure_filename(f.filename)
        upload_dir = os.path.join(basedir, 'instance', 'uploads')
        os.makedirs(upload_dir, exist_ok=True)
        save_path = os.path.join(upload_dir, fname)
        f.save(save_path)
        # Reject packages that contain a Dockerfile for challenges that only accept patches
        try:
            if tarfile.is_tarfile(save_path):
                with tarfile.open(save_path, 'r:*') as tar:
                    for member in tar.getmembers():
                        # check for Dockerfile at any path
                        if os.path.basename(member.name) == 'Dockerfile':
                            os.remove(save_path)
                            flash('此题只允许补丁包（不要包含 Dockerfile），请上传补丁包')
                            return redirect(url_for('main.defend_upload', challenge_id=challenge_id))
                    # require update.sh and ensure it references the required target path
                    members = [m.name for m in tar.getmembers()]
                    if 'update.sh' not in [os.path.basename(m) for m in members]:
                        os.remove(save_path)
                        flash('补丁包必须包含 update.sh，用于在容器内应用补丁（请参考说明）')
                        return redirect(url_for('main.defend_upload', challenge_id=challenge_id))
                    # read update.sh content
                    try:
                        upd = None
                        for m in tar.getmembers():
                            if os.path.basename(m.name) == 'update.sh':
                                upd = m
                                break
                        if upd is None:
                            os.remove(save_path)
                            flash('补丁包必须包含 update.sh')
                            return redirect(url_for('main.defend_upload', challenge_id=challenge_id))
                        fobj = tar.extractfile(upd)
                        if not fobj:
                            os.remove(save_path)
                            flash('无法读取 update.sh，请检查包内容')
                            return redirect(url_for('main.defend_upload', challenge_id=challenge_id))
                        content = fobj.read().decode(errors='ignore')
                        # enforce use of /home/ctf/pwn
                        if '/home/ctf/pwn' not in content:
                            os.remove(save_path)
                            flash('update.sh 必须在容器中将补丁部署到 /home/ctf/pwn，请修改后重试')
                            return redirect(url_for('main.defend_upload', challenge_id=challenge_id))
                    except Exception:
                        if os.path.exists(save_path):
                            os.remove(save_path)
                        flash('无法验证 update.sh 内容，请确保其可读且包含 /home/ctf/pwn')
                        return redirect(url_for('main.defend_upload', challenge_id=challenge_id))
        except Exception:
            # if inspection fails, remove file and reject to be safe
            if os.path.exists(save_path):
                os.remove(save_path)
            flash('上传包无效或检查失败，请确保上传为合法的补丁包')
            return redirect(url_for('main.defend_upload', challenge_id=challenge_id))

        d = Defense(user_id=current_user.id, challenge_id=c.id, filename=save_path, status='uploaded')
        db.session.add(d)
        db.session.commit()
        flash('防护包已上传，评估将自动在后台运行')
        # 启动后台评估进程（非阻塞）
        try:
            # use absolute path to python and script to avoid PATH issues
            python = sys.executable or 'python3'
            # evaluate_defense.py is located at the repository root next to run.py
            script = os.path.join(basedir, 'evaluate_defense.py')
            # fallback: try parent directories if not found
            if not os.path.exists(script):
                script = os.path.join(basedir, '..', 'evaluate_defense.py')
            # Launch as detached background process
            subprocess.Popen([python, script, str(d.id)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            # if background launch fails, leave as uploaded and let admin run manually
            pass
        return redirect(url_for('main.challenges'))
    return render_template('defend_upload.html', form=form, challenge=c)


@bp.route('/leaderboard')
def leaderboard():
    contest_id = request.args.get('contest_id', type=int)
    contests = Contest.query.order_by(Contest.name).all()
    if contest_id:
        # build rows including all users, default score 0 when no ContestScore
        users = User.query.all()
        rows = []
        for u in users:
            cs = ContestScore.query.filter_by(user_id=u.id, contest_id=contest_id).first()
            rows.append((u.username, cs.score if cs and cs.score is not None else 0))
        # sort by score desc, then username
        rows.sort(key=lambda x: (-x[1], x[0]))
        rows = rows[:200]
        return render_template('leaderboard.html', rows=rows, contest_id=contest_id, contests=contests)

    # global leaderboard: use User.score (fallback to 0)
    users = User.query.all()
    users_sorted = sorted(users, key=lambda u: -((u.score or 0)))[:200]
    return render_template('leaderboard.html', users=users_sorted, contests=contests)


@bp.route('/challenges/add', methods=['GET', 'POST'])
@login_required
def add_challenge():
    if not current_user.is_admin:
        flash('没有权限')
        return redirect(url_for('main.index'))
    form = ChallengeForm()
    # populate contest choices
    contests_choices = [(0, '(无)')]
    for ct in Contest.query.order_by(Contest.name).all():
        contests_choices.append((ct.id, ct.name))
    form.contest_id.choices = contests_choices
    if form.validate_on_submit():
        c = Challenge(title=form.title.data, description=form.description.data, flag=form.flag.data)
        c.points = form.points.data or 100
        cid = form.contest_id.data
        c.contest_id = cid if cid and cid != 0 else None
        db.session.add(c)
        db.session.commit()
        flash('题目已添加')
        return redirect(url_for('main.challenges'))
    return render_template('add_challenge.html', form=form)
