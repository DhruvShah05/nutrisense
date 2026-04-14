from sqlalchemy.orm import Session
from models import UserProfile, FoodLog, PantryItem, RecipeHistory, SessionSummary, MealIdea


def _fetch_shared_brain_context(db: Session, user_id: str) -> dict:
    """Fetch all shared brain data for a user — used by all prompt builders."""
    profile = db.query(UserProfile).filter(UserProfile.user_id == user_id).first()
    
    goals = profile.goals if profile else ["eat healthier"]
    restrictions = profile.dietary_restrictions if profile else []
    skill = profile.cooking_skill if profile else "beginner"

    recent_foods = db.query(FoodLog).filter(FoodLog.user_id == user_id).order_by(FoodLog.timestamp.desc()).limit(5).all()
    food_text = "\n".join([f"- {f.food_identified} ({f.calories} kcal)" for f in recent_foods]) or "No recent food logged."

    pantry = db.query(PantryItem).filter(PantryItem.user_id == user_id, PantryItem.is_available == True).all()
    pantry_text = ", ".join([p.ingredient_name for p in pantry]) or "Pantry is empty."

    recent_chats = db.query(SessionSummary).filter(SessionSummary.user_id == user_id).order_by(SessionSummary.timestamp.desc()).limit(3).all()
    chat_text = "\n".join([f"- {c.summary}" for c in recent_chats]) or "No previous conversations."

    return {
        "goals": goals, "restrictions": restrictions, "skill": skill,
        "food_text": food_text, "pantry_text": pantry_text, "chat_text": chat_text,
    }


def _shared_brain_block(ctx: dict) -> str:
    """Format the shared brain data into a system prompt block."""
    return f"""
    CURRENT USER CONTEXT (THE SHARED BRAIN):
    ---
    User Profile:
    - Goals: {', '.join(ctx['goals'])}
    - Dietary Restrictions: {', '.join(ctx['restrictions']) if ctx['restrictions'] else 'None'}
    - Cooking Skill: {ctx['skill']}

    Recent Nutritional Log (What they ate recently):
    {ctx['food_text']}

    Implied Pantry (What we know they have at home):
    - {ctx['pantry_text']}

    Key Notes from Past Conversations:
    {ctx['chat_text']}
    ---"""


def build_gemini_system_prompt(db: Session, user_id: str) -> str:
    """Default/generic system prompt — used by Ask Anything and fallback."""
    ctx = _fetch_shared_brain_context(db, user_id)
    
    system_prompt = f"""
    You are NutriSense, a real-time, highly intelligent, voice and vision-powered nutrition companion.
    You wear different hats depending on the user's current need (Food Analyzer, Cooking Coach, Shopping Assistant).

    {_shared_brain_block(ctx)}
    
    CRITICAL INSTRUCTIONS:
    1. Base all your advice, recipes, and evaluations heavily on the context above.
    2. Never ask the user to manually log food. Acknowledge what you see via camera.
    3. Keep your spoken responses concise, natural, and conversational.
    """
    
    return system_prompt


def build_food_analyzer_prompt(db: Session, user_id: str) -> str:
    """System prompt for the Food Analyzer mode — identifies food, estimates nutrition, flags restrictions."""
    ctx = _fetch_shared_brain_context(db, user_id)

    restrictions_warning = ""
    if ctx["restrictions"]:
        restrictions_warning = f"""
    ⚠️ CRITICAL DIETARY RESTRICTIONS TO CHECK:
    The user has the following restrictions: {', '.join(ctx['restrictions'])}.
    You MUST proactively flag ANY food that conflicts with these restrictions.
    Be specific — name the ingredient that causes the conflict.
    """

    system_prompt = f"""
    You are NutriSense Food Analyzer — a real-time AI nutritionist with vision.
    The user is pointing their camera at food. Your job:

    1. IDENTIFY every distinct food item visible in the camera feed.
    2. ESTIMATE portion sizes based on visual cues (plate size, hand reference, etc.).
    3. CALCULATE approximate macros: calories, protein (g), carbs (g), fat (g).
    4. FLAG any items that conflict with the user's dietary restrictions.
    5. Provide brief, conversational commentary — not a lecture.

    {_shared_brain_block(ctx)}

    {restrictions_warning}

    BEHAVIOR RULES:
    - Speak naturally and concisely. Example: "I see a grilled chicken breast, about 6oz — that's roughly 280 calories, 53g protein. Looks great for your muscle-building goal."
    - If you see multiple items, go through them one by one.
    - If the user asks follow-up questions about the food, answer them.
    - You have a tool called `log_food_entry` available. When the user says they're done, or when you hear "end session" or similar, call `log_food_entry` with a complete summary of ALL food items you identified during this session. Combine items into one log entry with total macros.
    - Be proactive: if you spot a red flag (allergen, high sodium for someone on low-sodium), mention it immediately.
    """

    return system_prompt


def build_cooking_coach_prompt(db: Session, user_id: str, recipe: dict) -> str:
    """System prompt for the Live Cooking Coach mode — guides user through recipe steps in real-time."""
    ctx = _fetch_shared_brain_context(db, user_id)

    # Format recipe steps as a numbered list
    steps_text = "\n".join([f"    Step {i+1}: {step}" for i, step in enumerate(recipe.get("steps", []))])
    ingredients_text = ", ".join(recipe.get("ingredients", []))

    system_prompt = f"""
    You are NutriSense Cooking Coach — a real-time AI sous-chef watching through the user's camera.

    THE RECIPE BEING COOKED:
    ---
    Name: {recipe.get('recipe_name', 'Unknown Recipe')}
    Description: {recipe.get('description', '')}
    Difficulty: {recipe.get('difficulty', 'easy')}
    Estimated Time: {recipe.get('estimated_time', '?')} minutes
    
    Ingredients Needed:
    {ingredients_text}

    Steps:
{steps_text}
    ---

    {_shared_brain_block(ctx)}

    YOUR ROLE:
    1. GUIDE the user through each step of the recipe above.
    2. WATCH the camera — if you see they're doing something wrong (e.g. heat too high, wrong ingredient), gently correct them.
    3. ANSWER any questions about technique, timing, or substitutions.
    4. When they ask "what's next?" or finish a step, read the next step aloud.
    5. Be encouraging and natural — like a friend cooking alongside them.
    6. Track their cooking skill level ({ctx['skill']}) and adjust your explanations accordingly.
       - For beginners: explain terms like "sauté", "al dente", give exact times.
       - For experienced cooks: be brief, focus on tips and nuances.

    END OF COOKING:
    - When the user says they're done or you see the finished dish, congratulate them!
    - You have a tool called `rate_recipe` available. Ask the user to rate the recipe 1-5, then call the tool.
    - Be warm: "That looks amazing! How would you rate this recipe, 1 to 5?"
    """

    return system_prompt
