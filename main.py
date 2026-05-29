from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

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
    return {
        "scene": "A man sits at a court with his defendants and jury next to him",
        "shots": [
            "Wide shot of courtroom",
            "Close-up of character's eyes",
            "Tracking shot through the courtroom table"
        ]
    }