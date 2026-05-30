from fastapi import FastAPI
from pydantic import BaseModel
from google import genai
from fastapi.middleware.cors import CORSMiddleware
import os

client = genai.Client(
    api_key=os.getenv("GEMINI_API_KEY")
)

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # dev only
    allow_methods=["*"],
    allow_headers=["*"],)

class Request(BaseModel):
    idea: str

queries = []

class QueryRequest(BaseModel):
    text:str

class GenerateRequest(BaseModel):
    idea:str

@app.get("/")
def root():
    return {"message": "Cinemapic backend is functioning"}

@app.post("/query")
def create_query(request: QueryRequest):
    queries.append(request.text)
    return {"queries": queries}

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