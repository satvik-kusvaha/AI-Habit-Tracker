from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, DateField, RadioField, TextAreaField
from wtforms.validators import DataRequired


class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Sign Up!')

class LoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Log In!')

class QuestForm(FlaskForm):
    task_title = StringField('Task Title', validators=[DataRequired()])
    task_description = TextAreaField('Task Description')
    due_date = DateField('Due Date', format='%Y-%m-%d', validators=[DataRequired()], render_kw={"type": "date"})
    difficulty = RadioField(
    'Difficulty',
    choices=[
        ('Easy', 'Easy'),
        ('Medium', 'Medium'),
        ('Hard', 'Hard')
    ],
    validators=[DataRequired()]
    )
    repeatable = RadioField(
    'Repeatable',
    choices=[
        ('None', 'None'),
        ('Daily', 'Daily'),
        ('Weekly', 'Weekly'),
        ('Monthly', 'Monthly')
    ],
    validators=[DataRequired()]
    )
    category = RadioField(
    'Category',
    choices=[
        ('Fitness', 'Fitness'),
        ('Learning', 'Learning'),
        ('Reviewing', 'Reviewing'),
        ('Reading', 'Reading'),
        ('Other', 'Other')
    ],
    validators=[DataRequired()]
    )
    submit = SubmitField('Create Task')

class AIQuestForm(FlaskForm):
    goal_description = TextAreaField(
        'What do you want to accomplish?',
        validators=[DataRequired()]
    )
    submit = SubmitField('Create Task')