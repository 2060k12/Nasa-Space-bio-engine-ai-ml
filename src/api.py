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

# Configure CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],  # React dev servers
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize once at startup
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
    return {
        "message": "NASA Bioscience Knowledge Graph API",
        "version": "1.0",
        "endpoints": ["/query", "/graph-stats", "/publications", "/entities", "/search"]
    }

@app.post("/query")
async def query(request: QueryRequest):
    """Answer natural language queries with GraphRAG"""
    try:
        result = query_engine.query_with_reasoning(request.question)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/graph-stats")
async def graph_stats():
    """Get knowledge graph statistics"""
    try:
        with kg.driver.session() as session:
            stats = session.run("""
                MATCH (p:Publication) 
                WITH count(p) as pub_count
                MATCH (e:Entity) 
                WITH pub_count, count(e) as entity_count
                MATCH ()-[r:RELATES_TO]->() 
                WITH pub_count, entity_count, count(r) as rel_count
                RETURN pub_count, entity_count, rel_count
            """).single()
            
            return dict(stats) if stats else {"pub_count": 0, "entity_count": 0, "rel_count": 0}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/publications")
async def get_publications(limit: int = 20):
    """Get list of publications"""
    try:
        with kg.driver.session() as session:
            result = session.run("""
                MATCH (p:Publication)
                RETURN p.id as id, p.title as title, p.abstract as abstract, 
                       p.link as link, p.keywords as keywords
                LIMIT $limit
            """, limit=limit)
            
            return [dict(record) for record in result]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/entities")
async def get_entities(entity_type: Optional[str] = None, limit: int = 50):
    """Get entities, optionally filtered by type"""
    try:
        with kg.driver.session() as session:
            if entity_type:
                query = """
                    MATCH (e:Entity {type: $entity_type})
                    RETURN e.name as name, e.type as type
                    LIMIT $limit
                """
                result = session.run(query, entity_type=entity_type, limit=limit)
            else:
                query = """
                    MATCH (e:Entity)
                    RETURN e.name as name, e.type as type
                    LIMIT $limit
                """
                result = session.run(query, limit=limit)
            
            return [dict(record) for record in result]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/entity-types")
async def get_entity_types():
    """Get distribution of entity types"""
    try:
        with kg.driver.session() as session:
            result = session.run("""
                MATCH (e:Entity)
                RETURN e.type as type, count(*) as count
                ORDER BY count DESC
            """)
            
            return [dict(record) for record in result]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/entity/{entity_name}")
async def get_entity_details(entity_name: str):
    """Get detailed information about a specific entity"""
    try:
        with kg.driver.session() as session:
            # Get entity info
            entity_result = session.run("""
                MATCH (e:Entity {name: $name})
                RETURN e.name as name, e.type as type
            """, name=entity_name).single()
            
            if not entity_result:
                raise HTTPException(status_code=404, detail="Entity not found")
            
            # Get related entities
            related_result = session.run("""
                MATCH (e:Entity {name: $name})-[r:RELATES_TO]-(related:Entity)
                RETURN related.name as name, related.type as type, 
                       type(r) as relationship, r.type as rel_type
                LIMIT 20
            """, name=entity_name)
            
            # Get publications mentioning this entity
            pub_result = session.run("""
                MATCH (p:Publication)-[:MENTIONS]->(e:Entity {name: $name})
                RETURN p.title as title, p.link as link
                LIMIT 10
            """, name=entity_name)
            
            return {
                "entity": dict(entity_result),
                "related": [dict(r) for r in related_result],
                "publications": [dict(p) for p in pub_result]
            }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/graph-data")
async def get_graph_data(limit: int = 100):
    """Get graph data for visualization (nodes and edges)"""
    try:
        with kg.driver.session() as session:
            # Get nodes
            nodes_result = session.run("""
                MATCH (e:Entity)
                RETURN e.name as id, e.name as label, e.type as type
                LIMIT $limit
            """, limit=limit)
            
            nodes = [dict(record) for record in nodes_result]
            
            # Get edges
            edges_result = session.run("""
                MATCH (e1:Entity)-[r:RELATES_TO]->(e2:Entity)
                WHERE e1.name IN $node_names AND e2.name IN $node_names
                RETURN e1.name as source, e2.name as target, r.type as type
            """, node_names=[n['id'] for n in nodes])
            
            edges = [dict(record) for record in edges_result]
            
            return {"nodes": nodes, "edges": edges}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/search")
async def search(q: str, limit: int = 10):
    """Search publications and entities by keyword"""
    try:
        with kg.driver.session() as session:
            # Search publications
            pub_result = session.run("""
                MATCH (p:Publication)
                WHERE toLower(p.title) CONTAINS toLower($query) 
                   OR toLower(p.abstract) CONTAINS toLower($query)
                RETURN 'publication' as type, p.id as id, p.title as title, 
                       p.abstract as description
                LIMIT $limit
            """, query=q, limit=limit)
            
            # Search entities
            entity_result = session.run("""
                MATCH (e:Entity)
                WHERE toLower(e.name) CONTAINS toLower($query)
                RETURN 'entity' as type, e.name as id, e.name as title, 
                       e.type as description
                LIMIT $limit
            """, query=q, limit=limit)
            
            results = [dict(r) for r in pub_result] + [dict(r) for r in entity_result]
            return results
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)