from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField, TextAreaField, SelectField, IntegerField
from wtforms.validators import DataRequired, Email, EqualTo, Length
from flask_wtf.file import FileField, FileAllowed, FileRequired
from datetime import datetime


class LoginForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired()])
    password = PasswordField('密码', validators=[DataRequired()])
    remember_me = BooleanField('记住我')
    submit = SubmitField('登录')


class RegistrationForm(FlaskForm):
    username = StringField('用户名', validators=[DataRequired(), Length(min=3, max=64)])
    email = StringField('邮箱', validators=[DataRequired(), Email()])
    password = PasswordField('密码', validators=[DataRequired()])
    password2 = PasswordField('重复密码', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('注册')


class ChallengeForm(FlaskForm):
    title = StringField('题目标题', validators=[DataRequired(), Length(max=140)])
    description = TextAreaField('题目描述', validators=[Length(max=2000)])
    flag = StringField('Flag', validators=[Length(max=200)])
    points = IntegerField('分值')
    contest_id = SelectField('比赛', coerce=int, choices=[], default=0)
    submit = SubmitField('保存')


class SubmitFlagForm(FlaskForm):
    flag = StringField('Flag', validators=[DataRequired(), Length(max=500)])
    submit = SubmitField('提交')


class DefenseUploadForm(FlaskForm):
    package = FileField('防护包 (.tar.gz)', validators=[FileRequired(), FileAllowed(['gz', 'tar', 'tgz'], '只允许 .tar.gz/.tgz')])
    submit = SubmitField('上传防护包')


class ContestForm(FlaskForm):
    name = StringField('比赛名称', validators=[DataRequired(), Length(max=140)])
    description = TextAreaField('描述', validators=[Length(max=2000)])
    start_at = StringField('开始时间 (ISO格式，例如 2026-03-24T10:00)')
    end_at = StringField('结束时间 (ISO格式，例如 2026-03-24T18:00)')
    submit = SubmitField('保存')


class ContestRoundForm(FlaskForm):
    name = StringField('轮次名称', validators=[DataRequired(), Length(max=140)])
    start_at = StringField('开始时间 (ISO格式，例如 2026-03-24T10:00)')
    end_at = StringField('结束时间 (ISO格式，例如 2026-03-24T12:00)')
    multiplier = StringField('得分倍率 (例如 1.0)')
    submit = SubmitField('添加轮次')
