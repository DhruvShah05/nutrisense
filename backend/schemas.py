from pydantic import BaseModel
from typing import List, Optional, Dict, Any

class UserProfileUpdate(BaseModel):
    goals: List[str]
    dietary_restrictions: List[str]
    cooking_skill: str
    age: Optional[int] = None
    weight: Optional[float] = None
    height: Optional[float] = None

class FoodLogCreate(BaseModel):
    food_identified: str
    calories: Optional[int] = None
    protein: Optional[float] = None
    carbs: Optional[float] = None
    fat: Optional[float] = None
    flags: List[str] = []

class PantryUpdate(BaseModel):
    ingredient_name: str
    is_available: bool


# --- Phase 5: Cook with AI Schemas ---

class RecipeDiscoveryRequest(BaseModel):
    """Request body for recipe discovery via Gemini REST."""
    ingredients: List[str]
    photo_description: Optional[str] = None  # description from camera scan

class MealIdeaCreate(BaseModel):
    """Save a recipe suggestion as a Meal Idea."""
    recipe_name: str
    description: Optional[str] = None
    ingredients: List[str] = []
    steps: List[str] = []
    estimated_time: Optional[int] = None
    difficulty: str = "easy"
    nutrition_summary: Dict[str, Any] = {}

class MealIdeaStatusUpdate(BaseModel):
    """Update the status of a Meal Idea."""
    status: str  # "consideration", "cooking", "cooked"

class RecipeRating(BaseModel):
    """Rate a completed recipe."""
    recipe_id: int
    rating: int  # 1-5
