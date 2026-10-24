class Hero:
    def __init__(self, name, health, attack_power, defense, level, xp, gold, max_health):
        self.name = name
        self.health = health
        self.max_health = max_health
        self.attack_power = attack_power
        self.defense = defense
        self.level = level
        self.xp = xp

        self.equipped_weapon = None
        self.equipped_armor = None

        self.weapon_inventory = []
        self.armor_inventory = []

        self.gold = gold

    def equip_weapon(self, weapon):
        if weapon in self.weapon_inventory:
            self.weapon_inventory.remove(weapon)
            self.equipped_weapon = weapon

    def unequip_weapon(self, weapon):
        if self.equipped_weapon == weapon:
            self.equipped_weapon = None
            self.weapon_inventory.append(weapon)

    def add_weapon_to_inventory(self, weapon):
        self.weapon_inventory.append(weapon)
        
    def delete_weapon(self, weapon):
        if weapon in self.weapon_inventory:
            self.weapon_inventory.remove(weapon)
            if self.equipped_weapon == weapon:
                self.equipped_weapon = None


    def equip_armor(self, armor):
        if armor in self.armor_inventory:
            self.equipped_armor = armor

    def unequip_armor(self, armor):
        if self.equipped_armor == armor:
            self.equipped_armor = None
            self.armor_inventory.append(armor)

    def add_armor_to_inventory(self, armor):
        self.armor_inventory.append(armor)

    def delete_armor(self, armor):
        if armor in self.armor_inventory:
            self.armor_inventory.remove(armor)
            if self.equipped_armor == armor:
                self.equipped_armor = None

    def calculate_attack_power(self):
        self.attack_power = 15
        attack_power = self.attack_power + (self.level * 5)

        if self.equipped_weapon:
            attack_power += self.equipped_weapon.attack_boost

        return attack_power

    def calculate_defense(self):
        self.defense = 15
        defense = self.defense + (self.level * 5)

        if self.equipped_armor:
            defense += self.equipped_armor.defense_boost

        return defense

    def attack(self, target):
        damage = max(
            0,
            self.calculate_attack_power() - target.calculate_defense()
        )

        target.health -= damage

        return damage

    def show_inventory(self):
        print(f"{self.name}'s Inventory:")
        print("Weapons:")
        for weapon in self.weapon_inventory:
            print(f"- {weapon.name} (Attack Boost: {weapon.attack_boost})")
        print("Armor:")
        for armor in self.armor_inventory:
            print(f"- {armor.name} (Defense Boost: {armor.defense_boost})")

class Enemy:
    def __init__(self, name, health, max_health, attack_power, defense, level, gold_reward):
        self.name = name
        self.health = health
        self.max_health = max_health
        self.attack_power = attack_power
        self.defense = defense
        self.level = level
        self.gold_reward = gold_reward

    @classmethod
    def from_database(cls, enemy_data):
        return cls(
            name=enemy_data.name,
            health=enemy_data.max_health,
            max_health=enemy_data.max_health,
            attack_power=enemy_data.attack_power,
            defense=enemy_data.defense,
            level=enemy_data.level,
            gold_reward=enemy_data.gold_reward
        )

    def calculate_attack_power(self):
        return self.attack_power + (self.level * 5)

    def calculate_defense(self):
        return self.defense + (self.level * 5)

    def attack(self, target):
        damage = max(
            0,
            self.calculate_attack_power() - target.calculate_defense()
        )

        target.health -= damage

        return damage
class Weapon:
    def __init__(self, name, attack_boost):
        self.name = name
        self.attack_boost = attack_boost
    @classmethod
    def from_database(cls, weapon_data):
        return cls(
            name=weapon_data.name,
            attack_boost=weapon_data.attack_boost
        )
class Armor:
    def __init__(self, name, defense_boost):
        self.name = name
        self.defense_boost = defense_boost

    @classmethod
    def from_database(cls, armor_data):
        return cls(
            name=armor_data.name,
            defense_boost=armor_data.defense_boost
        )

    
