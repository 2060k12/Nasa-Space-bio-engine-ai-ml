An AI-powered knowledge graph and query system for exploring 608 NASA bioscience publications using GraphRAG (Graph Retrieval-Augmented Generation) and local LLMs.OverviewThis project builds an interactive knowledge graph from NASA's space biology research publications, enabling researchers, mission planners, and scientists to:

Query scientific findings using natural language
Identify research gaps and areas of scientific consensus
Explore relationships between biological entities, experimental conditions, and physiological effects
Generate actionable insights for space mission planning

Key Features
GraphRAG Implementation: Combines semantic search with graph traversal for enhanced query accuracy
Local LLM Processing: Uses Ollama (llama3.2:3b) for entity extraction and question answering - completely free
Knowledge Graph: Neo4j database storing publications, entities (genes, organisms, conditions, effects), and their relationships
REST API: FastAPI backend for integration with dashboards and applications
Zero OpenAI Cost: Runs entirely on local models

Architecture

┌─────────────┐
│Publications │
│   (JSON)    │
└──────┬──────┘
       │
       v
┌──────────────┐      ┌─────────────┐
│   Ollama     │─────▶│   Neo4j     │
│  (LLM/Embed) │      │   (Graph)   │
└──────────────┘      └──────┬──────┘
                             │
                             v
                      ┌──────────────┐
                      │  GraphRAG    │
                      │    Query     │
                      └──────┬───────┘
                             │
                             v
                      ┌──────────────┐
                      │  FastAPI     │
                      │  (REST API)  │
                      └──────────────┘
                      
Tech StackBackend:

Python 3.11
LangChain & LangChain-Community
Ollama (llama3.2:3b for inference, nomic-embed-text for embeddings)
Neo4j (graph database)
FastAPI (REST API)
Key Dependencies:

neo4j - Graph database driver
langchain-community - LLM framework
sentence-transformers - Embedding models
fastapi - API framework
networkx - Graph analysis
InstallationPrerequisites

Python 3.11
Neo4j Desktop or Docker
Ollama
Setup
Clone the repository

bashgit clone <your-repo-url>
cd nasa-bioscience-kg
Create virtual environment

bashpython3.11 -m venv venv
source venv/bin/activate  # On Mac/Linux
Install dependencies

bashpip install -r requirements.txt
Install and configure Ollama

bashbrew install ollama
ollama serve  # Keep this running in a separate terminal
ollama pull llama3.2:3b
ollama pull nomic-embed-text
Install and start Neo4j


Download Neo4j Desktop from https://neo4j.com/download/
Create a new database project
Start the database and note your password

Configure environment variables
Create .env file:

envNEO4J_URI=bolt://127.0.0.1:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_passwordUsageBuild Knowledge GraphProcess publications and create the knowledge graph:bashpython main.pyThis will:

Extract entities (genes, organisms, conditions, effects) from publications
Identify relationships between entities
Build a queryable graph in Neo4j
Processing time: ~5-10 minutes for 10 publicationsQuery the Knowledge GraphStart the API server:
bashpython src/api.pyAPI will be available at http://localhost:8000Example queries:bash# Natural language query
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What are the effects of microgravity on bone density?"}'

# Get graph statistics
curl http://localhost:8000/graph-statsVisualize the GraphOpen Neo4j Browser at http://localhost:7474Example Cypher queries:
cypher// View all publications
MATCH (p:Publication) RETURN p LIMIT 25

// Find entities related to microgravity
MATCH (e:Entity {name: "microgravity"})-[r]-(connected)
RETURN e, r, connected

// Find research on bone loss
MATCH (p:Publication)-[:MENTIONS]->(e:Entity)
WHERE e.name CONTAINS "bone"
RETURN p.title, e.nameProject Structurenasa-bioscience-kg/
├── src/
│   ├── __init__.py
│   ├── kg_builder.py       # Knowledge graph construction
│   ├── graphrag_query.py   # Query engine with GraphRAG
│   └── api.py              # FastAPI REST endpoints
├── data/
│   └── message.txt         # NASA publications (JSON)
├── main.py                 # Build knowledge graph
├── test_neo4j.py          # Test database connection
├── requirements.txt        # Python dependencies
└── .env                   # Configuration (not committed)

API Endpoints
GET / - Health check
POST /query - Natural language query
GET /graph-stats - Knowledge graph statistics
GET /entity-types - Distribution of entity types