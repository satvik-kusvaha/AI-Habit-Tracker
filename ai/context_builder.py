"""Build a compact, JSON-safe snapshot of the player's real productivity and RPG state."""

from datetime import date


def _quest_snapshot(quest):
    return {
        "title": quest.task_title,
        "description": quest.task_description or "",
        "due_date": quest.due_date.isoformat() if quest.due_date else None,
        "difficulty": quest.difficulty,
        "category": quest.category,
        "repeatable": quest.repeatable,
        "status": quest.status,
    }


def _completion_snapshot(record):
    return {
        "completed_at": record.completed_at.isoformat() if record.completed_at else None,
        "difficulty": record.difficulty,
        "category": record.category,
        "xp_earned": record.xp_earned,
    }


def _failure_snapshot(record):
    return {
        "failed_at": record.failed_at.isoformat() if record.failed_at else None,
        "difficulty": record.difficulty,
        "category": record.category,
    }


def build_player_context(
    user,
    player,
    active_quests,
    recent_completions,
    recent_failures,
    equipped_weapon=None,
    equipped_armor=None,
    productivity=None,
):
    """Return only the information needed to personalize the Game Master's advice."""
    productivity = productivity or {}

    category_distribution = productivity.get("category_distribution", [])
    categories = {
        str(category): int(count)
        for category, count in category_distribution
    }

    return {
        "player": {
            "username": user.username,
            "level": int(player.level or 1),
            "xp_toward_next_level": int(user.user_xp or 0),
            "gold": int(player.gold or 0),
            "health": int(player.health or 0),
            "max_health": int(player.max_health or 0),
            "attack_power": int(player.attack_power or 0),
            "defense": int(player.defense or 0),
            "equipped_weapon": equipped_weapon.weapon.name if equipped_weapon and equipped_weapon.weapon else None,
            "equipped_armor": equipped_armor.armor.name if equipped_armor and equipped_armor.armor else None,
        },
        "today": date.today().isoformat(),
        "active_quests": [_quest_snapshot(q) for q in active_quests],
        "recent_completions": [_completion_snapshot(c) for c in recent_completions],
        "recent_failures": [_failure_snapshot(f) for f in recent_failures],
        "productivity_last_14_days": {
            "days_analyzed": int(productivity.get("days_analyzed", 14)),
            "completed_quests": int(productivity.get("completed_quests", 0) or 0),
            "failed_quests": int(productivity.get("failed_quests", 0) or 0),
            "failure_rate": round(float(productivity.get("failure_rate", 0) or 0), 3),
            "average_daily_quests": round(float(productivity.get("average_daily_quests", 0) or 0), 2),
            "xp_per_day": round(float(productivity.get("xp_per_day", 0) or 0), 2),
            "active_quests": int(productivity.get("active_quests", 0) or 0),
            "overdue_quests": int(productivity.get("overdue_quests", 0) or 0),
            "category_distribution": categories,
            "completion_trend": round(float(productivity.get("completion_trend", 0) or 0), 3),
        },
    }
