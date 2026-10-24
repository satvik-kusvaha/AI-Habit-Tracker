from rpg_object_classes import Hero, Enemy, Weapon, Armor
from game import Game

hero = Hero("Archer", 100, 15, 5, 1, 0, 0)

enemies = [
    Enemy("Zombie", 50, 10, 2, 1, 10),
    Enemy("Goblin", 75, 12, 3, 2, 15),
    Enemy("Zombie Brute", 100, 15, 5, 3, 20),
    Enemy("Dragon", 500, 50, 20, 10, 100)
]

weapons = [
    Weapon("Sword", 10),
    Weapon("Axe", 15),
    Weapon("Bow", 8)
]

armors = [
    Armor("Leather Armor", 5),
    Armor("Chainmail", 10),
    Armor("Plate Armor", 15)
]

hero.add_weapon_to_inventory(weapons[2])
hero.add_armor_to_inventory(armors[0])
hero.show_inventory()

game = Game()
game.start_battle(enemies[0], hero)
print(hero.gold)