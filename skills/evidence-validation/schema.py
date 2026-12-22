"""Input and output schemas for the evidence-validation skill."""

from app.skills.runtime import SkillInput, SkillOutput

INPUT_SCHEMA = SkillInput
OUTPUT_SCHEMA = SkillOutput

__all__ = ["INPUT_SCHEMA", "OUTPUT_SCHEMA", "SkillInput", "SkillOutput"]
