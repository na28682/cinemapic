import os
import time
import base64
import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from google import genai
from fastapi.middleware.cors import CORSMiddleware

# ── Clients ──────────────────────────────────────────────────────────────
client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

BFL_API_KEY = os.getenv("BFL_API_KEY")  # Black Forest Labs (FLUX) API key
BFL_BASE_URL = "https://api.bfl.ml"

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # dev only
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Models ───────────────────────────────────────────────────────────────
class QueryRequest(BaseModel):
    text: str


class GenerateRequest(BaseModel):
    idea: str


class BoardRequest(BaseModel):
    idea: str
    count: int = 9  # how many board cards / images to generate
    aspect_ratio: str = "1:1"  # default Pinterest-ish square, can be "16:9", "3:4", etc.


class AutocompleteRequest(BaseModel):
    text: str


queries = []


@app.get("/")
def root():
    return {"message": "Cinemapic backend is functioning"}


@app.post("/query")
def create_query(request: QueryRequest):
    queries.append(request.text)
    return {"queries": queries}


# ── Existing: scene/shot framework generation (Gemini) ─────────────────────
@app.post("/generate")
def generate_scene(request: GenerateRequest):
    response = client.models.generate_content(
        model="gemini-1.5-flash",
        contents=f"""
You are a film director assistant.

Return ONLY valid JSON in this format:

{{
  "scene": "...",
  "shots": ["...", "...", "..."]
}}

Idea: {request.idea}
"""
    )

    return {
        "result": response.text
    }


# ── NEW: Predictive search / autocomplete ───────────────────────────────────
@app.post("/autocomplete")
def autocomplete(request: AutocompleteRequest):
    """
    Returns a list of short predicted query completions/suggestions based on
    partial user input, for the predictive search dropdown.
    """
    partial = request.text.strip()
    if len(partial) < 2:
        return {"suggestions": []}

    prompt = f"""
You are a predictive search engine for a filmmaker's visual development tool.
Given the partial input below, suggest 5 short, evocative film-concept search
queries that complete or extend the user's idea. Each should be a single
phrase a filmmaker might search, mixing genres, directors, eras, and visual
styles.

Return ONLY a JSON array of 5 strings, nothing else.

Partial input: "{partial}"
"""

    try:
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt
        )
        text = response.text.strip()
        # Strip accidental markdown fences
        if text.startswith("```"):
            text = text.strip("`")
            text = text.replace("json", "", 1).strip()

        import json
        suggestions = json.loads(text)
        if not isinstance(suggestions, list):
            suggestions = []
    except Exception:
        # Fallback: simple heuristic suggestions
        suggestions = [
            f"{partial} — neo-noir thriller",
            f"{partial} in a Wes Anderson style",
            f"{partial}, shot on 35mm film",
            f"{partial} — apocalyptic future setting",
            f"{partial} with golden hour lighting",
        ]

    return {"suggestions": suggestions[:5]}


# ── NEW: Pinterest-style board generation using FLUX (Black Forest Labs) ────
def _generate_prompt_variations(idea: str, count: int) -> list[str]:
    """
    Use Gemini to expand a single idea into N distinct visual prompt
    variations (different angles, lighting, color, framing) so the board
    feels like a real mood-board of possibilities.
    """
    prompt = f"""
You are a visual development assistant for filmmakers. A user gave this
concept: "{idea}"

Generate {count} distinct, highly detailed image-generation prompts that
explore different visual interpretations of this concept — vary camera
angle, lighting, color palette, composition, time of day, and mood. Each
prompt should be self-contained and suitable for an AI image generator,
written in a cinematic, descriptive style (1-2 sentences).

Return ONLY a JSON array of {count} strings, nothing else.
"""

    try:
        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt
        )
        text = response.text.strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text.replace("json", "", 1).strip()

        import json
        variations = json.loads(text)
        if not isinstance(variations, list) or len(variations) == 0:
            raise ValueError("bad format")
    except Exception:
        # Fallback: simple manual variations
        styles = [
            "wide establishing shot, golden hour lighting",
            "close-up, dramatic shadows, high contrast",
            "aerial view, desaturated cool tones",
            "low angle, anamorphic lens flare",
            "night scene, neon-lit color grade",
            "macro detail shot, shallow depth of field",
            "symmetrical composition, muted earth tones",
            "over-the-shoulder framing, soft natural light",
            "wide angle, dramatic storm lighting",
        ]
        variations = [f"{idea}, {styles[i % len(styles)]}" for i in range(count)]

    return variations[:count]


def _flux_generate_image(prompt: str, aspect_ratio: str = "1:1") -> str:
    """
    Calls the Black Forest Labs FLUX API to generate an image from a prompt.
    Returns a base64 data URL (or hosted image URL) for the result.
    Uses FLUX.1 [dev] via the async request/poll pattern.
    """
    if not BFL_API_KEY:
        raise HTTPException(status_code=500, detail="BFL_API_KEY not configured")

    headers = {
        "accept": "application/json",
        "x-key": BFL_API_KEY,
        "Content-Type": "application/json",
    }

    payload = {
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "output_format": "jpeg",
    }

    # Submit generation request
    resp = requests.post(f"{BFL_BASE_URL}/v1/flux-dev", json=payload, headers=headers, timeout=30)
    resp.raise_for_status()
    request_id = resp.json()["id"]

    # Poll for result
    for _ in range(60):  # up to ~60s
        time.sleep(1)
        poll = requests.get(
            f"{BFL_BASE_URL}/v1/get_result",
            params={"id": request_id},
            headers=headers,
            timeout=30,
        )
        poll.raise_for_status()
        data = poll.json()

        if data["status"] == "Ready":
            return data["result"]["sample"]  # hosted image URL
        if data["status"] in ("Error", "Failed", "Content Moderated", "Request Moderated"):
            raise HTTPException(status_code=502, detail=f"FLUX generation failed: {data['status']}")

    raise HTTPException(status_code=504, detail="FLUX generation timed out")


@app.post("/board")
def generate_board(request: BoardRequest):
    """
    Generates a Pinterest-style board: one user idea -> N distinct prompt
    variations -> N images generated via Black Forest Labs FLUX, plus a
    short title/caption for each card.
    """
    idea = request.idea.strip()
    count = max(1, min(request.count, 18))  # cap to keep things sane
    aspect_ratio = request.aspect_ratio

    prompt_variations = _generate_prompt_variations(idea, count)

    cards = []
    for i, p in enumerate(prompt_variations):
        try:
            image_url = _flux_generate_image(p, aspect_ratio=aspect_ratio)
            cards.append({
                "id": i,
                "prompt": p,
                "image_url": image_url,
                "status": "ok",
            })
        except HTTPException as e:
            cards.append({
                "id": i,
                "prompt": p,
                "image_url": None,
                "status": "error",
                "error": e.detail,
            })
        except Exception as e:
            cards.append({
                "id": i,
                "prompt": p,
                "image_url": None,
                "status": "error",
                "error": str(e),
            })

    return {
        "idea": idea,
        "count": len(cards),
        "cards": cards,
    }


@app.post("/board/single")
def generate_single_card(request: GenerateRequest):
    """
    Generate a single additional image for the board (used for 'load more'
    or regenerating one card) from a specific prompt/idea string.
    """
    image_url = _flux_generate_image(request.idea, aspect_ratio="1:1")
    return {"prompt": request.idea, "image_url": image_url, "status": "ok"}
