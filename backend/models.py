from sqlalchemy import Column, String, Integer, Float, DateTime, Text, Boolean, JSON
from sqlalchemy.sql import func
from database import Base

class UserProfile(Base):
    __tablename__ = "user_profiles"
    user_id = Column(String, primary_key=True, index=True) # Linked to Better Auth ID
    goals = Column(JSON, default=list) # e.g. ["lose weight", "eat healthier"]
    dietary_restrictions = Column(JSON, default=list) # e.g. ["vegan", "nut allergy"]
    cooking_skill = Column(String, default="beginner")
    age = Column(Integer, nullable=True)
    weight = Column(Float, nullable=True)
    height = Column(Float, nullable=True)

class FoodLog(Base):
    __tablename__ = "food_logs"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True)
    food_identified = Column(String)
    calories = Column(Integer, nullable=True)
    protein = Column(Float, nullable=True)
    carbs = Column(Float, nullable=True)
    fat = Column(Float, nullable=True)
    flags = Column(JSON, default=list) # e.g., ["high sodium", "contains allergen"]
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

class RecipeHistory(Base):
    __tablename__ = "recipe_history"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True)
    recipe_name = Column(String)
    rating = Column(Integer, nullable=True) # 1-5 stars
    cook_time_minutes = Column(Integer, nullable=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

class PantryItem(Base):
    __tablename__ = "pantry_items"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True)
    ingredient_name = Column(String)
    is_available = Column(Boolean, default=True)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now())

class SessionSummary(Base):
    __tablename__ = "session_summaries"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True)
    session_type = Column(String) # "ask_anything", "shopping", etc.
    summary = Column(Text) # e.g., "User wants to go low-carb next month"
    timestamp = Column(DateTime(timezone=True), server_default=func.now())

class MealIdea(Base):
    __tablename__ = "meal_ideas"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String, index=True)
    recipe_name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    ingredients = Column(JSON, default=list)       # ["chicken", "rice", ...]
    steps = Column(JSON, default=list)              # ["Step 1: ...", "Step 2: ..."]
    estimated_time = Column(Integer, nullable=True) # minutes
    difficulty = Column(String, default="easy")     # "easy", "medium", "hard"
    nutrition_summary = Column(JSON, default=dict)  # {"calories": 450, "protein": 30, ...}
    status = Column(String, default="consideration") # "consideration", "cooking", "cooked"
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
