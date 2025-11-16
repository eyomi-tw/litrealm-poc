"""Tools for the LitRPG story generation agent."""

from typing import List
from langchain_core.tools import tool


@tool
def generate_character_stats(
    character_name: str,
    level: int,
    character_class: str
) -> dict:
    """
    Generate balanced stats for a LitRPG character.

    Args:
        character_name: Name of the character
        level: Character's current level
        character_class: Character's class (e.g., Warrior, Mage, Rogue)

    Returns:
        Dictionary with character stats
    """
    # Base stats for different classes
    class_stats = {
        "Warrior": {"strength": 15, "intelligence": 8, "agility": 10, "vitality": 14, "luck": 8},
        "Mage": {"strength": 7, "intelligence": 16, "agility": 9, "vitality": 10, "luck": 10},
        "Rogue": {"strength": 10, "intelligence": 11, "agility": 16, "vitality": 9, "luck": 12},
        "Paladin": {"strength": 13, "intelligence": 12, "agility": 9, "vitality": 13, "luck": 9},
        "Ranger": {"strength": 11, "intelligence": 10, "agility": 14, "vitality": 11, "luck": 11},
        "Cleric": {"strength": 9, "intelligence": 14, "agility": 8, "vitality": 12, "luck": 13}
    }

    # Get base stats or use generic
    base_stats = class_stats.get(character_class, {
        "strength": 10,
        "intelligence": 10,
        "agility": 10,
        "vitality": 10,
        "luck": 10
    })

    # Scale stats with level (2 points per level)
    stats_per_level = 2
    bonus_points = (level - 1) * stats_per_level

    # Distribute bonus points based on class focus
    if character_class in class_stats:
        # Get the primary stat for the class
        primary_stat = max(base_stats, key=base_stats.get)
        base_stats[primary_stat] += bonus_points

    return {
        "character_name": character_name,
        "level": level,
        "class": character_class,
        "stats": base_stats,
        "total_stat_points": sum(base_stats.values())
    }


@tool
def generate_skill(
    skill_name: str,
    skill_type: str,
    character_level: int
) -> dict:
    """
    Generate a LitRPG skill with balanced properties.

    Args:
        skill_name: Name of the skill
        skill_type: Type of skill (offensive, defensive, utility, passive)
        character_level: Character's current level

    Returns:
        Dictionary with skill properties
    """
    # Base mana costs and cooldowns
    skill_configs = {
        "offensive": {"base_mana": 20, "base_cooldown": 5, "damage_multiplier": 1.5},
        "defensive": {"base_mana": 15, "base_cooldown": 10, "damage_reduction": 0.3},
        "utility": {"base_mana": 10, "base_cooldown": 15, "effect_duration": 30},
        "passive": {"base_mana": 0, "base_cooldown": 0, "bonus_multiplier": 0.1}
    }

    config = skill_configs.get(skill_type, skill_configs["utility"])

    # Scale with character level
    skill_level = max(1, character_level // 3)

    skill_data = {
        "name": skill_name,
        "type": skill_type,
        "level": skill_level,
        "mana_cost": config["base_mana"] + (skill_level * 5),
        "cooldown": config["base_cooldown"],
        "description": f"A {skill_type} skill suitable for level {character_level} characters"
    }

    # Add type-specific properties
    if skill_type == "offensive":
        skill_data["damage"] = int(10 * config["damage_multiplier"] * skill_level)
    elif skill_type == "defensive":
        skill_data["damage_reduction"] = f"{int(config['damage_reduction'] * 100)}%"
    elif skill_type == "utility":
        skill_data["duration"] = config["effect_duration"]

    return skill_data


@tool
def generate_item(
    item_name: str,
    item_type: str,
    rarity: str
) -> dict:
    """
    Generate a LitRPG item with appropriate stats.

    Args:
        item_name: Name of the item
        item_type: Type of item (weapon, armor, accessory, consumable)
        rarity: Rarity level (common, uncommon, rare, epic, legendary)

    Returns:
        Dictionary with item properties
    """
    # Rarity multipliers
    rarity_multipliers = {
        "common": 1.0,
        "uncommon": 1.5,
        "rare": 2.0,
        "epic": 3.0,
        "legendary": 5.0
    }

    multiplier = rarity_multipliers.get(rarity.lower(), 1.0)

    # Base stats by item type
    item_configs = {
        "weapon": {"base_damage": 10, "stat_bonus": "strength"},
        "armor": {"base_defense": 8, "stat_bonus": "vitality"},
        "accessory": {"base_bonus": 5, "stat_bonus": "any"},
        "consumable": {"base_effect": 20, "stat_bonus": "health"}
    }

    config = item_configs.get(item_type, item_configs["accessory"])

    item_data = {
        "name": item_name,
        "type": item_type,
        "rarity": rarity,
        "description": f"A {rarity} {item_type}",
        "value": int(50 * multiplier)
    }

    # Add type-specific properties
    if item_type == "weapon":
        item_data["damage"] = int(config["base_damage"] * multiplier)
        item_data["stat_bonus"] = {config["stat_bonus"]: int(5 * multiplier)}
    elif item_type == "armor":
        item_data["defense"] = int(config["base_defense"] * multiplier)
        item_data["stat_bonus"] = {config["stat_bonus"]: int(3 * multiplier)}
    elif item_type == "accessory":
        item_data["stat_bonus"] = {config["stat_bonus"]: int(config["base_bonus"] * multiplier)}
    elif item_type == "consumable":
        item_data["effect"] = f"Restores {int(config['base_effect'] * multiplier)} {config['stat_bonus']}"

    return item_data


@tool
def calculate_experience_for_level(level: int) -> dict:
    """
    Calculate experience points required for a given level.

    Args:
        level: Target level

    Returns:
        Dictionary with XP information
    """
    # Formula: XP = 100 * (level^2) + 50 * level
    xp_required = 100 * (level ** 2) + 50 * level
    xp_total = sum(100 * (i ** 2) + 50 * i for i in range(1, level + 1))

    return {
        "level": level,
        "xp_required_for_level": xp_required,
        "total_xp_needed": xp_total,
        "xp_for_next_level": 100 * ((level + 1) ** 2) + 50 * (level + 1)
    }


@tool
def suggest_quest_rewards(
    quest_difficulty: str,
    player_level: int
) -> dict:
    """
    Suggest appropriate rewards for a quest based on difficulty and player level.

    Args:
        quest_difficulty: Difficulty level (easy, medium, hard, epic)
        player_level: Player's current level

    Returns:
        Dictionary with suggested rewards
    """
    # Base rewards by difficulty
    difficulty_multipliers = {
        "easy": 1.0,
        "medium": 1.5,
        "hard": 2.5,
        "epic": 4.0
    }

    multiplier = difficulty_multipliers.get(quest_difficulty.lower(), 1.0)

    # Calculate rewards
    base_xp = player_level * 50
    base_gold = player_level * 20

    rewards = {
        "experience": int(base_xp * multiplier),
        "gold": int(base_gold * multiplier),
        "items": [],
        "reputation": int(10 * multiplier)
    }

    # Suggest item rewards based on difficulty
    if quest_difficulty.lower() in ["medium", "hard", "epic"]:
        rarity = "uncommon" if quest_difficulty.lower() == "medium" else \
                 "rare" if quest_difficulty.lower() == "hard" else "epic"
        rewards["items"].append({
            "type": "random",
            "rarity": rarity,
            "quantity": 1 if quest_difficulty.lower() != "epic" else 2
        })

    return rewards


def get_story_tools() -> List:
    """
    Get all available tools for the story agent.

    Returns:
        List of LangChain tools
    """
    return [
        generate_character_stats,
        generate_skill,
        generate_item,
        calculate_experience_for_level,
        suggest_quest_rewards
    ]
