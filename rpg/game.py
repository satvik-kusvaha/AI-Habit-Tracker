from rpg.combat import battle


class Game:

    def start_battle(self, enemy, hero):
        result = battle(hero, enemy)
        if result:
            return self.victory(enemy, hero)

        return self.defeat(enemy, hero)

    def victory(self, enemy, hero):
        return True

    def defeat(self, enemy, hero):
        return False

    def heal(self, hero):
        if hero.health < hero.max_health:
            hero.health = hero.max_health