from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

queries = []

class QueryRequest(BaseModel):
    text: str

@app.get("/")
def root():
    return {"message": "Cinemapic backend is working"}

@app.post("/query")
def create_query(request: QueryRequest):
    queries.append(request.text)
    return {"queries": queries}

class GenerateRequest(BaseModel):
    idea:str
    @app.post("/generate")