import random

def battle_turn(hero, enemy, attacker):
    """Process one attack and return the damage dealt."""

    if attacker == "player":
        target = enemy
        attack_method = lambda: hero.attack(enemy)
    else:
        target = hero
        attack_method = lambda: enemy.attack(hero)

    # Record health before the attack.
    health_before = target.health

    # Execute the existing attack logic.
    attack_method()

    # Ensure every attack deals at least 1 damage.
    if target.health >= health_before:
        target.health = health_before - 1

    # Prevent health from falling below zero.
    target.health = max(0, target.health)

    return health_before - target.health


def battle(hero, enemy):
    """Run a complete battle using the incremental turn function."""

    while hero.health > 0 and enemy.health > 0:

        attacker = random.choice(["player", "enemy"])
        battle_turn(hero, enemy, attacker)

        if enemy.health <= 0:
            hero.gold += enemy.gold_reward
            return True

        if hero.health <= 0:
            hero.gold -= enemy.gold_reward
            return False