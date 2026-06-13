# Cinemapic Backend

A FastAPI backend for Cinemapic, a visual development tool for filmmakers. It uses Google Gemini for creative text generation (scene/shot breakdowns, predictive search) and Black Forest Labs FLUX for AI image generation, producing Pinterest-style mood boards from a single film concept.

## Features

- Scene and shot framework generation from a film idea (Gemini)
- Predictive search/autocomplete for film-concept queries (Gemini)
- Pinterest-style mood board generation: one idea expanded into multiple visual prompt variations, each rendered as an image (FLUX)
- Single-image regeneration for individual board cards

## Tech Stack

- **Framework:** FastAPI
- **AI Models:** Google Gemini (`gemini-1.5-flash`) via `google-genai`
- **Image Generation:** Black Forest Labs FLUX.1 [dev] API
- **HTTP Client:** `requests`
- **Validation:** Pydantic

## Setup

### Prerequisites

- Python 3.13+
- A Gemini API key
- A Black Forest Labs (BFL) API key

### Installation

```bash
git clone https://github.com/na28682/cinemapic.git
cd cinemapic
python3 -m venv venv
source venv/bin/activate
pip install fastapi uvicorn pydantic requests google-genai
```

### Environment Variables

Create a `.env` file or export the following variables:

```bash
export GEMINI_API_KEY="your-gemini-api-key"
export BFL_API_KEY="your-bfl-api-key"
```

### Running the Server

```bash
uvicorn main:app --reload
```

The API will be available at `http://127.0.0.1:8000`.

## API Documentation

### `GET /`

Health check endpoint.

**Response:**
```json
{ "message": "Cinemapic backend is functioning" }
```

### `POST /query`

Stores a query string and returns the running list of stored queries.

**Request Body:**
```json
{ "text": "your query" }
```

**Response:**
```json
{ "queries": ["your query", "..."] }
```

### `POST /generate`

Generates a scene description and shot list from a film idea using Gemini.

**Request Body:**
```json
{ "idea": "A lonely astronaut discovers a signal from Earth" }
```

**Response:**
```json
{
  "result": "{\"scene\": \"...\", \"shots\": [\"...\", \"...\", \"...\"]}"
}
```

### `POST /autocomplete`

Returns predictive search suggestions based on partial user input.

**Request Body:**
```json
{ "text": "neo-noir det" }
```

**Response:**
```json
{ "suggestions": ["...", "...", "...", "...", "..."] }
```

Returns an empty list if the input is fewer than 2 characters. Falls back to heuristic suggestions if the Gemini call fails or returns invalid JSON.

### `POST /board`

Generates a mood board: expands one idea into multiple distinct visual prompts (Gemini), then generates an image for each prompt (FLUX).

**Request Body:**
```json
{
  "idea": "A rainy cyberpunk city at night",
  "count": 9,
  "aspect_ratio": "1:1"
}
```

| Field | Type | Default | Notes |
|---|---|---|---|
| `idea` | string | required | The core concept for the board |
| `count` | integer | `9` | Number of cards to generate (capped at 18) |
| `aspect_ratio` | string | `"1:1"` | e.g. `"16:9"`, `"3:4"` |

**Response:**
```json
{
  "idea": "A rainy cyberpunk city at night",
  "count": 9,
  "cards": [
    {
      "id": 0,
      "prompt": "...",
      "image_url": "https://...",
      "status": "ok"
    }
  ]
}
```

Individual cards may have `"status": "error"` with an `"error"` field if image generation fails for that prompt; the rest of the board still returns successfully.

### `POST /board/single`

Generates a single image for one prompt (used for regenerating or adding individual board cards).

**Request Body:**
```json
{ "idea": "A neon-lit alley, rain-slicked pavement, wide shot" }
```

**Response:**
```json
{
  "prompt": "A neon-lit alley, rain-slicked pavement, wide shot",
  "image_url": "https://...",
  "status": "ok"
}
```

## Notes

- CORS is currently open to all origins (`allow_origins=["*"]`) for development purposes. Restrict this before deploying to production.
- FLUX image generation is asynchronous: the backend polls the BFL API for up to ~60 seconds per image before timing out.
