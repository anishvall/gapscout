"""Registry for independently executable GapScout research skills."""

from app.skills.registry import SKILL_NAMES, execute_skill, list_skills, load_skill

__all__ = ["SKILL_NAMES", "execute_skill", "list_skills", "load_skill"]
