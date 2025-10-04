from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import os
from dotenv import load_dotenv
from src.kg_builder import NASAPublicationKG
from src.graphrag_query import GraphRAGQuery

load_dotenv()

app = FastAPI(title="NASA Bioscience Knowledge Graph API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

kg = NASAPublicationKG(
    neo4j_uri=os.getenv("NEO4J_URI"),
    neo4j_user=os.getenv("NEO4J_USER"),
    neo4j_password=os.getenv("NEO4J_PASSWORD")
)

query_engine = GraphRAGQuery(kg)

class QueryRequest(BaseModel):
    question: str
    top_k: Optional[int] = 5

@app.get("/")
def root():
    return {"message": "NASA Bioscience Knowledge Graph API"}

@app.post("/query")
async def query(request: QueryRequest):
    """Answer natural language queries"""
    try:
        result = query_engine.query_with_reasoning(request.question)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/graph-stats")
async def graph_stats():
    """Get knowledge graph statistics"""
    with kg.driver.session() as session:
        stats = session.run("""
            MATCH (p:Publication) WITH count(p) as pub_count
            MATCH (e:Entity) WITH pub_count, count(e) as entity_count
            MATCH ()-[r:RELATES_TO]->() WITH pub_count, entity_count, count(r) as rel_count
            RETURN pub_count, entity_count, rel_count
        """).single()
        
        return dict(stats)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)