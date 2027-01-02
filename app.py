from datetime import UTC, date, datetime, timedelta
import os
import random
from dateutil.relativedelta import relativedelta
from flask import Flask, jsonify, render_template, request, redirect, url_for, flash, session
from flask_login import UserMixin, login_user, LoginManager, current_user, logout_user, login_required
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, UniqueConstraint
from werkzeug.security import generate_password_hash, check_password_hash
from forms import RegisterForm, LoginForm, QuestForm, AIQuestForm
from rpg.combat import battle, battle_turn
from rpg.rpg_object_classes import Armor, Enemy, Hero, Weapon
from rpg.game import Game
import requests
import sys
from dotenv import load_dotenv
import json
from flask_apscheduler import APScheduler
from ai.context_builder import build_player_context
from ai.game_master import generate_game_master_response, generate_campaign_setup, generate_campaign_quests, generate_campaign_chapter, generate_campaign_encounters, generate_npc_advice

load_dotenv()
sys.stdout.reconfigure(encoding="utf-8")

app = Flask(__name__)
scheduler = APScheduler()

# ======================
# CONFIG
# ======================
app.config['SECRET_KEY'] = os.getenv("SECRET_KEY")

# MySQL connection (SQLAlchemy + PyMySQL)
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv("DATABASE_URL")
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False


db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)

latest_productivity_feedback = {}

# ======================
# DATABASE MODEL
# ======================
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), unique=True, nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    user_xp = db.Column(db.Integer, default=0)

    rpg_player = db.relationship(
        "RPG_Player",
        backref="user",
        uselist=False
    )

    quest_completions = db.relationship(
        "QuestCompletion",
        backref="user",
        lazy="dynamic"
    )
    gold = db.Column(db.Integer, default=0)

class Quest(db.Model):
    __tablename__ = 'quests'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    task_title = db.Column(db.String(100), nullable=False)
    task_description = db.Column(db.Text, nullable=True)
    due_date = db.Column(db.Date, nullable=False)
    difficulty = db.Column(db.String(10), nullable=False)
    repeatable = db.Column(db.String(10), nullable=False)
    category = db.Column(db.String(20), nullable=False)
    is_completed = db.Column(db.Boolean, default=False)
    next_reset = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), default="Active")
    created_at = db.Column(db.DateTime, default=datetime.now(UTC))
class QuestCompletion(db.Model):
    __tablename__ = 'quest_completions'

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )

    quest_id = db.Column(
        db.Integer,
        db.ForeignKey('quests.id'),
        nullable=False
    )

    completed_at = db.Column(
        db.Date,
        nullable=False,
        default=date.today
    )

    xp_earned = db.Column(db.Integer, nullable=False)

    difficulty = db.Column(db.String(10), nullable=False)
    category = db.Column(db.String(20), nullable=False)

class QuestFails(db.Model):
    __tablename__ = 'quest_fails'

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )

    quest_id = db.Column(
        db.Integer,
        db.ForeignKey('quests.id'),
        nullable=False
    )

    failed_at = db.Column(
        db.Date,
        nullable=False,
        default=date.today
    )

    difficulty = db.Column(db.String(10), nullable=False)
    category = db.Column(db.String(20), nullable=False)

class RPG_Player(db.Model):
    __tablename__ = 'rpg_player'

    id = db.Column(db.Integer, primary_key=True)

    player_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False,
        unique=True
    )

    level = db.Column(db.Integer, default=1)

    health = db.Column(db.Integer, default=100)
    max_health = db.Column(db.Integer, default=100)

    attack_power = db.Column(db.Integer, default=15)
    defense = db.Column(db.Integer, default=15)

    gold = db.Column(db.Integer, default=0)

class EnemyModel(db.Model):
    __tablename__ = 'enemy_types'

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(db.String(100), nullable=False)

    health = db.Column(db.Integer, default=100)
    max_health = db.Column(db.Integer, default=100)

    attack_power = db.Column(db.Integer, default=5)
    defense = db.Column(db.Integer, default=5)

    level = db.Column(db.Integer, default=1)

    gold_reward = db.Column(db.Integer, default=0)

class ArmorModel(db.Model):
    __tablename__ = "armor"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    defense_boost = db.Column(db.Integer, default=0)

class ArmorInventory(db.Model):
    __tablename__ = "armor_inventory"

    id = db.Column(db.Integer, primary_key=True)

    player_id = db.Column(
        db.Integer,
        db.ForeignKey("rpg_player.id"),
        nullable=False
    )

    armor_id = db.Column(
        db.Integer,
        db.ForeignKey("armor.id"),
        nullable=False
    ) 

    equipped = db.Column(
        db.Boolean,
        default=False
    )

    armor = db.relationship(
        "ArmorModel"
    )
class WeaponModel(db.Model):
    __tablename__ = "weapon"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    attack_boost = db.Column(db.Integer, default=0)

class WeaponInventory(db.Model):
    __tablename__ = "weapon_inventory"

    id = db.Column(db.Integer, primary_key=True)

    player_id = db.Column(
        db.Integer,
        db.ForeignKey("rpg_player.id"),
        nullable=False
    )

    weapon_id = db.Column(
        db.Integer,
        db.ForeignKey("weapon.id"),
        nullable=False
    )

    equipped = db.Column(
        db.Boolean,
        default=False
    )

    weapon = db.relationship(
        "WeaponModel"
    )


class GameMasterCampaign(db.Model):
    __tablename__ = "game_master_campaigns"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False, default="New Adventure")
    story_premise = db.Column(db.Text, nullable=True)
    current_chapter = db.Column(db.Integer, nullable=False, default=1)
    summary = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC))
    updated_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC))


class GameMasterWorldState(db.Model):
    """Stores the persistent world state for one campaign."""
    __tablename__ = "game_master_world_states"

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(
        db.Integer,
        db.ForeignKey("game_master_campaigns.id"),
        nullable=False,
        unique=True,
        index=True
    )
    current_location_id = db.Column(
        db.Integer,
        db.ForeignKey("game_master_locations.id"),
        nullable=True
    )
    world_summary = db.Column(db.Text, nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC)
    )


class GameMasterLocation(db.Model):
    """A persistent location belonging to a campaign."""
    __tablename__ = "game_master_locations"
    __table_args__ = (
        UniqueConstraint("campaign_id", "name", name="uq_campaign_location_name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(
        db.Integer,
        db.ForeignKey("game_master_campaigns.id"),
        nullable=False,
        index=True
    )
    chapter_number = db.Column(db.Integer, nullable=False, default=1)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    location_type = db.Column(db.String(40), nullable=False, default="region")
    status = db.Column(db.String(20), nullable=False, default="locked")
    is_safe_hub = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC)
    )


class GameMasterEncounter(db.Model):
    """
    A persistent, campaign-specific character or combat encounter.

    EnemyModel remains the reusable enemy archetype/template. This model is
    the actual instance placed in a campaign chapter and location.
    """
    __tablename__ = "game_master_encounters"
    __table_args__ = (
        UniqueConstraint(
            "campaign_id",
            "chapter_number",
            "encounter_key",
            name="uq_campaign_chapter_encounter_key"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(
        db.Integer,
        db.ForeignKey("game_master_campaigns.id"),
        nullable=False,
        index=True
    )
    location_id = db.Column(
        db.Integer,
        db.ForeignKey("game_master_locations.id"),
        nullable=True,
        index=True
    )
    chapter_number = db.Column(db.Integer, nullable=False, index=True)
    encounter_key = db.Column(db.String(100), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    encounter_type = db.Column(
        db.String(20),
        nullable=False,
        index=True
    )  # npc, enemy, miniboss, boss
    npc_disposition = db.Column(
        db.String(20),
        nullable=True
    )  # friendly, hostile, neutral; used for NPCs
    sprite_emoji = db.Column(db.String(32), nullable=False, default="❔")
    description = db.Column(db.Text, nullable=False, default="")
    dialogue = db.Column(db.Text, nullable=True)
    interaction_data = db.Column(db.Text, nullable=True)

    # Optional reusable enemy archetype. Campaign encounter stats below are
    # snapshots so later template edits do not unexpectedly alter this fight.
    enemy_template_id = db.Column(
        db.Integer,
        db.ForeignKey("enemy_types.id"),
        nullable=True
    )
    level = db.Column(db.Integer, nullable=False, default=1)
    max_health = db.Column(db.Integer, nullable=False, default=100)
    attack_power = db.Column(db.Integer, nullable=False, default=5)
    defense = db.Column(db.Integer, nullable=False, default=5)

    status = db.Column(
        db.String(20),
        nullable=False,
        default="available",
        index=True
    )  # locked, available, defeated
    is_combatant = db.Column(db.Boolean, nullable=False, default=True)
    is_repeatable = db.Column(db.Boolean, nullable=False, default=False)
    respawn_after_seconds = db.Column(db.Integer, nullable=True)
    defeated_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC)
    )

    campaign = db.relationship("GameMasterCampaign")
    location = db.relationship("GameMasterLocation")
    enemy_template = db.relationship("EnemyModel")


class GameMasterEncounterDrop(db.Model):
    """Configured possible rewards for a persistent campaign encounter."""
    __tablename__ = "game_master_encounter_drops"

    id = db.Column(db.Integer, primary_key=True)
    encounter_id = db.Column(
        db.Integer,
        db.ForeignKey("game_master_encounters.id"),
        nullable=False,
        index=True
    )
    drop_type = db.Column(
        db.String(20),
        nullable=False
    )  # gold, weapon, armor
    weapon_id = db.Column(
        db.Integer,
        db.ForeignKey("weapon.id"),
        nullable=True
    )
    armor_id = db.Column(
        db.Integer,
        db.ForeignKey("armor.id"),
        nullable=True
    )
    drop_chance = db.Column(db.Float, nullable=False, default=1.0)
    min_quantity = db.Column(db.Integer, nullable=False, default=1)
    max_quantity = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC)
    )

    encounter = db.relationship(
        "GameMasterEncounter",
        backref=db.backref("drop_table", lazy=True, cascade="all, delete-orphan")
    )
    weapon = db.relationship("WeaponModel")
    armor = db.relationship("ArmorModel")


class RPGBattle(db.Model):
    """Database-backed battle state shared by the core RPG and campaign encounters."""
    __tablename__ = "rpg_battles"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey("game_master_campaigns.id"), nullable=True, index=True)
    encounter_id = db.Column(db.Integer, db.ForeignKey("game_master_encounters.id"), nullable=True, index=True)
    enemy_template_id = db.Column(db.Integer, db.ForeignKey("enemy_types.id"), nullable=True)

    enemy_name = db.Column(db.String(150), nullable=False)
    enemy_sprite = db.Column(db.String(32), nullable=False, default="👹")
    enemy_level = db.Column(db.Integer, nullable=False, default=1)
    enemy_max_health = db.Column(db.Integer, nullable=False)
    enemy_attack_power = db.Column(db.Integer, nullable=False)
    enemy_defense = db.Column(db.Integer, nullable=False)
    enemy_gold_reward = db.Column(db.Integer, nullable=False, default=0)

    player_hp = db.Column(db.Integer, nullable=False)
    enemy_hp = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    next_attacker = db.Column(db.String(20), nullable=False, default="player")
    result_viewed = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC))
    finished_at = db.Column(db.DateTime, nullable=True)

    encounter = db.relationship("GameMasterEncounter")


class GameMasterCampaignQuest(db.Model):
    """Links an ordinary productivity quest to the campaign that created it."""
    __tablename__ = "game_master_campaign_quests"

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(
        db.Integer,
        db.ForeignKey("game_master_campaigns.id"),
        nullable=False,
        index=True
    )
    quest_id = db.Column(
        db.Integer,
        db.ForeignKey("quests.id"),
        nullable=False,
        unique=True,
        index=True
    )
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC)
    )


class GameMasterChapter(db.Model):
    """Stores one generated story transition for each unlocked campaign chapter."""
    __tablename__ = "game_master_chapters"
    __table_args__ = (
        UniqueConstraint("campaign_id", "chapter_number", name="uq_campaign_chapter"),
    )

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(
        db.Integer,
        db.ForeignKey("game_master_campaigns.id"),
        nullable=False,
        index=True
    )
    chapter_number = db.Column(db.Integer, nullable=False)
    narrative = db.Column(db.Text, nullable=False)
    story_summary = db.Column(db.Text, nullable=False)
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC)
    )


class GameMasterChapterObjective(db.Model):
    """Tracks one required real-world or RPG objective within a campaign chapter."""
    __tablename__ = "game_master_chapter_objectives"
    __table_args__ = (
        UniqueConstraint(
            "campaign_id",
            "chapter_number",
            "objective_key",
            name="uq_campaign_chapter_objective_key"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    campaign_id = db.Column(
        db.Integer,
        db.ForeignKey("game_master_campaigns.id"),
        nullable=False,
        index=True
    )
    chapter_number = db.Column(db.Integer, nullable=False, index=True)
    objective_key = db.Column(db.String(100), nullable=False)
    objective_type = db.Column(
        db.String(20),
        nullable=False
    )  # "real_world" or "rpg"
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text, nullable=False)
    required_count = db.Column(db.Integer, nullable=False, default=1)
    completed_count = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="active")
    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC)
    )
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC)
    )


class GameMasterObjectiveQuest(db.Model):
    """Links a real-world quest to the chapter objective it is intended to satisfy."""
    __tablename__ = "game_master_objective_quests"
    __table_args__ = (
        UniqueConstraint("objective_id", "quest_id", name="uq_objective_quest_link"),
    )

    id = db.Column(db.Integer, primary_key=True)
    objective_id = db.Column(db.Integer, db.ForeignKey("game_master_chapter_objectives.id"), nullable=False, index=True)
    quest_id = db.Column(db.Integer, db.ForeignKey("quests.id"), nullable=False, unique=True, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC))


class GameMasterMessage(db.Model):
    __tablename__ = "game_master_messages"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    campaign_id = db.Column(db.Integer, db.ForeignKey("game_master_campaigns.id"), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=lambda: datetime.now(UTC))


def try_advance_campaign_chapter(campaign, reported=False):
    """Advance only after an explicit player report and verified objectives."""
    if not reported:
        return False

    objectives = GameMasterChapterObjective.query.filter_by(
        campaign_id=campaign.id,
        chapter_number=campaign.current_chapter
    ).all()

    if not objectives:
        return False

    # A chapter must contain both progression tracks. This prevents a legacy
    # campaign with only a real-world objective from advancing prematurely.
    objective_types = {objective.objective_type for objective in objectives}
    if not {"real_world", "rpg"}.issubset(objective_types):
        return False

    all_complete = True

    for objective in objectives:
        completed_count = objective.completed_count

        if objective.objective_type == "real_world":
            completed_count = (
                db.session.query(func.count(func.distinct(GameMasterObjectiveQuest.quest_id)))
                .join(
                    QuestCompletion,
                    QuestCompletion.quest_id == GameMasterObjectiveQuest.quest_id
                )
                .filter(
                    GameMasterObjectiveQuest.objective_id == objective.id,
                    GameMasterObjectiveQuest.user_id == campaign.user_id,
                    QuestCompletion.user_id == campaign.user_id
                )
                .scalar()
            ) or 0

        if completed_count < objective.required_count:
            all_complete = False
            break

    if not all_complete:
        return False

    campaign.current_chapter += 1
    campaign.updated_at = datetime.now(UTC)
    return True


# ======================
# ROUTES
# ======================
@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))
@app.route("/")
def homepage():
    return render_template("home.html")


@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()

    if form.validate_on_submit():
        result = db.session.execute(db.select(User).where(User.email == form.email.data))
        user = result.scalar()
        if user:
            # User already exists
            flash("You've already signed up with that email, log in instead!")
            return redirect(url_for('login'))
        
        existing_user = User.query.filter_by(username=form.username.data).first()

        if existing_user:
            flash("Username already exists! Please choose another.")
            return redirect(url_for('register'))
        
        new_user = User(
            username=form.username.data,
            email=form.email.data,
            password_hash=generate_password_hash(form.password.data)
        )
        

        db.session.add(new_user)
        db.session.flush()

        new_player = RPG_Player(
            player_id=new_user.id,
            level=1,
            health=100,
            max_health=100,
            attack_power=15,
            defense=15,
            gold=0
        )
        
        db.session.add(new_player)
        db.session.commit()

        flash("Account created successfully!", "success")
        return redirect(url_for('login'))

    return render_template('register.html', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()

    if form.validate_on_submit():

        login_input = form.email.data
        password = form.password.data

        result = db.session.execute(
            db.select(User).where(
                (User.email == login_input) |
                (User.username == login_input)
            )
        )

        user = result.scalar()

        if not user:
            flash("Account does not exist. Please try again.")
            return redirect(url_for('login'))

        elif not check_password_hash(user.password_hash, password):
            flash("Password incorrect. Please try again.")
            return redirect(url_for('login'))

        else:
            login_user(user)
            return redirect(url_for('dashboard'))

    return render_template('login.html', form=form)

@app.route('/quest', methods=['GET', 'POST'])
@login_required
def quest():
    form = QuestForm()

    if form.validate_on_submit():
        repeatable = form.repeatable.data

        reset_rules = {
            "Daily": timedelta(days=1),
            "Weekly": timedelta(weeks=1),
            "Monthly": relativedelta(months=1),
        }

        rule = reset_rules.get(repeatable)
        next_reset = date.today() + rule if rule else None

        new_quest = Quest(
            user_id=current_user.id,
            task_title=form.task_title.data,
            task_description=form.task_description.data,
            due_date=form.due_date.data,
            difficulty=form.difficulty.data,
            repeatable=repeatable,
            category=form.category.data,
            is_completed=False,
            next_reset=next_reset,
            created_at=datetime.now(UTC),
            status="Active"
        )

        db.session.add(new_quest)
        db.session.commit()

        flash("Quest created successfully!", "success")
        return redirect(url_for('dashboard'))

    return render_template('quest.html', form=form)

@app.route('/complete_quest', methods=['POST'])
@login_required
def complete_quest():
    data = request.get_json(silent=True) or {}

    try:
        quest_id = int(data.get("id"))
    except (TypeError, ValueError):
        return jsonify({"success": False, "message": "Invalid quest."}), 400

    quest = Quest.query.get(quest_id)

    if quest is None:
        return jsonify({"success": False, "message": "Quest not found."}), 404

    # Verify ownership before changing any quest or player data.
    if quest.user_id != current_user.id:
        return jsonify({"success": False}), 403

    if quest.is_completed:
        return jsonify({
            "success": False,
            "message": "This quest has already been completed."
        }), 409

    xp_rewards = {
        "Easy": 10,
        "Medium": 20,
        "Hard": 30
    }
    xp_earned = xp_rewards.get(quest.difficulty, 0)
    current_user.user_xp += xp_earned

    completion = QuestCompletion(
        user_id=current_user.id,
        quest_id=quest.id,
        completed_at=date.today(),
        difficulty=quest.difficulty,
        category=quest.category,
        xp_earned=xp_earned
    )
    db.session.add(completion)
    quest.is_completed = True
    quest.status = "Completed"

    campaign_progress = None
    campaign_link = GameMasterCampaignQuest.query.filter_by(
        quest_id=quest.id,
        user_id=current_user.id
    ).first()

    if campaign_link:
        campaign = GameMasterCampaign.query.filter_by(
            id=campaign_link.campaign_id,
            user_id=current_user.id,
            is_active=True
        ).first()

        if campaign:
            # Count distinct completed quests linked to the current chapter's
            # real-world objective. Completing these quests never bypasses the
            # separate RPG objective.
            real_world_objective = GameMasterChapterObjective.query.filter_by(
                campaign_id=campaign.id,
                chapter_number=campaign.current_chapter,
                objective_key="complete_campaign_quests",
                objective_type="real_world"
            ).first()

            completed_real_world_quests = 0
            if real_world_objective is not None:
                completed_real_world_quests = (
                    db.session.query(func.count(func.distinct(GameMasterObjectiveQuest.quest_id)))
                    .join(
                        QuestCompletion,
                        QuestCompletion.quest_id == GameMasterObjectiveQuest.quest_id
                    )
                    .filter(
                        GameMasterObjectiveQuest.objective_id == real_world_objective.id,
                        GameMasterObjectiveQuest.user_id == current_user.id,
                        QuestCompletion.user_id == current_user.id
                    )
                    .scalar()
                ) or 0

            chapter_advanced = try_advance_campaign_chapter(campaign)
            campaign_progress = {
                "campaign_id": campaign.id,
                "current_chapter": campaign.current_chapter,
                "completed_real_world_quests": completed_real_world_quests,
                "real_world_quests_required": (
                    real_world_objective.required_count
                    if real_world_objective is not None else 0
                ),
                "chapter_advanced": chapter_advanced,
                "message": (
                    "Both progression tracks are required. Once every accepted quest "
                    "and required encounter is complete, report the area to the Game Master to continue."
                )
            }

    db.session.commit()

    return jsonify({
        "success": True,
        "xp": current_user.user_xp,
        "campaign_progress": campaign_progress
    })

@app.route('/fail_quest', methods=['POST'])
@login_required
def fail_quest():
    data = request.get_json()
    quest_id = data["id"]

    quest = Quest.query.get(quest_id)

    if quest.user_id != current_user.id:
        return jsonify({"success": False}), 403

    if date.today() > quest.due_date:
        
        fail_record = QuestFails(
            user_id=current_user.id,
            quest_id=quest.id,
            failed_at=date.today(),
            difficulty=quest.difficulty,
            category=quest.category
        )
        db.session.add(fail_record)
        quest.is_completed = False
        quest.status = "Failed"
        db.session.commit()

        return jsonify({"success": False, "message": "Quest is past due date"}), 400
@app.route("/category_data")
@login_required
def category_data():

    categories = ["Fitness", "Learning", "Reviewing", "Reading", "Other"]

    values = [
        current_user.quest_completions.filter_by(category=category).count()
        for category in categories
    ]

    return jsonify({
        "labels": categories,
        "values": values
    })

@app.route("/difficulty_data")
@login_required
def difficulty_data():

    difficulties = ["Easy", "Medium", "Hard"]

    values = [
        current_user.quest_completions.filter_by(difficulty=difficulty).count()
        for difficulty in difficulties
    ]

    return jsonify({
        "labels": difficulties,
        "values": values
    })

@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    player = RPG_Player.query.filter_by(player_id=current_user.id).first()

    if player is None:
        player = RPG_Player(
            player_id=current_user.id,
            level=1,
            experience=0,
            health=100,
            max_health=100,
            attack_power=15,
            defense=15,
            gold=0
        )

        db.session.add(player)
        db.session.commit()

    xp = current_user.user_xp
    level = player.level

    quests = Quest.query.filter_by(user_id=current_user.id, is_completed=False).all()
    
    if xp >= 100:
        level += 1
        xp -= 100
        player.level = level
        current_user.user_xp = xp
        db.session.commit()

    RESET_RULES = {
    "Daily": timedelta(days=1),
    "Weekly": timedelta(weeks=1),
    "Monthly": relativedelta(months=1),
    }

    today = date.today()

    # Fetch all quests, including completed ones
    all_quests = Quest.query.filter_by(
        user_id=current_user.id
    ).all()

    for quest in all_quests:
        rule = RESET_RULES.get(quest.repeatable)

        # Ignore quests that do not repeat
        if not rule:
            continue

        # Initialize the next reset date if missing
        if quest.next_reset is None:
            quest.next_reset = today + rule
            continue

        # Reset overdue repeating quests
        if today >= quest.next_reset:
            quest.is_completed = False

            # Advance until the next reset is in the future
            while quest.next_reset <= today:
                quest.next_reset = quest.next_reset + rule

    db.session.commit()

    # Only display quests that are currently incomplete
    quests = Quest.query.filter_by(
        user_id=current_user.id,
        is_completed=False
    ).all()
    gold = current_user.gold
    return render_template('dashboard.html', quests=quests, xp=xp, level=level)



@app.route("/productivity_data")
@login_required
def productivity_data():

    data = (
        db.session.query(
            func.date(QuestCompletion.completed_at),
            func.sum(QuestCompletion.xp_earned)
        )
        .filter(
            QuestCompletion.user_id == current_user.id,
            QuestCompletion.completed_at >= date.today() - timedelta(days=6)
        )
        .group_by(func.date(QuestCompletion.completed_at))
        .all()
    )

    # Convert database results into a dictionary
    xp_by_date = {
        str(completion_date): int(xp or 0)
        for completion_date, xp in data
    }

    dates = []
    total_xp = []

    # Include every date from the past 7 days, including today
    for i in range(6, -1, -1):
        current_date = date.today() - timedelta(days=i)
        date_string = current_date.isoformat()

        dates.append(date_string)
        total_xp.append(xp_by_date.get(date_string, 0))

    return jsonify({
        "dates": dates,
        "xp": total_xp
    })

@app.route('/rpg', methods=['POST', 'GET'])
@login_required
def rpg():
    player = RPG_Player.query.filter_by(player_id=current_user.id).first()
    if player is None:
        return "RPG player not found", 404

    # The campaign is presented as part of the existing RPG, not as a separate game.
    campaign = GameMasterCampaign.query.filter_by(
        user_id=current_user.id,
        is_active=True
    ).order_by(GameMasterCampaign.updated_at.desc()).first()

    campaign_location = None
    if campaign:
        world_state = GameMasterWorldState.query.filter_by(
            campaign_id=campaign.id
        ).first()
        if world_state and world_state.current_location_id:
            campaign_location = db.session.get(
                GameMasterLocation, world_state.current_location_id
            )

    active_battle = RPGBattle.query.filter_by(
        user_id=current_user.id,
        status="active"
    ).order_by(RPGBattle.id.desc()).first()

    # Restore the last adventure position after returning from a battle.
    saved_position = session.get("rpg_world_position", {})
    spawn_x = None
    if (
        campaign and campaign_location and isinstance(saved_position, dict)
        and saved_position.get("campaign_id") == campaign.id
        and saved_position.get("location_id") == campaign_location.id
    ):
        try:
            spawn_x = max(100, min(4300, int(saved_position.get("x", 230))))
        except (TypeError, ValueError):
            spawn_x = None

    return render_template(
        "rpg_world.html",
        player=player,
        campaign=campaign,
        campaign_location=campaign_location,
        active_battle=active_battle,
        spawn_x=spawn_x
    )

@app.route("/rpg/heal")
@login_required
def rpg_heal():

    player = RPG_Player.query.filter_by(
        player_id=current_user.id
    ).first()

    if player is None:
        return "RPG player not found", 404

    return render_template(
        "heal.html",
        player=player
    )

@app.route("/rpg/heal/restore", methods=["POST"])
@login_required
def restore_health():

    game = Game()

    player = RPG_Player.query.filter_by(
        player_id=current_user.id
    ).first()

    if player is None:
        return "RPG player not found", 404

    game.heal(player)

    db.session.commit()

    return redirect(url_for("rpg_heal"))

def build_battle_hero(player):
    hero = Hero(
        name=current_user.username,
        health=player.health,
        max_health=player.max_health,
        attack_power=player.attack_power,
        defense=player.defense,
        level=player.level,
        xp=current_user.user_xp,
        gold=player.gold
    )

    equipped_armor = ArmorInventory.query.filter_by(
        player_id=player.id,
        equipped=True
    ).first()

    if equipped_armor:
        hero.equipped_armor = Armor.from_database(
            equipped_armor.armor
        )

    equipped_weapon = WeaponInventory.query.filter_by(
        player_id=player.id,
        equipped=True
    ).first()

    if equipped_weapon:
        hero.equipped_weapon = Weapon.from_database(
            equipped_weapon.weapon
        )

    return hero

@app.route("/rpg/battle", methods=["POST"])
@login_required
def rpg_battle():
    player = RPG_Player.query.filter_by(player_id=current_user.id).first()
    if player is None:
        return "RPG player not found", 404

    active_battle = RPGBattle.query.filter_by(
        user_id=current_user.id, status="active"
    ).order_by(RPGBattle.id.desc()).first()
    if active_battle:
        return redirect(url_for("rpg_battle_page"))

    hero = build_battle_hero(player)
    player.defense = hero.calculate_defense()
    player.attack_power = hero.calculate_attack_power()
    hero.defense = player.defense
    hero.attack_power = player.attack_power

    encounter_id = request.form.get("encounter_id") or request.args.get("encounter_id")
    campaign_id = None
    encounter = None

    if encounter_id:
        try:
            encounter_id = int(encounter_id)
        except (TypeError, ValueError):
            return "Invalid campaign encounter.", 400

        encounter = GameMasterEncounter.query.join(
            GameMasterCampaign,
            GameMasterEncounter.campaign_id == GameMasterCampaign.id
        ).filter(
            GameMasterEncounter.id == encounter_id,
            GameMasterCampaign.user_id == current_user.id,
            GameMasterCampaign.is_active.is_(True)
        ).first()

        if encounter is None:
            return "Campaign encounter not found.", 404
        if encounter.status != "available" and not (
            encounter.status == "defeated" and encounter.is_repeatable
        ):
            return "This encounter is not currently available.", 409
        if not encounter.is_combatant:
            return "This NPC is not a combat encounter.", 400

        campaign_id = encounter.campaign_id

        # Preserve the player's exact position and this encounter's location.
        # The location is checked again when the RPG world is rendered.
        try:
            world_x = int(request.form.get("world_x", 230))
        except (TypeError, ValueError):
            world_x = 230
        session["rpg_world_position"] = {
            "campaign_id": encounter.campaign_id,
            "location_id": encounter.location_id,
            "x": max(100, min(4300, world_x))
        }

        template = db.session.get(EnemyModel, encounter.enemy_template_id) if encounter.enemy_template_id else None
        enemy_name = encounter.name
        enemy_sprite = encounter.sprite_emoji or "👹"
        enemy_level = encounter.level
        enemy_max_health = encounter.max_health
        enemy_attack_power = encounter.attack_power
        enemy_defense = encounter.defense
        enemy_gold_reward = template.gold_reward if template else 0
    else:
        enemy_dict = {
            1: ["Slime", "Rat"], 2: ["Goblin", "Wolf"],
            3: ["Zombie", "Skeleton"], 4: ["Orc", "Bandit"],
            6: ["Ogre", "Dark Knight"], 7: ["Troll", "Demon"], 8: ["Dragon"]
        }
        player_level = player.level
        if player_level > 8:
            enemy_names = ["Dragon"]
        else:
            available_levels = [level for level in enemy_dict if level <= player_level]
            enemy_names = enemy_dict[max(available_levels)]
        enemy_data = EnemyModel.query.filter_by(name=random.choice(enemy_names)).first()
        if enemy_data is None:
            return "No enemies found", 404
        enemy_name = enemy_data.name
        enemy_sprite = "👹"
        enemy_level = enemy_data.level
        enemy_max_health = enemy_data.max_health
        enemy_attack_power = enemy_data.attack_power
        enemy_defense = enemy_data.defense
        enemy_gold_reward = enemy_data.gold_reward
        template = enemy_data

        # Also preserve position for manually started random battles.
        active_campaign = GameMasterCampaign.query.filter_by(
            user_id=current_user.id, is_active=True
        ).order_by(GameMasterCampaign.updated_at.desc()).first()
        if active_campaign:
            world_state = GameMasterWorldState.query.filter_by(
                campaign_id=active_campaign.id
            ).first()
            if world_state and world_state.current_location_id:
                try:
                    world_x = int(request.form.get("world_x", 230))
                except (TypeError, ValueError):
                    world_x = 230
                session["rpg_world_position"] = {
                    "campaign_id": active_campaign.id,
                    "location_id": world_state.current_location_id,
                    "x": max(100, min(4300, world_x))
                }

    battle_record = RPGBattle(
        user_id=current_user.id,
        campaign_id=campaign_id,
        encounter_id=encounter.id if encounter else None,
        enemy_template_id=template.id if template else None,
        enemy_name=enemy_name,
        enemy_sprite=enemy_sprite,
        enemy_level=enemy_level,
        enemy_max_health=enemy_max_health,
        enemy_attack_power=enemy_attack_power,
        enemy_defense=enemy_defense,
        enemy_gold_reward=enemy_gold_reward,
        player_hp=hero.health,
        enemy_hp=enemy_max_health,
        status="active",
        next_attacker="player"
    )
    db.session.add(battle_record)
    db.session.commit()
    return redirect(url_for("rpg_battle_page"))


@app.route("/rpg/battle", methods=["GET"])
@login_required
def rpg_battle_page():
    battle_record = RPGBattle.query.filter_by(
        user_id=current_user.id, status="active"
    ).order_by(RPGBattle.id.desc()).first()
    if battle_record is None:
        return redirect(url_for("rpg"))

    player = RPG_Player.query.filter_by(player_id=current_user.id).first()
    if player is None:
        return "RPG player not found", 404

    hero = build_battle_hero(player)
    enemy = Enemy(
        name=battle_record.enemy_name,
        health=battle_record.enemy_hp,
        max_health=battle_record.enemy_max_health,
        attack_power=battle_record.enemy_attack_power,
        defense=battle_record.enemy_defense,
        level=battle_record.enemy_level,
        gold_reward=battle_record.enemy_gold_reward
    )
    return render_template(
        "battle.html",
        player=player,
        enemy=enemy,
        enemy_sprite=battle_record.enemy_sprite,
        battle_record=battle_record
    )


def award_campaign_encounter_rewards(encounter, player):
    """Award configured campaign loot through the existing RPG gold and inventory tables."""
    import random

    drops = GameMasterEncounterDrop.query.filter_by(encounter_id=encounter.id).all()
    if not drops:
        # Backfill encounters created before loot tables were introduced.
        scale = max(1, encounter.level or 1)
        if encounter.encounter_type == "miniboss":
            scale *= 2
        elif encounter.encounter_type == "boss":
            scale *= 4
        drops.append(GameMasterEncounterDrop(
            encounter_id=encounter.id,
            drop_type="gold",
            drop_chance=1.0,
            min_quantity=10 * scale,
            max_quantity=20 * scale
        ))
        weapons = WeaponModel.query.order_by(WeaponModel.id.asc()).all()
        armors = ArmorModel.query.order_by(ArmorModel.id.asc()).all()
        if weapons and encounter.encounter_type in {"enemy", "miniboss", "boss"}:
            drops.append(GameMasterEncounterDrop(
                encounter_id=encounter.id,
                drop_type="weapon",
                weapon_id=random.choice(weapons).id,
                drop_chance=0.15 if encounter.encounter_type == "enemy" else 0.35,
                min_quantity=1,
                max_quantity=1
            ))
        if armors and encounter.encounter_type in {"enemy", "miniboss", "boss"}:
            drops.append(GameMasterEncounterDrop(
                encounter_id=encounter.id,
                drop_type="armor",
                armor_id=random.choice(armors).id,
                drop_chance=0.15 if encounter.encounter_type == "enemy" else 0.35,
                min_quantity=1,
                max_quantity=1
            ))
        db.session.add_all(drops)
        # Apply SQLAlchemy column defaults before reading newly-created rows.
        db.session.flush()

    awarded = []

    # Every campaign combat encounter grants a small base gold reward, even if
    # no optional drop table exists yet.
    gold_awarded = 0
    for drop in drops:
        drop_chance = drop.drop_chance if drop.drop_chance is not None else 1.0
        if random.random() > max(0.0, min(1.0, drop_chance)):
            continue

        min_quantity = drop.min_quantity if drop.min_quantity is not None else 1
        max_quantity = drop.max_quantity if drop.max_quantity is not None else min_quantity
        min_quantity = max(0, min_quantity)
        max_quantity = max(min_quantity, max_quantity)
        quantity = random.randint(min_quantity, max_quantity)

        if drop.drop_type == "gold":
            gold_awarded += quantity
        elif drop.drop_type == "weapon" and drop.weapon_id:
            db.session.add(WeaponInventory(player_id=player.id, weapon_id=drop.weapon_id, equipped=False))
            if drop.weapon:
                awarded.append({"type": "weapon", "name": drop.weapon.name})
        elif drop.drop_type == "armor" and drop.armor_id:
            db.session.add(ArmorInventory(player_id=player.id, armor_id=drop.armor_id, equipped=False))
            if drop.armor:
                awarded.append({"type": "armor", "name": drop.armor.name})

    if not any(drop.drop_type == "gold" for drop in drops):
        gold_awarded = random.randint(10, 20) * max(1, encounter.level or 1)
    player.gold += gold_awarded
    awarded.insert(0, {"type": "gold", "amount": gold_awarded})
    return awarded


def refresh_campaign_encounter_progress(campaign):
    """Update the chapter's RPG objective and unlock staged encounters."""
    encounters = GameMasterEncounter.query.filter_by(
        campaign_id=campaign.id,
        chapter_number=campaign.current_chapter
    ).all()
    combatants = [e for e in encounters if e.is_combatant]

    if not combatants:
        return

    regular = [
        e for e in combatants
        if e.encounter_type == "enemy"
        or (e.encounter_type == "npc" and e.npc_disposition == "hostile")
    ]
    minibosses = [e for e in combatants if e.encounter_type == "miniboss"]

    regular_cleared = all(e.status == "defeated" for e in regular) if regular else True
    if regular_cleared:
        for encounter in minibosses:
            if encounter.status == "locked":
                encounter.status = "available"

    minibosses_cleared = all(e.status == "defeated" for e in minibosses) if minibosses else True
    if regular_cleared and minibosses_cleared:
        for encounter in combatants:
            if encounter.encounter_type == "boss" and encounter.status == "locked":
                encounter.status = "available"

    objective = GameMasterChapterObjective.query.filter_by(
        campaign_id=campaign.id,
        chapter_number=campaign.current_chapter,
        objective_type="rpg"
    ).first()
    if objective:
        objective.required_count = len(combatants)
        objective.completed_count = sum(1 for e in combatants if e.status == "defeated")
        objective.status = "completed" if objective.completed_count >= objective.required_count else "active"


@app.route("/rpg/battle/turn", methods=["POST"])
@login_required
def rpg_battle_turn():
    state = RPGBattle.query.filter_by(
        user_id=current_user.id, status="active"
    ).order_by(RPGBattle.id.desc()).first()
    if state is None:
        return jsonify({"error": "No active battle found."}), 400

    player = RPG_Player.query.filter_by(player_id=current_user.id).first()
    if player is None:
        return jsonify({"error": "RPG player not found."}), 404

    hero = build_battle_hero(player)
    enemy = Enemy(
        name=state.enemy_name,
        health=state.enemy_hp,
        max_health=state.enemy_max_health,
        attack_power=state.enemy_attack_power,
        defense=state.enemy_defense,
        level=state.enemy_level,
        gold_reward=state.enemy_gold_reward
    )
    hero.health = state.player_hp
    attacker = state.next_attacker

    if attacker == "player":
        damage = battle_turn(hero, enemy, "player")
        next_attacker = "enemy"
        message = f"You attacked {enemy.name} for {damage} damage!"
    else:
        damage = battle_turn(hero, enemy, "enemy")
        next_attacker = "player"
        message = f"{enemy.name} attacked you for {damage} damage!"

    state.player_hp = max(0, hero.health)
    state.enemy_hp = max(0, enemy.health)
    rewards = []

    if state.enemy_hp <= 0:
        state.status = "victory"
    elif state.player_hp <= 0:
        state.status = "defeat"
    else:
        state.next_attacker = next_attacker

    if state.status != "active":
        state.finished_at = datetime.now(UTC)
        player.health = state.player_hp
        player.attack_power = hero.attack_power
        player.defense = hero.defense
        player.level = hero.level
        current_user.user_xp = hero.xp

        if state.status == "victory":
            if state.encounter_id:
                encounter = db.session.get(GameMasterEncounter, state.encounter_id)
                if encounter and (
                    encounter.status == "available"
                    or (encounter.status == "defeated" and encounter.is_repeatable)
                ):
                    # Repeatable enemies and mini-bosses remain defeated for
                    # chapter progression, but can be challenged again.
                    if encounter.status == "available":
                        encounter.status = "defeated"
                        encounter.defeated_at = datetime.now(UTC)
                    rewards = award_campaign_encounter_rewards(encounter, player)
                    campaign = db.session.get(GameMasterCampaign, state.campaign_id)
                    if campaign and encounter.status == "defeated":
                        refresh_campaign_encounter_progress(campaign)
                        try_advance_campaign_chapter(campaign)
                else:
                    player.gold += state.enemy_gold_reward
                    rewards = [{"type": "gold", "amount": state.enemy_gold_reward}]
            else:
                player.gold += state.enemy_gold_reward
                rewards = [{"type": "gold", "amount": state.enemy_gold_reward}]
        else:
            player.gold = max(0, player.gold - state.enemy_gold_reward)

        current_user.gold = player.gold

    db.session.commit()
    return jsonify({
        "attacker": attacker,
        "damage": damage,
        "message": message,
        "player_hp": state.player_hp,
        "player_max_hp": hero.max_health,
        "enemy_hp": state.enemy_hp,
        "enemy_max_hp": state.enemy_max_health,
        "status": state.status,
        "rewards": rewards
    })


@app.route("/rpg/battle_result", methods=["GET"])
@login_required
def rpg_battle_result():
    final_state = RPGBattle.query.filter(
        RPGBattle.user_id == current_user.id,
        RPGBattle.status.in_(["victory", "defeat"]),
        RPGBattle.result_viewed.is_(False)
    ).order_by(RPGBattle.id.desc()).first()
    if final_state is None:
        return redirect(url_for("rpg"))

    player = RPG_Player.query.filter_by(player_id=current_user.id).first()
    if player is None:
        return "RPG player not found", 404

    enemy = Enemy(
        name=final_state.enemy_name,
        health=final_state.enemy_hp,
        max_health=final_state.enemy_max_health,
        attack_power=final_state.enemy_attack_power,
        defense=final_state.enemy_defense,
        level=final_state.enemy_level,
        gold_reward=final_state.enemy_gold_reward
    )
    result = "Victory!" if final_state.status == "victory" else "Defeat!"
    final_state.result_viewed = True
    db.session.commit()

    return render_template(
        "battle_result.html",
        player=player,
        enemy=enemy,
        result=result
    )


@app.route("/rpg/armor_inventory")
@login_required
def rpg_armor_inventory():

    player = RPG_Player.query.filter_by(
        player_id=current_user.id
    ).first()

    if player is None:
        return "RPG player not found", 404
    armor_inventory = ArmorInventory.query.filter_by(
        player_id=player.id
    ).all()

    return render_template(
        "armor_inventory.html",
        armor_inventory=armor_inventory,
        player=player
    )

@app.route("/rpg/armor_inventory/<int:inventory_id>")
@login_required
def armor_equip_page(inventory_id):

    player = RPG_Player.query.filter_by(
        player_id=current_user.id
    ).first()

    if player is None:
        return "RPG player not found", 404

    armor = ArmorInventory.query.filter_by(
        id=inventory_id,
        player_id=player.id
    ).first()

    if armor is None:
        return "Armor not found in inventory", 404

    return render_template(
        "armor_equip.html",
        player=player,
        armor=armor
    )

@app.route("/rpg/armor_inventory/equip", methods=["POST"])
@login_required
def equip_armor():

    inventory_id = request.form.get("inventory_id")

    player = RPG_Player.query.filter_by(
        player_id=current_user.id
    ).first()

    if player is None:
        return "RPG player not found", 404

    armor = ArmorInventory.query.filter_by(
        id=inventory_id,
        player_id=player.id
    ).first()

    if armor is None:
        return "Armor not found in inventory", 404

    # Unequip all armor
    ArmorInventory.query.filter_by(
        player_id=player.id
    ).update({
        "equipped": False
    })

    # Equip selected armor
    armor.equipped = True

    hero = Hero(
            name=current_user.username,
            health=player.health,
            max_health=player.max_health,
            attack_power=player.attack_power,
            defense=player.defense,
            level=player.level,
            xp=current_user.user_xp,
            gold=player.gold
        )
    equipped_armor = ArmorInventory.query.filter_by(
            player_id=player.id,
            equipped=True
        ).first()
    
    if equipped_armor:
        hero.equipped_armor = Armor.from_database(
            equipped_armor.armor
        )

    player.defense = hero.calculate_defense()  # Update hero's defense based on equipped armor
    db.session.commit()

    return redirect(url_for("rpg_armor_inventory")) #


@app.route("/rpg/weapon_inventory")
@login_required
def rpg_weapon_inventory():

    player = RPG_Player.query.filter_by(
        player_id=current_user.id
    ).first()

    if player is None:
        return "RPG player not found", 404
    weapon_inventory = WeaponInventory.query.filter_by(
        player_id=player.id
    ).all()

    return render_template(
        "weapon_inventory.html",
        weapon_inventory=weapon_inventory,
        player=player
    )

@app.route("/rpg/weapon_inventory/<int:inventory_id>")
@login_required
def weapon_equip_page(inventory_id):

    player = RPG_Player.query.filter_by(
        player_id=current_user.id
    ).first()

    if player is None:
        return "RPG player not found", 404

    weapon = WeaponInventory.query.filter_by(
        id=inventory_id,
        player_id=player.id
    ).first()

    if weapon is None:
        return "Weapon not found in inventory", 404

    return render_template(
        "weapon_equip.html",
        player=player,
        weapon=weapon
    )

@app.route("/rpg/weapon_inventory/equip", methods=["POST"])
@login_required
def equip_weapon():

    inventory_id = request.form.get("inventory_id")

    player = RPG_Player.query.filter_by(
        player_id=current_user.id
    ).first()

    if player is None:
        return "RPG player not found", 404

    weapon = WeaponInventory.query.filter_by(
        id=inventory_id,
        player_id=player.id
    ).first()

    if weapon is None:
        return "Weapon not found in inventory", 404

    # Unequip all weapons
    WeaponInventory.query.filter_by(
        player_id=player.id
    ).update({
        "equipped": False
    })

    # Equip selected weapon
    weapon.equipped = True

    hero = Hero(
            name=current_user.username,
            health=player.health,
            max_health=player.max_health,
            attack_power=player.attack_power,
            defense=player.defense,
            level=player.level,
            xp=current_user.user_xp,
            gold=player.gold
        )

    equipped_weapon = WeaponInventory.query.filter_by(
            player_id=player.id,
            equipped=True
        ).first()
    
    if equipped_weapon:
        hero.equipped_weapon = Weapon.from_database(
            equipped_weapon.weapon
        )
        
    player.attack_power = hero.calculate_attack_power()  # Update hero's attack power based on equipped weapon
    
    db.session.commit()

    return redirect(url_for("rpg_weapon_inventory"))

@app.route("/gear")
@login_required
def gear():
    player = RPG_Player.query.filter_by(
        player_id=current_user.id
    ).first()
    return render_template("gear.html", player=player)



@app.route("/genAIquests", methods=["GET", "POST"])
@login_required
def genAIquests():

    form = AIQuestForm()

    def generate_ai_quests(goal_description):

        url = "https://openrouter.ai/api/v1/chat/completions"

        headers = {
            "Authorization": f"Bearer {os.environ.get('OPENROUTER_API_KEY')}",
            "Content-Type": "application/json",
            "X-OpenRouter-Title": "Productivity RPG"
        }

        data = {
            "model": "openai/gpt-oss-20b",
            "messages": [
                {
                    "role": "system",
                    "content": """
                    You are an AI quest generator for a productivity RPG centered around users
                    accomplishing real-life goals.

                    The user will provide a goal they want to accomplish.

                    Generate actionable quests that help the user accomplish that goal.

                    Each quest MUST contain these fields:

                    - task_title: string
                    - task_description: string
                    - due_date: date in YYYY-MM-DD format
                    - difficulty: exactly one of "Easy", "Medium", "Hard"
                    - repeatable: exactly one of "None", "Daily", "Weekly", "Monthly"
                    - category: exactly one of "Fitness", "Learning", "Reviewing", "Reading", "Other"

                    Return ONLY valid JSON.
                    Do not use Markdown.
                    Do not include ```json.
                    Do not include explanations before or after the JSON.

                    Return the quests using this exact structure:

                    {
                        "quests": [
                            {
                                "task_title": "...",
                                "task_description": "...",
                                "due_date": "YYYY-MM-DD",
                                "difficulty": "Easy",
                                "repeatable": "None",
                                "category": "Learning"
                            }
                        ]
                    }
                    """
                },
                {
                    "role": "user",
                    "content": goal_description
                }
            ]
        }

        response = requests.post(
            url,
            headers=headers,
            json=data
        )

        response.raise_for_status()

        content = response.json()["choices"][0]["message"]["content"]

        return json.loads(content)

    if form.validate_on_submit():

        goal_description = form.goal_description.data

        result = generate_ai_quests(goal_description)

        for quest_data in result["quests"]:
            new_quest = Quest(
                task_title=quest_data["task_title"],
                task_description=quest_data["task_description"],
                due_date=datetime.strptime(
                    quest_data["due_date"],
                    "%Y-%m-%d"
                ),
                difficulty=quest_data["difficulty"],
                repeatable=quest_data["repeatable"],
                category=quest_data["category"],
                user_id=current_user.id
            )

            db.session.add(new_quest)

        db.session.commit()
        return redirect(url_for('dashboard'))

    return render_template(
        "genAIquests.html",
        form=form
    )


def analyze_productivity(user_id, days=7):

    start_date = date.today() - timedelta(days=days)

    # =========================================================
    # COMPLETED QUESTS PER DAY
    # =========================================================

    completion_data = (
        db.session.query(
            QuestCompletion.completed_at,
            func.count(QuestCompletion.id)
        )
        .filter(
            QuestCompletion.user_id == user_id,
            QuestCompletion.completed_at >= start_date
        )
        .group_by(QuestCompletion.completed_at)
        .order_by(QuestCompletion.completed_at)
        .all()
    )

    # =========================================================
    # TOTAL COMPLETED QUESTS
    # =========================================================

    completed_count = (
        db.session.query(func.count(QuestCompletion.id))
        .filter(
            QuestCompletion.user_id == user_id,
            QuestCompletion.completed_at >= start_date
        )
        .scalar()
    )

    # =========================================================
    # TOTAL FAILED QUESTS
    # =========================================================

    failed_count = (
        db.session.query(func.count(QuestFails.id))
        .filter(
            QuestFails.user_id == user_id,
            QuestFails.failed_at >= start_date
        )
        .scalar()
    )

    # =========================================================
    # FAILURE RATE
    # =========================================================

    failure_rate = failed_count / max(
        1,
        completed_count + failed_count
    )

    # =========================================================
    # AVERAGE DAILY COMPLETED QUESTS
    # =========================================================

    average_daily_quests = completed_count / days

    # =========================================================
    # XP PER DAY
    # =========================================================

    total_xp = (
        db.session.query(func.sum(QuestCompletion.xp_earned))
        .filter(
            QuestCompletion.user_id == user_id,
            QuestCompletion.completed_at >= start_date
        )
        .scalar()
        or 0
    )

    xp_per_day = total_xp / days

    # =========================================================
    # CATEGORY DISTRIBUTION
    # =========================================================

    category_distribution = (
        db.session.query(
            QuestCompletion.category,
            func.count(QuestCompletion.id)
        )
        .filter(
            QuestCompletion.user_id == user_id,
            QuestCompletion.completed_at >= start_date
        )
        .group_by(QuestCompletion.category)
        .all()
    )

    # =========================================================
    # ACTIVE QUESTS
    # =========================================================

    active_quests = (
        db.session.query(func.count(Quest.id))
        .filter(
            Quest.user_id == user_id,
            Quest.status == "Active"
        )
        .scalar()
    )

    # =========================================================
    # QUESTS CREATED
    # =========================================================

    quests_created = (
        db.session.query(func.count(Quest.id))
        .filter(
            Quest.user_id == user_id,
            Quest.created_at >= start_date
        )
        .scalar()
    )

    quests_created_per_day = quests_created / days

    # =========================================================
    # AVERAGE DIFFICULTY
    # =========================================================

    difficulty_counts = (
        db.session.query(
            Quest.difficulty,
            func.count(Quest.id)
        )
        .filter(
            Quest.user_id == user_id,
            Quest.created_at >= start_date
        )
        .group_by(Quest.difficulty)
        .all()
    )

    difficulty_values = {
        "Easy": 1,
        "Medium": 2,
        "Hard": 3
    }

    total_difficulty = 0
    total_difficulty_quests = 0

    for difficulty, count in difficulty_counts:
        value = difficulty_values.get(difficulty, 0)

        total_difficulty += value * count
        total_difficulty_quests += count

    average_difficulty = (
        total_difficulty / total_difficulty_quests
        if total_difficulty_quests > 0
        else 0
    )

    # =========================================================
    # OVERDUE QUESTS
    # =========================================================

    overdue_quests = (
        db.session.query(func.count(Quest.id))
        .filter(
            Quest.user_id == user_id,
            Quest.status == "Active",
            Quest.due_date < date.today()
        )
        .scalar()
    )

    # =========================================================
    # 7-DAY COMPLETION TREND
    # =========================================================

    first_half_start = start_date
    first_half_end = start_date + timedelta(days=3)

    second_half_start = start_date + timedelta(days=4)
    second_half_end = date.today()

    first_half_completed = (
        db.session.query(func.count(QuestCompletion.id))
        .filter(
            QuestCompletion.user_id == user_id,
            QuestCompletion.completed_at >= first_half_start,
            QuestCompletion.completed_at < first_half_end
        )
        .scalar()
    )

    second_half_completed = (
        db.session.query(func.count(QuestCompletion.id))
        .filter(
            QuestCompletion.user_id == user_id,
            QuestCompletion.completed_at >= second_half_start,
            QuestCompletion.completed_at <= second_half_end
        )
        .scalar()
    )

    if first_half_completed == 0:
        completion_trend = second_half_completed
    else:
        completion_trend = (
            second_half_completed - first_half_completed
        ) / first_half_completed

    # =========================================================
    # RETURN DATA
    # =========================================================

    trends = {
        "days_analyzed": days,

        "completed_quests": completed_count,
        "failed_quests": failed_count,
        "failure_rate": failure_rate,

        "average_daily_quests": average_daily_quests,

        "xp_per_day": xp_per_day,

        "category_distribution": category_distribution,

        "active_quests": active_quests,

        "quests_created": quests_created,
        "quests_created_per_day": quests_created_per_day,

        "average_difficulty": average_difficulty,

        "overdue_quests": overdue_quests,

        "completion_data": completion_data,
        "completion_trend": completion_trend
    }

    return trends

def generate_productivity_feedback(user_id):

    productivity_data = analyze_productivity(user_id)

    response = requests.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {app.config['OPENROUTER_API_KEY']}",
            "Content-Type": "application/json"
        },
        json={
            "model": "openai/gpt-sol-latest",
            "messages": [
                {
                    "role": "system",
                    "content": """
                    You are an AI productivity coach for a productivity RPG.

                    Analyze the user's productivity data and provide
                    practical, personalized feedback.

                    Look for:
                    - Excessive workload
                    - Increasing failure rates
                    - Too many active or overdue quests
                    - Changes in productivity
                    - Changes in XP earned
                    - Imbalances between categories
                    - Whether the user may benefit from reducing their workload
                    - Whether the user may benefit from taking a break
                    - Areas where the user could focus more

                    Do not diagnose medical conditions or claim that
                    the user is experiencing burnout.

                    Base your feedback only on the provided data.

                    Return your response as JSON:

                    {
                        "summary": "...",
                        "observations": [],
                        "recommendations": [],
                        "focus_areas": [],
                        "rest_recommendation": "..."
                    }
                    """
                },
                {
                    "role": "user",
                    "content": json.dumps(productivity_data, default=str)
                }
            ]
        }
    )

    result = response.json()

    # Extract the LLM's actual response
    feedback = result["choices"][0]["message"]["content"]

    return json.loads(feedback)

def productivity_analysis_job():

    global latest_productivity_feedback

    with app.app_context():

        users = User.query.all()

        for user in users:

            try:
                feedback = generate_productivity_feedback(user.id)

                latest_productivity_feedback[user.id] = feedback

                print(f"Updated productivity feedback for user {user.id}")

            except Exception as e:
                print(f"Error analyzing user {user.id}: {e}")

@app.route('/productivity_feedback')
@login_required
def productivity_feedback():

    feedback = latest_productivity_feedback.get(current_user.id)

    if feedback is None:
        return jsonify({
            "status": "not_ready",
            "message": "Productivity analysis has not been generated yet."
        })

    return jsonify(feedback)


@app.route("/game-master", methods=["GET"])
@login_required
def game_master_page():
    campaign = (
        GameMasterCampaign.query
        .filter_by(user_id=current_user.id, is_active=True)
        .order_by(GameMasterCampaign.updated_at.desc())
        .first()
    )

    messages = []
    if campaign:
        messages = (
            GameMasterMessage.query
            .filter_by(user_id=current_user.id, campaign_id=campaign.id)
            .order_by(GameMasterMessage.id.asc())
            .limit(40)
            .all()
        )

    return render_template(
        "game_master.html",
        campaign=campaign,
        messages=messages
    )


@app.route("/game-master/chat", methods=["POST"])
@login_required
def game_master_chat():
    data = request.get_json(silent=True) or {}
    user_message = data.get("message", "")

    if not isinstance(user_message, str) or not user_message.strip():
        return jsonify({"error": "Write a message before sending it."}), 400

    user_message = user_message.strip()
    if len(user_message) > 2000:
        return jsonify({"error": "Please keep messages under 2,000 characters."}), 400

    campaign_id = data.get("campaign_id")
    if campaign_id is not None:
        try:
            campaign_id = int(campaign_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid campaign."}), 400

        campaign = GameMasterCampaign.query.filter_by(
            id=campaign_id,
            user_id=current_user.id,
            is_active=True
        ).first()
        if campaign is None:
            return jsonify({"error": "Campaign not found."}), 404
    else:
        campaign = (
            GameMasterCampaign.query
            .filter_by(user_id=current_user.id, is_active=True)
            .order_by(GameMasterCampaign.updated_at.desc())
            .first()
        )

    is_new_campaign = campaign is None
    if is_new_campaign:
        campaign = GameMasterCampaign(
            user_id=current_user.id,
            title="Your First Adventure",
            current_chapter=1
        )

    player = RPG_Player.query.filter_by(player_id=current_user.id).first()
    if player is None:
        return jsonify({"error": "Your RPG character could not be found."}), 404

    active_quests = (
        Quest.query
        .filter_by(user_id=current_user.id, status="Active", is_completed=False)
        .order_by(Quest.due_date.asc())
        .limit(12)
        .all()
    )
    recent_completions = (
        QuestCompletion.query
        .filter_by(user_id=current_user.id)
        .order_by(QuestCompletion.completed_at.desc())
        .limit(10)
        .all()
    )
    recent_failures = (
        QuestFails.query
        .filter_by(user_id=current_user.id)
        .order_by(QuestFails.failed_at.desc())
        .limit(5)
        .all()
    )

    equipped_weapon = (
        WeaponInventory.query
        .filter_by(player_id=player.id, equipped=True)
        .first()
    )
    equipped_armor = (
        ArmorInventory.query
        .filter_by(player_id=player.id, equipped=True)
        .first()
    )

    try:
        productivity = analyze_productivity(current_user.id, days=14)
    except Exception:
        productivity = {}

    player_context = build_player_context(
        user=current_user,
        player=player,
        active_quests=active_quests,
        recent_completions=recent_completions,
        recent_failures=recent_failures,
        equipped_weapon=equipped_weapon,
        equipped_armor=equipped_armor,
        productivity=productivity
    )

    history = []
    if not is_new_campaign:
        prior_messages = (
            GameMasterMessage.query
            .filter_by(user_id=current_user.id, campaign_id=campaign.id)
            .order_by(GameMasterMessage.id.desc())
            .limit(12)
            .all()
        )
        history = [
            {"role": message.role, "content": message.content}
            for message in reversed(prior_messages)
        ]

    history.append({"role": "user", "content": user_message})

    campaign_objective = campaign.summary or ""
    campaign_memory = campaign_objective
    if campaign.story_premise:
        campaign_memory += "\n\nCAMPAIGN PREMISE: " + campaign.story_premise
    saved_world_state = GameMasterWorldState.query.filter_by(campaign_id=campaign.id).first()
    if saved_world_state and saved_world_state.current_location_id:
        saved_location = GameMasterLocation.query.filter_by(
            id=saved_world_state.current_location_id, campaign_id=campaign.id
        ).first()
        if saved_location:
            campaign_memory += (
                "\n\nCURRENT AREA: " + saved_location.name
                + " (" + saved_location.location_type + "). "
                + saved_location.description
            )
    known_locations = GameMasterLocation.query.filter_by(
        campaign_id=campaign.id
    ).order_by(GameMasterLocation.chapter_number.asc(), GameMasterLocation.id.asc()).all()
    if known_locations:
        campaign_memory += "\n\nKNOWN CAMPAIGN LOCATIONS: " + "; ".join(
            f"{location.name} ({location.location_type})"
            for location in known_locations
        )
    # Existing campaigns created before structured setup have no premise or objective.
    needs_campaign_setup = is_new_campaign or (
        not campaign.story_premise and not campaign.summary
    )

    chapter_event = None
    chapter_update = None
    chapter_event_is_new = False
    campaign_setup = None

    # If the backend has unlocked a chapter but its story transition has not
    # yet been generated, create it on the next Game Master interaction.
    if not needs_campaign_setup and campaign.current_chapter > 1:
        chapter_event = GameMasterChapter.query.filter_by(
            campaign_id=campaign.id,
            chapter_number=campaign.current_chapter
        ).first()

        prior_chapters = (
            GameMasterChapter.query
            .filter(
                GameMasterChapter.campaign_id == campaign.id,
                GameMasterChapter.chapter_number < campaign.current_chapter
            )
            .order_by(GameMasterChapter.chapter_number.asc())
            .all()
        )
        if prior_chapters:
            campaign_memory += "\n\nPREVIOUS STORY DEVELOPMENTS:\n" + "\n".join(
                f"Chapter {event.chapter_number}: {event.story_summary}"
                for event in prior_chapters
            )

        if chapter_event is not None:
            campaign_memory += (
                f"\n\nCURRENT CHAPTER {chapter_event.chapter_number}: "
                f"{chapter_event.story_summary}"
            )

        if chapter_event is None:
            completed_campaign_quests = (
                db.session.query(Quest.task_title)
                .join(
                    GameMasterCampaignQuest,
                    GameMasterCampaignQuest.quest_id == Quest.id
                )
                .join(
                    QuestCompletion,
                    QuestCompletion.quest_id == Quest.id
                )
                .filter(
                    GameMasterCampaignQuest.campaign_id == campaign.id,
                    GameMasterCampaignQuest.user_id == current_user.id,
                    QuestCompletion.user_id == current_user.id
                )
                .distinct()
                .all()
            )
            completed_titles = [row[0] for row in completed_campaign_quests]

            try:
                chapter_update = generate_campaign_chapter(
                    campaign_title=campaign.title,
                    story_premise=campaign.story_premise or "",
                    campaign_objective=campaign_objective,
                    chapter_number=campaign.current_chapter,
                    completed_quest_titles=completed_titles,
                    previous_story=campaign_memory
                )
                chapter_event = GameMasterChapter(
                    campaign_id=campaign.id,
                    chapter_number=campaign.current_chapter,
                    narrative=chapter_update["narrative"],
                    story_summary=chapter_update["story_summary"]
                )
                chapter_event_is_new = True
                campaign_memory += (
                    f"\n\nCURRENT CHAPTER {campaign.current_chapter}: "
                    f"{chapter_update['story_summary']}"
                )
            except Exception:
                # Story generation is retried on the next chat request. The
                # already-unlocked chapter remains safely saved by Step 3.2.
                app.logger.exception("Could not generate chapter transition")

        # Older campaigns may already have a saved chapter narrative from
        # before chapter locations were introduced. Generate only the missing
        # location data instead of requiring the chapter itself to be new.
        if (
            chapter_event is not None
            and chapter_update is None
            and GameMasterLocation.query.filter_by(
                campaign_id=campaign.id,
                chapter_number=campaign.current_chapter
            ).first() is None
        ):
            try:
                completed_campaign_quests = (
                    db.session.query(Quest.task_title)
                    .join(
                        GameMasterCampaignQuest,
                        GameMasterCampaignQuest.quest_id == Quest.id
                    )
                    .join(
                        QuestCompletion,
                        QuestCompletion.quest_id == Quest.id
                    )
                    .filter(
                        GameMasterCampaignQuest.campaign_id == campaign.id,
                        GameMasterCampaignQuest.user_id == current_user.id,
                        QuestCompletion.user_id == current_user.id
                    )
                    .distinct()
                    .all()
                )
                completed_titles = [row[0] for row in completed_campaign_quests]
                chapter_update = generate_campaign_chapter(
                    campaign_title=campaign.title,
                    story_premise=campaign.story_premise or "",
                    campaign_objective=campaign_objective,
                    chapter_number=campaign.current_chapter,
                    completed_quest_titles=completed_titles,
                    previous_story=(
                        campaign_memory
                        + "\n\nEXISTING CHAPTER NARRATIVE: "
                        + chapter_event.story_summary
                    )
                )
                # Keep the existing chapter text; this call supplies its
                # missing destination and world-state details.
            except Exception:
                app.logger.exception(
                    "Could not backfill location for existing chapter %s",
                    campaign.current_chapter
                )

    try:
        if needs_campaign_setup:
            original_goal = next(
                (item["content"] for item in history if item["role"] == "user"),
                user_message
            )
            campaign_setup = generate_campaign_setup(
                player_context=player_context,
                player_goal=original_goal
            )
            campaign.title = campaign_setup["campaign_title"]
            campaign.story_premise = campaign_setup["story_premise"]
            # Reuse the existing summary column to store the campaign's main objective.
            campaign.summary = campaign_setup["main_objective"]
            campaign_objective = campaign_setup["main_objective"]
            assistant_message = campaign_setup["opening_message"]
        else:
            assistant_message = generate_game_master_response(
                player_context=player_context,
                conversation_history=history,
                campaign_summary=campaign_memory
            )

        if chapter_update and chapter_event_is_new:
            assistant_message = (
                f"📖 CHAPTER {campaign.current_chapter}: A NEW CHAPTER BEGINS\n\n"
                f"{chapter_update['narrative']}\n\n"
                f"{assistant_message}"
            )

        # The player must report completion to the Game Master. Completing the
        # last quest or defeating the boss only updates progress; it does not advance.
        lowered_message = user_message.lower()
        completion_words = (
            "complete", "completed", "finish", "finished", "clear", "cleared",
            "defeat", "defeated", "beat", "done"
        )
        completion_intent = any(word in lowered_message for word in completion_words)
        transition_intent = any(phrase in lowered_message for phrase in (
            "next area", "next location", "move on", "go to the next",
            "ready to advance", "continue the adventure", "unlock the next"
        ))
        objective_reference = any(word in lowered_message for word in (
            "objective", "objectives", "quest", "quests", "boss", "bosses",
            "encounter", "encounters", "everything", "all of it"
        ))
        active_area = None
        if saved_world_state and saved_world_state.current_location_id:
            active_area = GameMasterLocation.query.filter_by(
                id=saved_world_state.current_location_id,
                campaign_id=campaign.id
            ).first()
        active_area_mentioned = bool(
            active_area
            and active_area.name
            and active_area.name.lower() in lowered_message
        )

        # Accept natural reports such as "I completed all objectives in
        # Datawood Forest and I'm ready for the next area." The area name,
        # objective wording, and transition intent are all valid signals.
        area_report_requested = (
            any(phrase in lowered_message for phrase in (
                "report area complete", "report that the area is complete",
                "i completed the area", "i have completed the area",
                "i finished the area", "the area is complete", "the area is cleared",
                "area cleared", "everything in this area is done",
                "all quests and bosses are done", "all the quests and bosses are complete",
                "ready to move on to the next area", "done with this area",
                "finished everything in this area", "completed all objectives",
                "completed every objective", "all objectives are complete",
                "all objectives completed"
            ))
            or (
                completion_intent
                and transition_intent
                and (objective_reference or active_area_mentioned)
            )
            or (
                completion_intent
                and active_area_mentioned
                and objective_reference
            )
        )

        if area_report_requested and not needs_campaign_setup:
            if try_advance_campaign_chapter(campaign, reported=True):
                try:
                    completed_rows = (
                        db.session.query(Quest.task_title)
                        .join(GameMasterCampaignQuest, GameMasterCampaignQuest.quest_id == Quest.id)
                        .join(QuestCompletion, QuestCompletion.quest_id == Quest.id)
                        .filter(
                            GameMasterCampaignQuest.campaign_id == campaign.id,
                            GameMasterCampaignQuest.user_id == current_user.id,
                            QuestCompletion.user_id == current_user.id
                        ).distinct().all()
                    )
                    chapter_update = generate_campaign_chapter(
                        campaign_title=campaign.title,
                        story_premise=campaign.story_premise or "",
                        campaign_objective=campaign.summary or "",
                        chapter_number=campaign.current_chapter,
                        completed_quest_titles=[row[0] for row in completed_rows],
                        previous_story=campaign_memory
                    )
                    chapter_event = GameMasterChapter(
                        campaign_id=campaign.id,
                        chapter_number=campaign.current_chapter,
                        narrative=chapter_update["narrative"],
                        story_summary=chapter_update["story_summary"]
                    )
                    chapter_event_is_new = True
                    assistant_message = (
                        f"📖 AREA CLEARED — CHAPTER {campaign.current_chapter} BEGINS\n\n"
                        f"{chapter_update['narrative']}\n\n"
                        f"Your next destination, {chapter_update['location']['name']}, "
                        f"has now been created and unlocked. You can reach it through the portal "
                        f"from The Crossroads or the Campaign Explorer."
                    )
                except Exception:
                    db.session.rollback()
                    app.logger.exception("Area cleared but next area generation failed.")
                    return jsonify({
                        "error": "Your area is complete, but the next area could not be generated right now. Please report completion again in a moment."
                    }), 503
            else:
                current_objectives = GameMasterChapterObjective.query.filter_by(
                    campaign_id=campaign.id,
                    chapter_number=campaign.current_chapter
                ).all()
                progress_parts = []
                for objective in current_objectives:
                    verified_count = objective.completed_count
                    if objective.objective_type == "real_world":
                        verified_count = (
                            db.session.query(func.count(func.distinct(GameMasterObjectiveQuest.quest_id)))
                            .join(
                                QuestCompletion,
                                QuestCompletion.quest_id == GameMasterObjectiveQuest.quest_id
                            )
                            .filter(
                                GameMasterObjectiveQuest.objective_id == objective.id,
                                GameMasterObjectiveQuest.user_id == campaign.user_id,
                                QuestCompletion.user_id == campaign.user_id
                            )
                            .scalar()
                        ) or 0
                    label = (
                        "Real-world quests" if objective.objective_type == "real_world"
                        else "RPG encounters"
                    )
                    progress_parts.append(
                        f"{label}: {min(verified_count, objective.required_count)}/{objective.required_count}"
                    )
                progress_summary = " | ".join(progress_parts)
                assistant_message = (
                    "I checked the campaign records, but this area is not ready to advance yet. "
                    "The next destination has NOT been unlocked. Verified progress: "
                    + (progress_summary or "No chapter objectives were found.")
                    + ". Every accepted campaign quest and every required enemy, mini-boss, "
                    "and boss must be verified as complete. Once both tracks show complete, "
                    "report that you are ready for the next area."
                )
    except Exception as error:
        app.logger.exception("Game Master request failed: %s", error)
        return jsonify({
            "error": "The Game Master is temporarily unavailable. Please try again in a moment."
        }), 503

    try:
        if is_new_campaign:
            db.session.add(campaign)
            db.session.flush()

        # Start in the permanent hub with the first goal-specific area unlocked.
        if needs_campaign_setup and campaign_setup:
            existing_world = GameMasterWorldState.query.filter_by(campaign_id=campaign.id).first()
            if existing_world is None:
                hub = GameMasterLocation(
                    campaign_id=campaign.id, chapter_number=0,
                    name="The Crossroads",
                    description="Your central adventure hub. Every discovered area remains accessible from here.",
                    location_type="village", status="unlocked", is_safe_hub=True
                )
                db.session.add(hub)
                db.session.flush()

                starting_data = campaign_setup["starting_location"]
                starting_area_name = starting_data["name"]
                if starting_area_name.strip().lower() == "the crossroads":
                    starting_area_name = "Beyond the Crossroads"
                starting_area = GameMasterLocation(
                    campaign_id=campaign.id, chapter_number=1,
                    name=starting_area_name,
                    description=starting_data["description"],
                    location_type=starting_data["location_type"],
                    status="unlocked", is_safe_hub=False
                )
                db.session.add(starting_area)
                db.session.flush()

                db.session.add(GameMasterWorldState(
                    campaign_id=campaign.id, current_location_id=hub.id,
                    world_summary=starting_data["world_summary"]
                ))
                if GameMasterChapter.query.filter_by(campaign_id=campaign.id, chapter_number=1).first() is None:
                    db.session.add(GameMasterChapter(
                        campaign_id=campaign.id, chapter_number=1,
                        narrative=campaign_setup["opening_message"],
                        story_summary=campaign_setup["story_premise"]
                    ))

                db.session.add_all([
                    GameMasterChapterObjective(
                        campaign_id=campaign.id, chapter_number=1,
                        objective_key="complete_campaign_quests", objective_type="real_world",
                        title="Complete this area's real-world quests",
                        description="Complete every campaign quest you accept for this area.",
                        required_count=1, completed_count=0
                    ),
                    GameMasterChapterObjective(
                        campaign_id=campaign.id, chapter_number=1,
                        objective_key="defeat_chapter_encounters", objective_type="rpg",
                        title="Clear this area's encounters and boss",
                        description="Defeat the area's required enemies, mini-bosses, and boss.",
                        required_count=1, completed_count=0
                    )
                ])
                assistant_message += (
                    f"\n\nYour first destination is {starting_area.name} "
                    f"({starting_area.location_type.replace('_', ' ').title()}). "
                    f"{starting_area.description} A portal from The Crossroads will take you there."
                )

        if chapter_event is not None and chapter_update is not None:
            if chapter_event_is_new:
                db.session.add(chapter_event)
                db.session.flush()

            # Create the chapter's new destination and make it the active
            # location, so chapter progression changes the actual RPG world.
            location_data = chapter_update["location"]
            next_location = GameMasterLocation.query.filter_by(
                campaign_id=campaign.id,
                chapter_number=campaign.current_chapter
            ).first()
            if next_location is None:
                location_name = location_data["name"]
                duplicate_name = GameMasterLocation.query.filter_by(
                    campaign_id=campaign.id,
                    name=location_name
                ).first()
                if duplicate_name:
                    location_name = f"{location_name} · Chapter {campaign.current_chapter}"
                next_location = GameMasterLocation(
                    campaign_id=campaign.id,
                    chapter_number=campaign.current_chapter,
                    name=location_name,
                    description=location_data["description"],
                    location_type=location_data["location_type"],
                    status="unlocked",
                    is_safe_hub=False
                )
                db.session.add(next_location)
                db.session.flush()

            world_state = GameMasterWorldState.query.filter_by(
                campaign_id=campaign.id
            ).first()
            if world_state is None:
                world_state = GameMasterWorldState(
                    campaign_id=campaign.id,
                    current_location_id=next_location.id,
                    world_summary=location_data["world_summary"]
                )
                db.session.add(world_state)
            else:
                world_state.current_location_id = next_location.id
                world_state.world_summary = location_data["world_summary"]

            # Every new chapter starts with both progression tracks.
            real_world_objective = GameMasterChapterObjective.query.filter_by(
                campaign_id=campaign.id,
                chapter_number=campaign.current_chapter,
                objective_key="complete_campaign_quests"
            ).first()
            if real_world_objective is None:
                db.session.add(GameMasterChapterObjective(
                    campaign_id=campaign.id,
                    chapter_number=campaign.current_chapter,
                    objective_key="complete_campaign_quests",
                    objective_type="real_world",
                    title="Complete campaign side quests",
                    description="Complete every campaign quest you accept for this area.",
                    required_count=1,
                    completed_count=0
                ))

            rpg_objective = GameMasterChapterObjective.query.filter_by(
                campaign_id=campaign.id,
                chapter_number=campaign.current_chapter,
                objective_key="defeat_chapter_encounters"
            ).first()
            if rpg_objective is None:
                db.session.add(GameMasterChapterObjective(
                    campaign_id=campaign.id,
                    chapter_number=campaign.current_chapter,
                    objective_key="defeat_chapter_encounters",
                    objective_type="rpg",
                    title="Defeat the chapter's encounters",
                    description="Defeat the area's required enemies, mini-bosses, and boss.",
                    required_count=1,
                    completed_count=0
                ))

        db.session.add(GameMasterMessage(
            user_id=current_user.id,
            campaign_id=campaign.id,
            role="user",
            content=user_message
        ))
        db.session.add(GameMasterMessage(
            user_id=current_user.id,
            campaign_id=campaign.id,
            role="assistant",
            content=assistant_message
        ))
        campaign.updated_at = datetime.now(UTC)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Could not save Game Master conversation")
        return jsonify({"error": "Your response was generated but could not be saved. Please try again."}), 500

    return jsonify({
        "success": True,
        "campaign_id": campaign.id,
        "campaign_title": campaign.title,
        "campaign_story_premise": campaign.story_premise or "",
        "campaign_objective": campaign.summary or campaign_objective,
        "current_chapter": campaign.current_chapter,
        "chapter_update_generated": chapter_update is not None,
        "user_message": user_message,
        "assistant_message": assistant_message
    })



@app.route("/game-master/world", methods=["GET"])
@login_required
def game_master_world():
    """Return the campaign's persistent world, creating its starting location once."""
    campaign_id = request.args.get("campaign_id", type=int)

    campaign_query = GameMasterCampaign.query.filter_by(
        user_id=current_user.id,
        is_active=True
    )
    if campaign_id is not None:
        campaign_query = campaign_query.filter_by(id=campaign_id)
    else:
        campaign_query = campaign_query.order_by(GameMasterCampaign.updated_at.desc())

    campaign = campaign_query.first()
    if campaign is None:
        return jsonify({"error": "No active campaign was found."}), 404

    world_state = GameMasterWorldState.query.filter_by(
        campaign_id=campaign.id
    ).first()

    if world_state is None:
        # Existing campaigns receive a safe default starting location.
        # Later Phase 4 milestones will let the Game Master create and unlock
        # additional locations based on chapter objectives and encounter results.
        starting_location = GameMasterLocation(
            campaign_id=campaign.id,
            chapter_number=campaign.current_chapter,
            name="The Crossroads",
            description=(
                "A quiet crossroads at the edge of the known lands. "
                "Paths lead toward places that have yet to be discovered."
            ),
            location_type="village",
            status="unlocked",
            is_safe_hub=True
        )
        db.session.add(starting_location)
        db.session.flush()

        world_state = GameMasterWorldState(
            campaign_id=campaign.id,
            current_location_id=starting_location.id,
            world_summary="The adventure begins at The Crossroads."
        )
        db.session.add(world_state)
        db.session.commit()

    current_location = None
    if world_state.current_location_id is not None:
        current_location = GameMasterLocation.query.filter_by(
            id=world_state.current_location_id,
            campaign_id=campaign.id
        ).first()

    locations = (
        GameMasterLocation.query
        .filter_by(campaign_id=campaign.id)
        .order_by(GameMasterLocation.chapter_number.asc(), GameMasterLocation.id.asc())
        .all()
    )

    return jsonify({
        "success": True,
        "campaign_id": campaign.id,
        "campaign_title": campaign.title,
        "current_chapter": campaign.current_chapter,
        "world_summary": world_state.world_summary or "",
        "current_location": ({
            "id": current_location.id,
            "name": current_location.name,
            "description": current_location.description,
            "location_type": (
                current_location.location_type
                if current_location.location_type in {
                    "grassland", "desert", "ocean", "city", "village", "swamp", "forest", "boss_arena"
                }
                else "village" if current_location.is_safe_hub
                else "grassland"
            ),
            "is_safe_hub": current_location.is_safe_hub
        } if current_location else None),
        "locations": [
            {
                "id": location.id,
                "chapter_number": location.chapter_number,
                "name": location.name,
                "description": location.description,
                "location_type": (
                    location.location_type
                    if location.location_type in {
                        "grassland", "desert", "ocean", "city", "village", "swamp", "forest", "boss_arena"
                    }
                    else "village" if location.is_safe_hub
                    else "grassland"
                ),
                "status": location.status,
                "is_current": (
                    current_location is not None
                    and location.id == current_location.id
                ),
                "is_safe_hub": location.is_safe_hub
            }
            for location in locations
        ]
    })


@app.route("/game-master/travel", methods=["POST"])
@login_required
def game_master_travel():
    """Move the player's persistent campaign world state to an unlocked location."""
    data = request.get_json(silent=True) or {}
    location_id = data.get("location_id")
    if isinstance(location_id, bool):
        return jsonify({"error": "Choose a valid destination."}), 400
    try:
        location_id = int(location_id)
    except (TypeError, ValueError):
        return jsonify({"error": "Choose a valid destination."}), 400

    campaign = (
        GameMasterCampaign.query
        .filter_by(user_id=current_user.id, is_active=True)
        .order_by(GameMasterCampaign.updated_at.desc())
        .first()
    )
    if campaign is None:
        return jsonify({"error": "No active campaign was found."}), 404

    destination = GameMasterLocation.query.filter_by(
        id=location_id,
        campaign_id=campaign.id
    ).first()
    if destination is None:
        return jsonify({"error": "That destination does not belong to your campaign."}), 404
    if destination.status != "unlocked":
        return jsonify({"error": "That location has not been unlocked yet."}), 403

    world_state = GameMasterWorldState.query.filter_by(campaign_id=campaign.id).first()
    if world_state is None:
        return jsonify({"error": "Your campaign world has not been initialized."}), 409

    world_state.current_location_id = destination.id
    db.session.commit()
    return jsonify({
        "success": True,
        "location": {
            "id": destination.id,
            "name": destination.name,
            "description": destination.description,
            "location_type": destination.location_type
        }
    })


@app.route("/game-master/encounters", methods=["GET"])
@login_required
def game_master_encounters():
    """Return persisted encounters for a selected unlocked campaign location."""
    campaign_id = request.args.get("campaign_id", type=int)
    campaign_query = GameMasterCampaign.query.filter_by(user_id=current_user.id, is_active=True)
    if campaign_id is not None:
        campaign_query = campaign_query.filter_by(id=campaign_id)
    else:
        campaign_query = campaign_query.order_by(GameMasterCampaign.updated_at.desc())
    campaign = campaign_query.first()
    if campaign is None:
        return jsonify({"error": "No active campaign was found."}), 404

    location_id = request.args.get("location_id", type=int)
    if location_id is not None:
        location = GameMasterLocation.query.filter_by(id=location_id, campaign_id=campaign.id).first()
    else:
        world_state = GameMasterWorldState.query.filter_by(campaign_id=campaign.id).first()
        location = GameMasterLocation.query.filter_by(
            id=world_state.current_location_id, campaign_id=campaign.id
        ).first() if world_state and world_state.current_location_id else None
    if location is None:
        return jsonify({"error": "Choose a valid location in this campaign."}), 404
    if location.status == "locked":
        return jsonify({"error": "This location is still locked."}), 403

    # Backfill repeatability for encounters created before this rule existed.
    GameMasterEncounter.query.filter(
        GameMasterEncounter.campaign_id == campaign.id,
        GameMasterEncounter.encounter_type == "enemy"
    ).update({"is_repeatable": True}, synchronize_session=False)

    # Regular mobs must remain available as wild encounters when revisiting
    # any previously completed area. Mini-bosses remain manually repeatable.
    GameMasterEncounter.query.filter(
        GameMasterEncounter.campaign_id == campaign.id,
        GameMasterEncounter.encounter_type == "miniboss"
    ).update({"is_repeatable": True}, synchronize_session=False)
    db.session.commit()

    encounters = GameMasterEncounter.query.filter_by(
        campaign_id=campaign.id,
        chapter_number=location.chapter_number,
        location_id=location.id
    ).order_by(GameMasterEncounter.encounter_type.asc(), GameMasterEncounter.id.asc()).all()
    return jsonify({
        "success": True,
        "campaign_id": campaign.id,
        "current_chapter": campaign.current_chapter,
        "location": {
            "id": location.id,
            "name": location.name,
            "description": location.description,
            "is_safe_hub": location.is_safe_hub
        },
        "generated": bool(encounters),
        "encounters": [{
            "id": e.id, "name": e.name, "type": e.encounter_type,
            "disposition": e.npc_disposition, "emoji": e.sprite_emoji,
            "description": e.description, "dialogue": e.dialogue,
            "is_combatant": e.is_combatant, "is_repeatable": e.is_repeatable, "level": e.level,
            "max_health": e.max_health, "attack_power": e.attack_power,
            "defense": e.defense, "status": e.status
        } for e in encounters]
    })




@app.route("/game-master/npc-interact", methods=["POST"])
@login_required
def game_master_npc_interact():
    """Generate and persist practical goal advice from a campaign NPC."""
    data = request.get_json(silent=True) or {}
    encounter_id = data.get("encounter_id")
    message = data.get("message", "Give me one practical piece of advice that will help me make progress toward my main goal.")
    is_opening = data.get("is_opening") is True

    if isinstance(encounter_id, bool):
        return jsonify({"error": "A valid NPC is required."}), 400
    try:
        encounter_id = int(encounter_id)
    except (TypeError, ValueError):
        return jsonify({"error": "A valid NPC is required."}), 400
    if not isinstance(message, str) or not message.strip():
        return jsonify({"error": "Enter a question or request for advice."}), 400
    message = message.strip()
    if len(message) > 500:
        return jsonify({"error": "Please keep your message under 500 characters."}), 400

    campaign = (
        GameMasterCampaign.query
        .filter_by(user_id=current_user.id, is_active=True)
        .order_by(GameMasterCampaign.updated_at.desc())
        .first()
    )
    if campaign is None:
        return jsonify({"error": "No active campaign was found."}), 404

    encounter = GameMasterEncounter.query.filter_by(
        id=encounter_id,
        campaign_id=campaign.id,
        encounter_type="npc"
    ).first()
    if encounter is None:
        return jsonify({"error": "That NPC is not part of this campaign."}), 404
    npc_location = GameMasterLocation.query.filter_by(
        id=encounter.location_id,
        campaign_id=campaign.id
    ).first()
    if npc_location is None or npc_location.status != "unlocked":
        return jsonify({"error": "That NPC's location is not currently accessible."}), 403
    if encounter.is_combatant or encounter.status == "locked":
        return jsonify({"error": "This NPC is not currently available for conversation."}), 403

    # interaction_data stores each NPC's own conversation history. This keeps
    # character memory persistent without creating a second chat subsystem.
    try:
        interaction_state = json.loads(encounter.interaction_data or "{}")
        if not isinstance(interaction_state, dict):
            interaction_state = {}
    except (TypeError, ValueError):
        interaction_state = {}
    history = interaction_state.get("history", [])
    if not isinstance(history, list):
        history = []
    history = [
        item for item in history
        if isinstance(item, dict)
        and item.get("role") in {"user", "assistant"}
        and isinstance(item.get("content"), str)
    ][-12:]

    player = RPG_Player.query.filter_by(player_id=current_user.id).first()
    if player is None:
        return jsonify({"error": "Your RPG character could not be found."}), 404

    active_quests = (
        Quest.query.filter_by(user_id=current_user.id, status="Active", is_completed=False)
        .order_by(Quest.due_date.asc()).limit(12).all()
    )
    recent_completions = (
        QuestCompletion.query.filter_by(user_id=current_user.id)
        .order_by(QuestCompletion.completed_at.desc()).limit(10).all()
    )
    recent_failures = (
        QuestFails.query.filter_by(user_id=current_user.id)
        .order_by(QuestFails.failed_at.desc()).limit(5).all()
    )
    equipped_weapon = WeaponInventory.query.filter_by(player_id=player.id, equipped=True).first()
    equipped_armor = ArmorInventory.query.filter_by(player_id=player.id, equipped=True).first()
    try:
        productivity = analyze_productivity(current_user.id, days=14)
    except Exception:
        productivity = {}

    player_context = build_player_context(
        user=current_user,
        player=player,
        active_quests=active_quests,
        recent_completions=recent_completions,
        recent_failures=recent_failures,
        equipped_weapon=equipped_weapon,
        equipped_armor=equipped_armor,
        productivity=productivity
    )

    try:
        relationship_score_for_events = max(
            0, min(10, int(interaction_state.get("relationship_score", 0) or 0))
        )
    except (TypeError, ValueError):
        relationship_score_for_events = 0

    # Build a factual campaign event feed. Each NPC tracks which events it
    # has already acknowledged, so old news is not repeatedly presented as new.
    world_events = []

    quest_event_rows = (
        db.session.query(QuestCompletion, Quest.task_title)
        .join(Quest, Quest.id == QuestCompletion.quest_id)
        .join(GameMasterCampaignQuest, GameMasterCampaignQuest.quest_id == Quest.id)
        .filter(
            GameMasterCampaignQuest.campaign_id == campaign.id,
            GameMasterCampaignQuest.user_id == current_user.id,
            QuestCompletion.user_id == current_user.id
        )
        .order_by(QuestCompletion.completed_at.desc(), QuestCompletion.id.desc())
        .limit(20)
        .all()
    )
    for completion, task_title in quest_event_rows:
        world_events.append({
            "key": f"quest_completion:{completion.id}",
            "type": "real_world_quest_completed",
            "description": f"The player completed the campaign quest: {task_title}.",
            "date": completion.completed_at.isoformat() if completion.completed_at else None,
            "chapter": None
        })

    chapter_rows = (
        GameMasterChapter.query
        .filter_by(campaign_id=campaign.id)
        .order_by(GameMasterChapter.chapter_number.asc())
        .all()
    )
    for chapter in chapter_rows:
        if chapter.chapter_number > 1:
            world_events.append({
                "key": f"chapter_unlocked:{chapter.chapter_number}",
                "type": "campaign_chapter_unlocked",
                "description": (
                    f"Chapter {chapter.chapter_number} of the campaign has begun. "
                    f"New story developments: {chapter.story_summary[:500]}"
                ),
                "date": chapter.created_at.isoformat() if chapter.created_at else None,
                "chapter": chapter.chapter_number
            })

    defeated_encounters = (
        GameMasterEncounter.query
        .filter_by(campaign_id=campaign.id, status="defeated")
        .order_by(GameMasterEncounter.defeated_at.desc(), GameMasterEncounter.updated_at.desc())
        .limit(20)
        .all()
    )
    for defeated in defeated_encounters:
        place_name = defeated.location.name if defeated.location else "an unknown location"
        world_events.append({
            "key": f"encounter_defeated:{defeated.id}",
            "type": "campaign_encounter_defeated",
            "description": (
                f"The player defeated {defeated.name} ({defeated.encounter_type}) "
                f"in {place_name}."
            ),
            "date": defeated.defeated_at.isoformat() if defeated.defeated_at else None,
            "chapter": defeated.chapter_number
        })

    # Relationship milestones become one-time story events. The score is
    # earned through deliberate conversations and is read from persisted state.
    relationship_milestones = [
        (3, "trusted", "Trusted"),
        (6, "mentor", "Mentor")
    ]
    for milestone_score, milestone_key, milestone_label in relationship_milestones:
        if relationship_score_for_events >= milestone_score:
            world_events.append({
                "key": f"relationship_milestone:{milestone_key}",
                "type": "npc_relationship_milestone",
                "description": (
                    f"The player's relationship with {encounter.name} has reached "
                    f"{milestone_label} status."
                ),
                "date": interaction_state.get("last_interaction_at"),
                "chapter": campaign.current_chapter
            })

    # NPC questline events are derived from persisted offers and quest records.
    npc_questline = interaction_state.get("npc_questline")
    npc_quest_entries = (
        npc_questline.get("quests", [])
        if isinstance(npc_questline, dict) and isinstance(npc_questline.get("quests"), list)
        else []
    )
    # Include legacy single-offer records for existing campaigns.
    if not npc_quest_entries:
        legacy_offer = interaction_state.get("npc_opportunity")
        if isinstance(legacy_offer, dict):
            npc_quest_entries = [legacy_offer]
    for quest_entry in npc_quest_entries:
        if not isinstance(quest_entry, dict):
            continue
        try:
            npc_quest_id = int(quest_entry.get("quest_id"))
        except (TypeError, ValueError):
            npc_quest_id = None
        quest_details = quest_entry.get("quest") if isinstance(quest_entry.get("quest"), dict) else {}
        quest_title = quest_details.get("title") or "an NPC quest"
        stage = quest_entry.get("stage", 1)
        if quest_entry.get("status") in {"offered", "accepted", "completed"}:
            world_events.append({
                "key": f"npc_quest_offered:{encounter.id}:{stage}:{quest_entry.get('offered_at') or quest_entry.get('quest_id') or 'pending'}",
                "type": "npc_quest_offered",
                "description": f"You offered the player stage {stage} of your questline: {quest_title}.",
                "date": quest_entry.get("offered_at"),
                "chapter": campaign.current_chapter
            })
        if npc_quest_id is not None:
            offered_quest = Quest.query.filter_by(
                id=npc_quest_id, user_id=current_user.id
            ).first()
            if offered_quest is None:
                continue
            world_events.append({
                "key": f"npc_quest_accepted:{npc_quest_id}",
                "type": "npc_quest_accepted",
                "description": f"The player accepted stage {stage} of your questline: {offered_quest.task_title}.",
                "date": offered_quest.created_at.isoformat() if offered_quest.created_at else None,
                "chapter": campaign.current_chapter
            })
            completion = (
                QuestCompletion.query.filter_by(user_id=current_user.id, quest_id=npc_quest_id)
                .order_by(QuestCompletion.id.desc()).first()
            )
            failure = (
                QuestFails.query.filter_by(user_id=current_user.id, quest_id=npc_quest_id)
                .order_by(QuestFails.id.desc()).first()
            )
            if completion is not None:
                world_events.append({
                    "key": f"npc_quest_completed:{npc_quest_id}:{completion.id}",
                    "type": "npc_quest_completed",
                    "description": f"The player completed stage {stage} of your questline: {offered_quest.task_title}. This completion is verified.",
                    "date": completion.completed_at.isoformat() if completion.completed_at else None,
                    "chapter": campaign.current_chapter
                })
            elif failure is not None:
                world_events.append({
                    "key": f"npc_quest_failed:{npc_quest_id}:{failure.id}",
                    "type": "npc_quest_failed",
                    "description": f"The player did not complete stage {stage} of your questline by its due date: {offered_quest.task_title}. Respond supportively and help them adjust.",
                    "date": failure.failed_at.isoformat() if failure.failed_at else None,
                    "chapter": campaign.current_chapter
                })

    world_events.sort(key=lambda item: item.get("date") or "", reverse=True)
    seen_event_keys = interaction_state.get("seen_event_keys", [])
    if not isinstance(seen_event_keys, list):
        seen_event_keys = []
    seen_event_keys = {str(key) for key in seen_event_keys}
    new_world_events = [
        event for event in world_events
        if event["key"] not in seen_event_keys
    ][:10]

    world_state = GameMasterWorldState.query.filter_by(campaign_id=campaign.id).first()
    current_location = None
    if world_state and world_state.current_location_id:
        current_location = GameMasterLocation.query.filter_by(
            id=world_state.current_location_id,
            campaign_id=campaign.id
        ).first()

    campaign_active_quest_rows = (
        db.session.query(Quest.task_title)
        .join(GameMasterCampaignQuest, GameMasterCampaignQuest.quest_id == Quest.id)
        .filter(
            GameMasterCampaignQuest.campaign_id == campaign.id,
            GameMasterCampaignQuest.user_id == current_user.id,
            Quest.user_id == current_user.id,
            Quest.is_completed.is_(False)
        )
        .all()
    )
    try:
        relationship_score = max(0, min(10, int(interaction_state.get("relationship_score", 0) or 0)))
    except (TypeError, ValueError):
        relationship_score = 0

    def relationship_tier(score):
        if score >= 6:
            return "mentor"
        if score >= 3:
            return "trusted"
        if score >= 1:
            return "acquainted"
        return "stranger"

    relationship_level = relationship_tier(relationship_score)
    campaign_context = {
        "chapter": campaign.current_chapter,
        "chapter_summary": campaign.summary or "",
        "story_premise": campaign.story_premise or "",
        "current_location": {
            "name": current_location.name,
            "description": current_location.description,
            "location_type": current_location.location_type
        } if current_location else None,
        "world_summary": world_state.world_summary if world_state else "",
        "active_campaign_quests": [row[0] for row in campaign_active_quest_rows],
        "defeated_encounters": [item.name for item in defeated_encounters],
        "npc_relationship": {
            "score": relationship_score,
            "level": relationship_level,
            "guidance": "This relationship level reflects prior direct conversations with this NPC."
        }
    }
    player_goal = campaign.summary or campaign.story_premise or ""

    try:
        reply = generate_npc_advice(
            npc_name=encounter.name,
            npc_description=encounter.description,
            npc_personality=interaction_state.get("personality", ""),
            player_goal=player_goal,
            player_context=player_context,
            campaign_context=campaign_context,
            world_events=new_world_events,
            conversation_history=history,
            player_message=message
        )
    except requests.RequestException:
        app.logger.exception("NPC advice provider request failed")
        return jsonify({"error": "The NPC could not respond right now. Please try again."}), 502
    except Exception:
        app.logger.exception("NPC advice generation failed")
        return jsonify({"error": "Could not generate NPC advice right now."}), 500

    history.extend([
        {"role": "user", "content": message},
        {"role": "assistant", "content": reply}
    ])
    interaction_state["history"] = history[-12:]
    # Mark only events actually supplied to this successful NPC response.
    interaction_state["seen_event_keys"] = list(
        dict.fromkeys(list(seen_event_keys) + [event["key"] for event in new_world_events])
    )[-100:]
    try:
        previous_count = max(0, int(interaction_state.get("interaction_count", 0) or 0))
    except (TypeError, ValueError):
        previous_count = 0
    interaction_state["interaction_count"] = previous_count + 1
    # Merely opening an NPC does not increase trust. A deliberate player
    # message earns one relationship point, capped so the system stays bounded.
    if not is_opening:
        relationship_score = min(10, relationship_score + 1)
    relationship_level = relationship_tier(relationship_score)
    interaction_state["relationship_score"] = relationship_score
    interaction_state["relationship_level"] = relationship_level
    interaction_state["last_interaction_at"] = datetime.now(UTC).isoformat()
    encounter.interaction_data = json.dumps(interaction_state, ensure_ascii=False)
    db.session.commit()

    return jsonify({
        "success": True,
        "npc": encounter.name,
        "reply": reply,
        "interaction_count": interaction_state["interaction_count"],
        "relationship_score": relationship_score,
        "relationship_level": relationship_level,
        "recognized_events": [
            event["description"] for event in new_world_events
        ]
    })


@app.route("/game-master/objectives", methods=["GET"])
@login_required
def game_master_objectives():
    """Return the active chapter's objective tracker, creating its initial objectives once."""
    campaign_id = request.args.get("campaign_id", type=int)
    query = GameMasterCampaign.query.filter_by(user_id=current_user.id, is_active=True)
    if campaign_id is not None:
        query = query.filter_by(id=campaign_id)
    else:
        query = query.order_by(GameMasterCampaign.updated_at.desc())

    campaign = query.first()
    if campaign is None:
        return jsonify({"error": "No active campaign was found."}), 404

    chapter = campaign.current_chapter
    objectives = GameMasterChapterObjective.query.filter_by(
        campaign_id=campaign.id, chapter_number=chapter
    ).order_by(GameMasterChapterObjective.id.asc()).all()

    if not objectives:
        objectives = [
            GameMasterChapterObjective(
                campaign_id=campaign.id, chapter_number=chapter,
                objective_key="complete_campaign_quests", objective_type="real_world",
                title="Complete campaign side quests",
                description="Complete every campaign quest you accept for this area.",
                required_count=1, completed_count=0
            ),
            GameMasterChapterObjective(
                campaign_id=campaign.id, chapter_number=chapter,
                objective_key="defeat_chapter_encounter", objective_type="rpg",
                title="Defeat the chapter's enemies",
                description="Defeat the area's required enemies, mini-bosses, and boss.",
                required_count=1, completed_count=0
            )
        ]
        db.session.add_all(objectives)
        db.session.commit()

    completed_quests = (
        db.session.query(func.count(func.distinct(GameMasterObjectiveQuest.quest_id)))
        .join(QuestCompletion, QuestCompletion.quest_id == GameMasterObjectiveQuest.quest_id)
        .filter(
            GameMasterObjectiveQuest.objective_id.in_([o.id for o in objectives]),
            GameMasterObjectiveQuest.user_id == current_user.id,
            QuestCompletion.user_id == current_user.id
        ).scalar()
    ) or 0

    payload = []
    for objective in objectives:
        count = objective.completed_count
        if objective.objective_type == "real_world" and objective.objective_key == "complete_campaign_quests":
            count = min(completed_quests, objective.required_count)
        payload.append({
            "id": objective.id,
            "key": objective.objective_key,
            "type": objective.objective_type,
            "title": objective.title,
            "description": objective.description,
            "required_count": objective.required_count,
            "completed_count": count,
            "status": "completed" if count >= objective.required_count else "active"
        })

    return jsonify({
        "success": True,
        "campaign_id": campaign.id,
        "current_chapter": chapter,
        "objectives": payload
    })


@app.route("/game-master/generate-encounters", methods=["POST"])
@login_required
def game_master_generate_encounters():
    """Generate and persist the current chapter's encounters for a campaign location."""
    data = request.get_json(silent=True) or {}
    campaign_id = data.get("campaign_id")
    campaign_query = GameMasterCampaign.query.filter_by(
        user_id=current_user.id, is_active=True
    )
    if campaign_id is not None:
        try:
            campaign_id = int(campaign_id)
        except (TypeError, ValueError):
            return jsonify({"error": "A valid campaign is required."}), 400
        campaign_query = campaign_query.filter_by(id=campaign_id)
    else:
        campaign_query = campaign_query.order_by(GameMasterCampaign.updated_at.desc())

    campaign = campaign_query.first()
    if campaign is None:
        return jsonify({"error": "Campaign not found."}), 404

    location_id = data.get("location_id")
    if location_id is not None:
        try:
            location_id = int(location_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid campaign location."}), 400
        location = GameMasterLocation.query.filter_by(
            id=location_id, campaign_id=campaign.id
        ).first()
    else:
        world_state = GameMasterWorldState.query.filter_by(
            campaign_id=campaign.id
        ).first()
        location = GameMasterLocation.query.filter_by(
            id=world_state.current_location_id, campaign_id=campaign.id
        ).first() if world_state and world_state.current_location_id else None

    if location is None:
        return jsonify({"error": "Choose a valid location in this campaign first."}), 404
    if location.is_safe_hub:
        return jsonify({"error": "The adventure hub is a safe area and does not generate combat encounters."}), 400

    existing = GameMasterEncounter.query.filter_by(
        campaign_id=campaign.id,
        chapter_number=location.chapter_number,
        location_id=location.id
    ).order_by(GameMasterEncounter.id.asc()).all()
    if existing:
        return jsonify({
            "success": True,
            "already_generated": True,
            "message": "Encounters already exist for this chapter and location.",
            "encounters": [{
                "id": e.id, "name": e.name, "type": e.encounter_type,
                "disposition": e.npc_disposition, "emoji": e.sprite_emoji,
                "description": e.description, "dialogue": e.dialogue,
                "is_combatant": e.is_combatant, "is_repeatable": e.is_repeatable, "status": e.status
            } for e in existing]
        })

    try:
        generated = generate_campaign_encounters(
            campaign_title=campaign.title,
            story_premise=campaign.story_premise or "",
            campaign_objective=campaign.summary or "",
            chapter_number=location.chapter_number,
            location={
                "name": location.name,
                "description": location.description,
                "location_type": (
                    location.location_type
                    if location.location_type in {
                        "grassland", "desert", "ocean", "city", "village", "swamp", "forest", "boss_arena"
                    }
                    else "village" if location.is_safe_hub
                    else "grassland"
                )
            }
        )
        encounters = []
        for item in generated:
            # Keep bosses gated until later encounter progression rules unlock them.
            initial_status = "locked" if item["encounter_type"] in {"miniboss", "boss"} else "available"
            encounter = GameMasterEncounter(
                campaign_id=campaign.id,
                location_id=location.id,
                chapter_number=location.chapter_number,
                encounter_key=item["encounter_key"],
                name=item["name"],
                encounter_type=item["encounter_type"],
                npc_disposition=item["npc_disposition"],
                sprite_emoji=item["sprite_emoji"],
                description=item["description"],
                dialogue=item["dialogue"],
                interaction_data=json.dumps({
                    "personality": item.get("personality", "")
                }, ensure_ascii=False),
                is_combatant=item["is_combatant"],
                level=item["level"],
                max_health=item["max_health"],
                attack_power=item["attack_power"],
                defense=item["defense"],
                status=initial_status,
                is_repeatable=item["encounter_type"] in {"enemy", "miniboss"}
            )
            encounters.append(encounter)

        db.session.add_all(encounters)
        db.session.flush()

        # The RPG objective must reflect the actual generated combat roster,
        # rather than the placeholder count used before encounters existed.
        rpg_objective = GameMasterChapterObjective.query.filter_by(
            campaign_id=campaign.id,
            chapter_number=location.chapter_number,
            objective_type="rpg"
        ).first()
        combatant_count = sum(1 for encounter in encounters if encounter.is_combatant)
        if rpg_objective is None:
            rpg_objective = GameMasterChapterObjective(
                campaign_id=campaign.id,
                chapter_number=location.chapter_number,
                objective_key="defeat_chapter_encounters",
                objective_type="rpg",
                title="Defeat the chapter's encounters",
                description="Defeat the regular enemies, mini-bosses, and chapter boss.",
                required_count=combatant_count,
                completed_count=0
            )
            db.session.add(rpg_objective)
        else:
            rpg_objective.required_count = combatant_count
            rpg_objective.completed_count = sum(
                1 for encounter in encounters if encounter.is_combatant and encounter.status == "defeated"
            )
            rpg_objective.status = (
                "completed" if rpg_objective.completed_count >= rpg_objective.required_count else "active"
            )

        # Build loot tables from the user's existing RPG item catalog.
        available_weapons = WeaponModel.query.order_by(WeaponModel.id.asc()).all()
        available_armor = ArmorModel.query.order_by(ArmorModel.id.asc()).all()
        for encounter in encounters:
            if not encounter.is_combatant:
                continue

            reward_scale = max(1, encounter.level)
            if encounter.encounter_type == "miniboss":
                reward_scale *= 2
            elif encounter.encounter_type == "boss":
                reward_scale *= 4

            db.session.add(GameMasterEncounterDrop(
                encounter_id=encounter.id,
                drop_type="gold",
                drop_chance=1.0,
                min_quantity=10 * reward_scale,
                max_quantity=20 * reward_scale
            ))

            # Optional equipment drops use existing item definitions and
            # existing inventory tables; no parallel item catalog is created.
            if available_weapons and encounter.encounter_type in {"enemy", "miniboss", "boss"}:
                db.session.add(GameMasterEncounterDrop(
                    encounter_id=encounter.id,
                    drop_type="weapon",
                    weapon_id=random.choice(available_weapons).id,
                    drop_chance=0.15 if encounter.encounter_type == "enemy" else 0.35,
                    min_quantity=1,
                    max_quantity=1
                ))
            if available_armor and encounter.encounter_type in {"enemy", "miniboss", "boss"}:
                db.session.add(GameMasterEncounterDrop(
                    encounter_id=encounter.id,
                    drop_type="armor",
                    armor_id=random.choice(available_armor).id,
                    drop_chance=0.15 if encounter.encounter_type == "enemy" else 0.35,
                    min_quantity=1,
                    max_quantity=1
                ))

        db.session.commit()
    except Exception as error:
        db.session.rollback()
        app.logger.exception("Could not generate campaign encounters.")
        return jsonify({"error": str(error) if isinstance(error, RuntimeError) else "Encounter generation failed. Please try again."}), 502

    return jsonify({
        "success": True,
        "already_generated": False,
        "message": f"Created {len(encounters)} encounters for {location.name}.",
        "encounters": [{
            "id": e.id, "name": e.name, "type": e.encounter_type,
            "disposition": e.npc_disposition, "emoji": e.sprite_emoji,
            "description": e.description, "dialogue": e.dialogue,
            "is_combatant": e.is_combatant, "is_repeatable": e.is_repeatable, "status": e.status
        } for e in encounters]
    }), 201


@app.route("/game-master/generate-quests", methods=["POST"])
@login_required
def game_master_generate_quests():
    data = request.get_json(silent=True) or {}
    try:
        campaign_id = int(data.get("campaign_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "A valid campaign is required."}), 400
    campaign = GameMasterCampaign.query.filter_by(
        id=campaign_id, user_id=current_user.id, is_active=True
    ).first()
    if campaign is None:
        return jsonify({"error": "Campaign not found."}), 404
    active_quests = Quest.query.filter_by(
        user_id=current_user.id, status="Active", is_completed=False
    ).order_by(Quest.due_date.asc()).limit(15).all()
    player_context = {
        "today": date.today().isoformat(),
        "active_quests": [
            {
                "title": q.task_title,
                "description": q.task_description or "",
                "due_date": q.due_date.isoformat() if q.due_date else None,
                "difficulty": q.difficulty,
                "category": q.category,
            } for q in active_quests
        ],
        "active_quest_count": len(active_quests),
    }

    # Campaigns created before structured setup have no saved objective yet.
    # Build one from the player's first message instead of refusing to generate.
    if not campaign.summary:
        first_message = (
            GameMasterMessage.query
            .filter_by(user_id=current_user.id, campaign_id=campaign.id, role="user")
            .order_by(GameMasterMessage.id.asc())
            .first()
        )
        if first_message is None:
            return jsonify({
                "error": "Tell your Game Master your goal in the chat first, then generate side quests."
            }), 400
        try:
            setup = generate_campaign_setup(
                player_context=player_context,
                player_goal=first_message.content
            )
            campaign.title = setup["campaign_title"]
            campaign.story_premise = setup["story_premise"]
            campaign.summary = setup["main_objective"]
            db.session.commit()
        except Exception:
            db.session.rollback()
            app.logger.exception("Could not set up legacy campaign objective")
            return jsonify({"error": "The Game Master could not set up this campaign right now. Please try again."}), 503

    try:
        suggestions = generate_campaign_quests(campaign.summary, player_context)
    except Exception:
        app.logger.exception("Could not generate campaign quests")
        return jsonify({"error": "The Game Master could not generate quests right now. Please try again."}), 503
    return jsonify({"success": True, "quests": suggestions})


@app.route("/game-master/accept-quest", methods=["POST"])
@login_required
def game_master_accept_quest():
    data = request.get_json(silent=True) or {}
    try:
        campaign_id = int(data.get("campaign_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "A valid campaign is required."}), 400
    campaign = GameMasterCampaign.query.filter_by(
        id=campaign_id, user_id=current_user.id, is_active=True
    ).first()
    if campaign is None:
        return jsonify({"error": "Campaign not found."}), 404
    suggestion = data.get("quest")
    npc_encounter_id = suggestion.get("npc_encounter_id") if isinstance(suggestion, dict) else None
    npc_encounter = None
    npc_state = None
    if npc_encounter_id is not None:
        try:
            npc_encounter_id = int(npc_encounter_id)
        except (TypeError, ValueError):
            return jsonify({"error": "Invalid NPC opportunity."}), 400
        npc_encounter = GameMasterEncounter.query.filter_by(
            id=npc_encounter_id, campaign_id=campaign.id,
            chapter_number=campaign.current_chapter, encounter_type="npc"
        ).first()
        if npc_encounter is None:
            return jsonify({"error": "This NPC opportunity is no longer available."}), 404
        try:
            npc_state = json.loads(npc_encounter.interaction_data or "{}")
            if not isinstance(npc_state, dict):
                npc_state = {}
        except (TypeError, ValueError):
            npc_state = {}
        offer = npc_state.get("npc_opportunity")
        try:
            score = int(npc_state.get("relationship_score", 0) or 0)
        except (TypeError, ValueError):
            score = 0
        if not isinstance(offer, dict) or offer.get("status") != "offered":
            return jsonify({"error": "This NPC opportunity is no longer available."}), 403
        try:
            offer_stage = max(1, min(3, int(offer.get("stage", 1) or 1)))
        except (TypeError, ValueError):
            offer_stage = 1
        required_relationship = {1: 3, 2: 5, 3: 7}[offer_stage]
        if score < required_relationship:
            return jsonify({
                "error": f"Reach relationship level {required_relationship}/10 before accepting stage {offer_stage}."
            }), 403
        offered_quest = offer.get("quest")
        offer_fields = ("title", "description", "difficulty", "repeatable", "category", "relative_days")
        if not isinstance(offered_quest, dict) or any(
            offered_quest.get(field) != suggestion.get(field) for field in offer_fields
        ):
            return jsonify({"error": "This quest does not match the NPC's current offer."}), 409
    if not isinstance(suggestion, dict):
        return jsonify({"error": "Invalid quest suggestion."}), 400
    title = suggestion.get("title")
    description = suggestion.get("description")
    difficulty = suggestion.get("difficulty")
    repeatable = suggestion.get("repeatable")
    category = suggestion.get("category")
    days = suggestion.get("relative_days")
    if not isinstance(title, str) or not title.strip() or len(title.strip()) > 100:
        return jsonify({"error": "Quest titles must be between 1 and 100 characters."}), 400
    if not isinstance(description, str) or not description.strip() or len(description) > 500:
        return jsonify({"error": "Quest descriptions must be between 1 and 500 characters."}), 400
    if not isinstance(difficulty, str) or difficulty not in {"Easy", "Medium", "Hard"}:
        return jsonify({"error": "Invalid quest difficulty."}), 400
    if not isinstance(repeatable, str) or repeatable not in {"None", "Daily", "Weekly", "Monthly"}:
        return jsonify({"error": "Invalid repeat setting."}), 400
    if not isinstance(category, str) or category not in {"Fitness", "Learning", "Reviewing", "Reading", "Other"}:
        return jsonify({"error": "Invalid quest category."}), 400
    if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= 14:
        return jsonify({"error": "Invalid quest due date."}), 400
    title = title.strip()
    duplicate = Quest.query.filter_by(
        user_id=current_user.id, task_title=title, is_completed=False
    ).first()
    if duplicate:
        return jsonify({"error": "A quest with this title is already active."}), 409
    today = date.today()
    reset_rules = {
        "Daily": timedelta(days=1),
        "Weekly": timedelta(weeks=1),
        "Monthly": relativedelta(months=1),
    }
    rule = reset_rules.get(repeatable)
    new_quest = Quest(
        user_id=current_user.id,
        task_title=title,
        task_description=description.strip(),
        due_date=today + timedelta(days=days),
        difficulty=difficulty,
        repeatable=repeatable,
        category=category,
        is_completed=False,
        next_reset=today + rule if rule else None,
        created_at=datetime.now(UTC),
        status="Active"
    )
    db.session.add(new_quest)
    db.session.flush()

    # Record that this quest belongs to the current campaign.
    db.session.add(GameMasterCampaignQuest(
        campaign_id=campaign.id,
        quest_id=new_quest.id,
        user_id=current_user.id
    ))

    objective = GameMasterChapterObjective.query.filter_by(
        campaign_id=campaign.id,
        chapter_number=campaign.current_chapter,
        objective_key="complete_campaign_quests",
        objective_type="real_world"
    ).first()
    if objective is None:
        objective = GameMasterChapterObjective(
            campaign_id=campaign.id,
            chapter_number=campaign.current_chapter,
            objective_key="complete_campaign_quests",
            objective_type="real_world",
            title="Complete this area's real-world quests",
            description="Complete every campaign quest you accept for this area.",
            required_count=1,
            completed_count=0
        )
        db.session.add(objective)
        db.session.flush()

    db.session.add(GameMasterObjectiveQuest(
        objective_id=objective.id,
        quest_id=new_quest.id,
        user_id=current_user.id
    ))
    objective.required_count = max(
        1, GameMasterObjectiveQuest.query.filter_by(objective_id=objective.id).count()
    )
    if npc_encounter is not None and npc_state is not None:
        active_offer = npc_state.get("npc_opportunity")
        if isinstance(active_offer, dict):
            active_offer["status"] = "accepted"
            active_offer["quest_id"] = new_quest.id
            active_offer["accepted_at"] = datetime.now(UTC).isoformat()
            questline = npc_state.get("npc_questline")
            if isinstance(questline, dict) and isinstance(questline.get("quests"), list):
                for entry in questline["quests"]:
                    if isinstance(entry, dict) and entry.get("stage") == active_offer.get("stage"):
                        entry.update(active_offer)
                        break
            npc_encounter.interaction_data = json.dumps(npc_state, ensure_ascii=False)
    db.session.commit()
    return jsonify({
        "success": True,
        "quest_id": new_quest.id,
        "npc_questline_stage": (
            npc_state.get("npc_opportunity", {}).get("stage")
            if npc_encounter is not None and isinstance(npc_state, dict) else None
        ),
        "message": "Quest added to your dashboard and linked to this campaign."
    })




@app.route("/game-master/npc-opportunity", methods=["POST"])
@login_required
def game_master_npc_opportunity():
    """Offer the next step in a persistent, three-stage NPC questline."""
    data = request.get_json(silent=True) or {}
    try:
        encounter_id = int(data.get("encounter_id"))
    except (TypeError, ValueError):
        return jsonify({"error": "A valid NPC is required."}), 400

    campaign = GameMasterCampaign.query.filter_by(
        user_id=current_user.id, is_active=True
    ).order_by(GameMasterCampaign.updated_at.desc()).first()
    if campaign is None:
        return jsonify({"error": "No active campaign was found."}), 404
    npc = GameMasterEncounter.query.filter_by(
        id=encounter_id, campaign_id=campaign.id,
        chapter_number=campaign.current_chapter, encounter_type="npc"
    ).first()
    if npc is None or npc.is_combatant or npc.status == "locked":
        return jsonify({"error": "This NPC is not available."}), 404

    try:
        state = json.loads(npc.interaction_data or "{}")
        if not isinstance(state, dict):
            state = {}
    except (TypeError, ValueError):
        state = {}
    try:
        score = max(0, min(10, int(state.get("relationship_score", 0) or 0)))
    except (TypeError, ValueError):
        score = 0

    # Migrate the original single-opportunity format without losing existing offers.
    questline = state.get("npc_questline")
    if not isinstance(questline, dict):
        questline = {"quests": []}
    quest_history = questline.get("quests")
    if not isinstance(quest_history, list):
        quest_history = []
    legacy_offer = state.get("npc_opportunity")
    if isinstance(legacy_offer, dict) and not quest_history:
        legacy_entry = {
            "stage": 1,
            "status": legacy_offer.get("status", "offered"),
            "quest": legacy_offer.get("quest"),
            "quest_id": legacy_offer.get("quest_id"),
            "offered_at": legacy_offer.get("offered_at")
        }
        if isinstance(legacy_entry["quest"], dict):
            quest_history.append(legacy_entry)
    quest_history = [
        item for item in quest_history
        if isinstance(item, dict) and isinstance(item.get("stage"), int)
    ]
    completed_stages = 0
    pending_entry = None
    for item in quest_history:
        quest_id = item.get("quest_id")
        if item.get("status") == "offered":
            pending_entry = item
            continue
        if item.get("status") == "accepted" and quest_id:
            completed = QuestCompletion.query.filter_by(
                user_id=current_user.id, quest_id=quest_id
            ).first()
            if completed:
                item["status"] = "completed"
                item["completed_at"] = (
                    completed.completed_at.isoformat() if completed.completed_at else None
                )
            else:
                failed = QuestFails.query.filter_by(
                    user_id=current_user.id, quest_id=quest_id
                ).first()
                if failed:
                    # A failed stage can be offered again; it does not advance
                    # the questline or permanently lock the NPC.
                    item["status"] = "failed"
                    item["failed_at"] = (
                        failed.failed_at.isoformat() if failed.failed_at else None
                    )
                else:
                    pending_entry = item
        if item.get("status") == "completed":
            completed_stages += 1

    next_stage = completed_stages + 1
    if next_stage > 3:
        questline["quests"] = quest_history
        questline["completed"] = True
        state["npc_questline"] = questline
        npc.interaction_data = json.dumps(state, ensure_ascii=False)
        db.session.commit()
        return jsonify({
            "success": True, "completed": True, "completed_stages": 3,
            "message": "You have completed this NPC's questline."
        })

    required_relationship = {1: 3, 2: 5, 3: 7}[next_stage]
    if score < required_relationship:
        return jsonify({
            "error": f"Reach relationship level {required_relationship}/10 to unlock stage {next_stage}."
        }), 403

    if pending_entry:
        if pending_entry.get("status") == "offered":
            state["npc_questline"] = {"quests": quest_history}
            state["npc_opportunity"] = pending_entry
            npc.interaction_data = json.dumps(state, ensure_ascii=False)
            db.session.commit()
            return jsonify({
                "success": True, "opportunity": pending_entry.get("quest"),
                "already_offered": True, "stage": pending_entry.get("stage"),
                "completed_stages": completed_stages
            })
        if pending_entry.get("status") == "accepted":
            return jsonify({
                "success": True, "accepted": True,
                "quest_id": pending_entry.get("quest_id"),
                "stage": pending_entry.get("stage"),
                "completed_stages": completed_stages
            })

    active_quests = Quest.query.filter_by(
        user_id=current_user.id, status="Active", is_completed=False
    ).order_by(Quest.due_date.asc()).limit(15).all()
    previous_titles = [
        item.get("quest", {}).get("title")
        for item in quest_history if isinstance(item.get("quest"), dict)
    ]
    player_context = {
        "today": date.today().isoformat(),
        "active_quests": [{
            "title": q.task_title, "description": q.task_description or "",
            "due_date": q.due_date.isoformat() if q.due_date else None,
            "difficulty": q.difficulty, "category": q.category
        } for q in active_quests],
        "active_quest_count": len(active_quests),
        "offering_npc": npc.name,
        "npc_personality": state.get("personality", ""),
        "relationship_level": "trusted" if score < 6 else "mentor",
        "npc_questline_stage": next_stage,
        "previous_npc_quests": previous_titles
    }
    objective = campaign.summary or campaign.story_premise or "Make steady progress toward the player's stated goal."
    tailored_objective = (
        objective + "\n\nCreate the next step (stage " + str(next_stage) +
        " of a three-stage optional questline) as if offered by " + npc.name +
        ", whose personality is: " + str(state.get("personality", ""))[:500] +
        ". Build naturally on these previous NPC quests: " +
        json.dumps(previous_titles, ensure_ascii=False) +
        ". Make this stage slightly more developed but still achievable. Keep it optional, "
        "safe, age-appropriate, practical, and distinct from active quests."
    )
    try:
        suggestions = generate_campaign_quests(tailored_objective, player_context)
        if not suggestions or not isinstance(suggestions[0], dict):
            raise RuntimeError("No valid NPC quest suggestion was generated.")
        opportunity = dict(suggestions[0])
        opportunity["npc_encounter_id"] = npc.id
        opportunity["npc_questline_stage"] = next_stage
        entry = {
            "stage": next_stage, "status": "offered",
            "quest": opportunity, "offered_at": datetime.now(UTC).isoformat()
        }
        quest_history.append(entry)
        questline["quests"] = quest_history
        state["npc_questline"] = questline
        state["npc_opportunity"] = entry
        npc.interaction_data = json.dumps(state, ensure_ascii=False)
        db.session.commit()
    except Exception:
        db.session.rollback()
        app.logger.exception("Could not generate NPC questline opportunity")
        return jsonify({"error": "This NPC could not prepare an opportunity right now. Please try again."}), 503

    return jsonify({
        "success": True, "opportunity": opportunity,
        "already_offered": False, "stage": next_stage,
        "completed_stages": completed_stages
    })


@app.cli.command("init-game-master-db")
def init_game_master_db():
    """Create the Game Master tables without changing existing tables."""
    db.create_all()
    print("Game Master database tables are ready.")


scheduler.add_job(
    id="productivity_analysis",
    func=productivity_analysis_job,
    trigger="interval",
    hours=6
)

scheduler.init_app(app)
scheduler.start()

if __name__ == "__main__":
    app.run(debug=True)