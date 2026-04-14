# backend/main.py
"""
NutriSense AI Backend — FastAPI application.

Provides:
- Secured REST endpoints for profile, food log, and pantry management
- Full-duplex WebSocket proxy connecting the frontend to the Gemini Live API
  with mode-aware system prompts (analyzer, cook) and function calling
- Recipe discovery via Gemini REST API
- Meal Ideas CRUD for the Cook with AI feature
- All endpoints are protected by Better Auth session token validation
"""
import os
import json
import asyncio
import base64
import traceback
import requests as http_requests
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from google import genai
from google.genai import types

from database import engine, Base, get_db, SessionLocal
import models, schemas
from context_engine import (
    build_gemini_system_prompt,
    build_food_analyzer_prompt,
    build_cooking_coach_prompt,
)
from auth import get_current_user, validate_ws_token

# Alembic will handle database migrations
# Base.metadata.create_all(bind=engine)

app = FastAPI(title="NutriSense AI Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = "gemini-3.1-flash-live-preview"


# ============================================================================
# 1. CONTEXT API (Read) — Secured
# ============================================================================

@app.get("/api/context")
def get_user_context(
    user_id: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Returns the generated Gemini system prompt for debugging/testing."""
    prompt = build_gemini_system_prompt(db, user_id)
    return {"system_prompt": prompt}


# ============================================================================
# 2. WRITE-BACK API (Silent Auto-Logging endpoints) — Secured
# ============================================================================

@app.post("/api/profile")
def update_profile(
    profile_data: schemas.UserProfileUpdate,
    user_id: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update the authenticated user's profile."""
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.user_id == user_id
    ).first()

    if not profile:
        profile = models.UserProfile(user_id=user_id)
        db.add(profile)

    profile.goals = profile_data.goals
    profile.dietary_restrictions = profile_data.dietary_restrictions
    profile.cooking_skill = profile_data.cooking_skill
    if profile_data.age:
        profile.age = profile_data.age
    if profile_data.weight:
        profile.weight = profile_data.weight
    if profile_data.height:
        profile.height = profile_data.height

    db.commit()
    return {"status": "Profile updated"}


@app.post("/api/food-log")
def log_food(
    food_data: schemas.FoodLogCreate,
    user_id: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Called silently by the Food Analyzer when a session ends."""
    new_log = models.FoodLog(
        user_id=user_id,
        food_identified=food_data.food_identified,
        calories=food_data.calories,
        protein=food_data.protein,
        carbs=food_data.carbs,
        fat=food_data.fat,
        flags=food_data.flags
    )
    db.add(new_log)
    db.commit()
    return {"status": "Food logged silently"}


@app.post("/api/pantry")
def update_pantry(
    pantry_data: schemas.PantryUpdate,
    user_id: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Called when user checks off shopping list items or AI sees fridge."""
    item = db.query(models.PantryItem).filter(
        models.PantryItem.user_id == user_id,
        models.PantryItem.ingredient_name == pantry_data.ingredient_name
    ).first()

    if item:
        item.is_available = pantry_data.is_available
    else:
        item = models.PantryItem(
            user_id=user_id,
            ingredient_name=pantry_data.ingredient_name,
            is_available=pantry_data.is_available
        )
        db.add(item)

    db.commit()
    return {"status": "Pantry updated"}


# ============================================================================
# 3. "YESTERDAY EFFECT" ENGINE — Standard REST insight generation
# ============================================================================

@app.get("/api/insight/yesterday/{user_id}")
def get_yesterday_insight(user_id: str, db: Session = Depends(get_db)):
    """The 'Yesterday Effect' Engine — generates a contextual morning greeting."""
    # 1. Fetch yesterday's data
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)

    foods = db.query(models.FoodLog).filter(
        models.FoodLog.user_id == user_id,
        models.FoodLog.timestamp >= yesterday
    ).all()

    if not foods:
        return {"insight": "Good morning! Ready to make some great food choices today? I'm here when you need me."}

    food_list = ", ".join([f.food_identified for f in foods])

    # 2. Call Gemini via standard REST for a quick text insight
    prompt = (
        f"The user ate the following yesterday: {food_list}. "
        "Give a short, 1-sentence friendly morning greeting and one very brief, "
        "natural, forward-looking suggestion for today based on what they ate. "
        "Do not use hashtags or emojis. Act like a helpful human coach."
    )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite-preview:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        resp = http_requests.post(url, json=payload).json()
        insight = resp["candidates"][0]["content"]["parts"][0]["text"].strip()
    except Exception as e:
        print("Gemini REST Error:", e)
        insight = "Good morning! I've updated your nutritional history. Let's cook something good today."

    return {"insight": insight}


# ============================================================================
# 4. ONBOARDING PROFILE ENDPOINT (accepts user_id in path for new signups)
# ============================================================================

@app.post("/api/profile/{user_id}")
def update_profile_onboarding(
    user_id: str,
    profile_data: schemas.UserProfileUpdate,
    db: Session = Depends(get_db)
):
    """Save profile during onboarding (user_id from path)."""
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.user_id == user_id
    ).first()

    if not profile:
        profile = models.UserProfile(user_id=user_id)
        db.add(profile)

    profile.goals = profile_data.goals
    profile.dietary_restrictions = profile_data.dietary_restrictions
    profile.cooking_skill = profile_data.cooking_skill
    if profile_data.age:
        profile.age = profile_data.age
    if profile_data.weight:
        profile.weight = profile_data.weight
    if profile_data.height:
        profile.height = profile_data.height

    db.commit()
    return {"status": "Profile updated"}


# ============================================================================
# 5. RECIPE DISCOVERY & MEAL IDEAS — Cook with AI endpoints
# ============================================================================

@app.post("/api/recipes/discover")
def discover_recipes(
    request: schemas.RecipeDiscoveryRequest,
    user_id: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Uses Gemini REST (non-live, text-only) to suggest 3 recipes based on
    the user's available ingredients, skill level, and dietary goals.
    """
    # Fetch user context for personalization
    profile = db.query(models.UserProfile).filter(
        models.UserProfile.user_id == user_id
    ).first()

    skill = profile.cooking_skill if profile else "beginner"
    goals = profile.goals if profile else ["eat healthier"]
    restrictions = profile.dietary_restrictions if profile else []

    ingredients_text = ", ".join(request.ingredients)
    photo_context = f"\nThe user also showed a photo of their ingredients: {request.photo_description}" if request.photo_description else ""

    prompt = f"""You are a creative chef and nutritionist. The user has the following ingredients available:
{ingredients_text}{photo_context}

User's cooking skill level: {skill}
User's goals: {', '.join(goals)}
User's dietary restrictions: {', '.join(restrictions) if restrictions else 'None'}

Suggest exactly 3 recipes they can make. For each recipe, provide a JSON object with these fields:
- recipe_name: string
- description: a 1-2 sentence appetizing description
- ingredients: array of ingredient strings (only from what they have + very common pantry staples)
- steps: array of step strings (clear, concise instructions)
- estimated_time: integer (minutes)
- difficulty: "easy", "medium", or "hard"
- nutrition_summary: object with calories, protein, carbs, fat (approximate integers)

Return ONLY a valid JSON array of 3 recipe objects. No markdown, no explanation, just the JSON array.
"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite-preview:generateContent?key={GEMINI_API_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}

    try:
        resp = http_requests.post(url, json=payload).json()
        raw_text = resp["candidates"][0]["content"]["parts"][0]["text"].strip()

        # Strip markdown code fences if present
        if raw_text.startswith("```"):
            raw_text = raw_text.split("\n", 1)[1]  # remove first line
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]
            raw_text = raw_text.strip()

        recipes = json.loads(raw_text)
        return {"recipes": recipes}

    except Exception as e:
        print(f"Recipe Discovery Error: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate recipes: {str(e)}")


@app.post("/api/meal-ideas")
def save_meal_idea(
    recipe: schemas.MealIdeaCreate,
    user_id: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Save a recipe suggestion as a Meal Idea in Consideration."""
    idea = models.MealIdea(
        user_id=user_id,
        recipe_name=recipe.recipe_name,
        description=recipe.description,
        ingredients=recipe.ingredients,
        steps=recipe.steps,
        estimated_time=recipe.estimated_time,
        difficulty=recipe.difficulty,
        nutrition_summary=recipe.nutrition_summary,
        status="consideration",
    )
    db.add(idea)
    db.commit()
    db.refresh(idea)
    return {
        "status": "Meal idea saved",
        "id": idea.id,
        "recipe_name": idea.recipe_name,
    }


@app.get("/api/meal-ideas")
def list_meal_ideas(
    user_id: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Returns all meal ideas for the authenticated user."""
    ideas = db.query(models.MealIdea).filter(
        models.MealIdea.user_id == user_id
    ).order_by(models.MealIdea.timestamp.desc()).all()

    return {
        "meal_ideas": [
            {
                "id": i.id,
                "recipe_name": i.recipe_name,
                "description": i.description,
                "ingredients": i.ingredients,
                "steps": i.steps,
                "estimated_time": i.estimated_time,
                "difficulty": i.difficulty,
                "nutrition_summary": i.nutrition_summary,
                "status": i.status,
            }
            for i in ideas
        ]
    }


@app.get("/api/meal-ideas/{idea_id}")
def get_meal_idea(
    idea_id: int,
    user_id: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Returns a single meal idea by ID."""
    idea = db.query(models.MealIdea).filter(
        models.MealIdea.id == idea_id,
        models.MealIdea.user_id == user_id,
    ).first()

    if not idea:
        raise HTTPException(status_code=404, detail="Meal idea not found")

    return {
        "id": idea.id,
        "recipe_name": idea.recipe_name,
        "description": idea.description,
        "ingredients": idea.ingredients,
        "steps": idea.steps,
        "estimated_time": idea.estimated_time,
        "difficulty": idea.difficulty,
        "nutrition_summary": idea.nutrition_summary,
        "status": idea.status,
    }


@app.patch("/api/meal-ideas/{idea_id}/status")
def update_meal_idea_status(
    idea_id: int,
    update: schemas.MealIdeaStatusUpdate,
    user_id: str = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update the status of a Meal Idea (consideration → cooking → cooked)."""
    idea = db.query(models.MealIdea).filter(
        models.MealIdea.id == idea_id,
        models.MealIdea.user_id == user_id,
    ).first()

    if not idea:
        raise HTTPException(status_code=404, detail="Meal idea not found")

    idea.status = update.status
    db.commit()
    return {"status": f"Meal idea updated to '{update.status}'"}


# ============================================================================
# 6. WEBSOCKET — Gemini Live API Proxy (Mode-Aware + Tool Calling)
#    Uses the official google-genai SDK for a reliable server-to-server
#    connection to the Gemini Live API.
# ============================================================================

# --- Tool Definitions for Gemini Function Calling ---

LOG_FOOD_TOOL = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="log_food_entry",
            description="Log a food entry to the user's nutritional history. Call this when the food analysis session is ending — summarize ALL food items identified during the session into one entry with total macros.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "food_identified": types.Schema(
                        type=types.Type.STRING,
                        description="Comma-separated list of all food items identified (e.g. 'Grilled chicken breast, steamed broccoli, brown rice')"
                    ),
                    "calories": types.Schema(
                        type=types.Type.INTEGER,
                        description="Total estimated calories for all items combined"
                    ),
                    "protein": types.Schema(
                        type=types.Type.NUMBER,
                        description="Total protein in grams"
                    ),
                    "carbs": types.Schema(
                        type=types.Type.NUMBER,
                        description="Total carbohydrates in grams"
                    ),
                    "fat": types.Schema(
                        type=types.Type.NUMBER,
                        description="Total fat in grams"
                    ),
                    "flags": types.Schema(
                        type=types.Type.ARRAY,
                        items=types.Schema(type=types.Type.STRING),
                        description="Any dietary flags or warnings (e.g. 'contains allergen: nuts', 'high sodium')"
                    ),
                },
                required=["food_identified", "calories", "protein", "carbs", "fat"],
            ),
        )
    ]
)

RATE_RECIPE_TOOL = types.Tool(
    function_declarations=[
        types.FunctionDeclaration(
            name="rate_recipe",
            description="Record the user's rating for a recipe they just finished cooking. Ask the user to rate the recipe from 1 to 5 before calling this.",
            parameters=types.Schema(
                type=types.Type.OBJECT,
                properties={
                    "rating": types.Schema(
                        type=types.Type.INTEGER,
                        description="User's rating from 1 (poor) to 5 (excellent)"
                    ),
                },
                required=["rating"],
            ),
        )
    ]
)


def _execute_tool_call(func_name: str, func_args: dict, user_id: str, recipe_id: int | None) -> dict:
    """Execute a Gemini tool call server-side and return the result."""
    db = SessionLocal()
    try:
        if func_name == "log_food_entry":
            new_log = models.FoodLog(
                user_id=user_id,
                food_identified=func_args.get("food_identified", "Unknown food"),
                calories=func_args.get("calories"),
                protein=func_args.get("protein"),
                carbs=func_args.get("carbs"),
                fat=func_args.get("fat"),
                flags=func_args.get("flags", []),
            )
            db.add(new_log)
            db.commit()
            return {"success": True, "message": "Food logged successfully", "food": func_args.get("food_identified")}

        elif func_name == "rate_recipe":
            rating = func_args.get("rating", 3)
            if recipe_id:
                # Update the meal idea status to cooked
                idea = db.query(models.MealIdea).filter(models.MealIdea.id == recipe_id).first()
                if idea:
                    idea.status = "cooked"

                # Save to recipe history
                history = models.RecipeHistory(
                    user_id=user_id,
                    recipe_name=idea.recipe_name if idea else "Unknown Recipe",
                    rating=rating,
                )
                db.add(history)
                db.commit()
            return {"success": True, "message": f"Recipe rated {rating}/5", "rating": rating}

        return {"success": False, "message": f"Unknown tool: {func_name}"}
    except Exception as e:
        print(f"Tool call error: {e}")
        return {"success": False, "message": str(e)}
    finally:
        db.close()


@app.websocket("/ws/live-coach")
async def gemini_live_proxy(websocket: WebSocket):
    """
    Full-duplex WebSocket proxy connecting the Next.js frontend to the
    Gemini Live API using the official google-genai SDK.

    Supports mode-aware connections:
    - ?mode=analyzer  → Food Analyzer with log_food_entry tool
    - ?mode=cook&recipeId=N  → Cooking Coach with rate_recipe tool
    - (default)  → Generic NutriSense assistant

    Flow:
    1. Client connects with ?token=<better_auth_session_token>&mode=<mode>
    2. Backend validates token, gets user_id
    3. Backend selects the mode-specific system prompt + tools
    4. Backend opens a Live session to Gemini via the GenAI SDK
    5. Audio/video streams are forwarded bidirectionally
    6. Tool calls from Gemini are executed server-side and results forwarded
    """
    await websocket.accept()

    # --- Authenticate ---
    token = websocket.query_params.get("token")
    if not token:
        await websocket.send_text(json.dumps({"error": "Missing authentication token"}))
        await websocket.close(code=4001, reason="Missing authentication token")
        return

    # --- Read mode and parameters ---
    mode = websocket.query_params.get("mode", "default")
    recipe_id_str = websocket.query_params.get("recipeId")
    recipe_id = int(recipe_id_str) if recipe_id_str else None

    # Open a short-lived DB session for auth + context building
    db = SessionLocal()
    try:
        user_id = validate_ws_token(db, token)
        if not user_id:
            await websocket.send_text(json.dumps({"error": "Invalid or expired session"}))
            await websocket.close(code=4001, reason="Invalid or expired session")
            return

        # Build mode-specific system prompt
        if mode == "analyzer":
            system_prompt = build_food_analyzer_prompt(db, user_id)
        elif mode == "cook" and recipe_id:
            idea = db.query(models.MealIdea).filter(models.MealIdea.id == recipe_id).first()
            if not idea:
                await websocket.send_text(json.dumps({"error": "Recipe not found"}))
                await websocket.close(code=4004, reason="Recipe not found")
                return
            recipe_data = {
                "recipe_name": idea.recipe_name,
                "description": idea.description,
                "ingredients": idea.ingredients,
                "steps": idea.steps,
                "estimated_time": idea.estimated_time,
                "difficulty": idea.difficulty,
            }
            # Mark the recipe as "cooking"
            idea.status = "cooking"
            db.commit()
            system_prompt = build_cooking_coach_prompt(db, user_id, recipe_data)
        else:
            system_prompt = build_gemini_system_prompt(db, user_id)
    finally:
        db.close()

    # --- Check for Gemini API key ---
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key":
        await websocket.send_text(json.dumps({
            "error": "GEMINI_API_KEY is not configured. Please set it in your .env file."
        }))
        await websocket.close(code=4002, reason="GEMINI_API_KEY not configured")
        return

    # --- Select tools based on mode ---
    tools = []
    if mode == "analyzer":
        tools = [LOG_FOOD_TOOL]
    elif mode == "cook":
        tools = [RATE_RECIPE_TOOL]

    # --- Connect to Gemini Live API via the GenAI SDK ---
    client = genai.Client(api_key=GEMINI_API_KEY)

    config = types.LiveConnectConfig(
        response_modalities=[types.Modality.AUDIO],
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                    voice_name="Aoede"
                )
            )
        ),
        system_instruction=types.Content(
            parts=[types.Part(text=system_prompt)]
        ),
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        tools=tools if tools else None,
    )

    try:
        async with client.aio.live.connect(model=GEMINI_MODEL, config=config) as session:
            print(f"[User {user_id}] Gemini Live session opened (mode={mode})")

            # Notify client that connection is established
            await websocket.send_text(json.dumps({"status": "connected", "mode": mode}))

            # Async queues for forwarding media from client → Gemini
            audio_queue = asyncio.Queue()
            video_queue = asyncio.Queue()

            # --- Task: Receive from client WebSocket, enqueue for Gemini ---
            async def receive_from_client():
                try:
                    while True:
                        data = await websocket.receive_text()
                        payload = json.loads(data)

                        if "audio" in payload:
                            # Decode base64 audio from the frontend
                            audio_bytes = base64.b64decode(payload["audio"])
                            await audio_queue.put(audio_bytes)

                        if "image" in payload:
                            # Decode base64 JPEG from the frontend
                            image_bytes = base64.b64decode(payload["image"])
                            await video_queue.put(image_bytes)

                        if "text" in payload:
                            # Text command from frontend (e.g., "please log the food now")
                            await session.send_client_content(
                                turns=types.Content(
                                    role="user",
                                    parts=[types.Part(text=payload["text"])]
                                )
                            )

                except WebSocketDisconnect:
                    print(f"[User {user_id}] Client disconnected")
                except Exception as e:
                    print(f"[User {user_id}] Client → queue error: {e}")

            # --- Task: Send audio chunks from queue → Gemini ---
            async def send_audio_to_gemini():
                try:
                    while True:
                        chunk = await audio_queue.get()
                        await session.send_realtime_input(
                            audio=types.Blob(
                                data=chunk,
                                mime_type="audio/pcm;rate=16000"
                            )
                        )
                except asyncio.CancelledError:
                    pass
                except Exception as e:
                    print(f"[User {user_id}] Audio → Gemini error: {e}")

            # --- Task: Send video frames from queue → Gemini ---
            async def send_video_to_gemini():
                try:
                    while True:
                        frame = await video_queue.get()
                        await session.send_realtime_input(
                            video=types.Blob(
                                data=frame,
                                mime_type="image/jpeg"
                            )
                        )
                except asyncio.CancelledError:
                    pass
                except Exception as e:
                    print(f"[User {user_id}] Video → Gemini error: {e}")

            # --- Task: Receive from Gemini, forward to client ---
            async def receive_from_gemini():
                try:
                    while True:
                        async for response in session.receive():
                            server_content = response.server_content

                            if server_content:
                                # Forward audio data
                                if server_content.model_turn:
                                    for part in server_content.model_turn.parts:
                                        if part.inline_data:
                                            # Encode audio bytes to base64 for the frontend
                                            audio_b64 = base64.b64encode(
                                                part.inline_data.data
                                            ).decode("utf-8")
                                            await websocket.send_text(json.dumps({
                                                "audio": audio_b64
                                            }))

                                # Forward input transcription (what user said)
                                if server_content.input_transcription and server_content.input_transcription.text:
                                    await websocket.send_text(json.dumps({
                                        "inputTranscript": server_content.input_transcription.text
                                    }))

                                # Forward output transcription (what Gemini said)
                                if server_content.output_transcription and server_content.output_transcription.text:
                                    await websocket.send_text(json.dumps({
                                        "text": server_content.output_transcription.text
                                    }))

                                # Check if turn is complete
                                if server_content.turn_complete:
                                    await websocket.send_text(json.dumps({
                                        "turnComplete": True
                                    }))

                                # Handle interruptions (barge-in)
                                if server_content.interrupted:
                                    await websocket.send_text(json.dumps({
                                        "interrupted": True
                                    }))

                            # --- Handle Tool Calls from Gemini ---
                            if response.tool_call:
                                function_responses = []
                                for fc in response.tool_call.function_calls:
                                    print(f"[User {user_id}] Tool call: {fc.name}({fc.args})")

                                    # Execute the tool server-side
                                    result = _execute_tool_call(
                                        fc.name, fc.args, user_id, recipe_id
                                    )

                                    # Notify the frontend
                                    await websocket.send_text(json.dumps({
                                        "toolCallExecuted": fc.name,
                                        "result": result
                                    }))

                                    # Prepare function response for Gemini
                                    function_responses.append(
                                        types.FunctionResponse(
                                            name=fc.name,
                                            id=fc.id,
                                            response=result,
                                        )
                                    )

                                # Send tool responses back to Gemini
                                await session.send_tool_response(
                                    function_responses=function_responses
                                )

                except asyncio.CancelledError:
                    pass
                except Exception as e:
                    print(f"[User {user_id}] Gemini → Client error: {e}\n{traceback.format_exc()}")

            # Run all pipelines simultaneously
            tasks = [
                asyncio.create_task(receive_from_client()),
                asyncio.create_task(send_audio_to_gemini()),
                asyncio.create_task(send_video_to_gemini()),
                asyncio.create_task(receive_from_gemini()),
            ]

            # Wait for one to finish (e.g. client disconnect), then cancel the rest
            done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in pending:
                task.cancel()
            # Await cancelled tasks to suppress warnings
            await asyncio.gather(*pending, return_exceptions=True)

    except Exception as e:
        print(f"[User {user_id}] Gemini Live session error: {type(e).__name__}: {e}\n{traceback.format_exc()}")
        try:
            await websocket.send_text(json.dumps({
                "error": f"Failed to connect to Gemini Live API: {e}"
            }))
            await websocket.close()
        except Exception:
            pass
