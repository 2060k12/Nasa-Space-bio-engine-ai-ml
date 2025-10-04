import json
import os
from typing import List, Dict, Any
from langchain_community.llms import Ollama
from langchain_community.embeddings import OllamaEmbeddings
from neo4j import GraphDatabase

class NASAPublicationKG:
    def __init__(self, neo4j_uri: str, neo4j_user: str, neo4j_password: str):
        self.driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_password))
        self.llm = Ollama(model="llama3.2:3b", temperature=0)
        self.embeddings = OllamaEmbeddings(model="nomic-embed-text")
        
    def close(self):
        self.driver.close()
    
    def extract_entities_relations(self, pub: Dict) -> Dict[str, Any]:
        """Extract entities and relationships using local LLM"""
        
        prompt = f"""Extract structured information from this research paper.

Title: {pub.get('title', '')[:200]}
Abstract: {pub.get('abstract', '')[:500]}

Extract and return ONLY valid JSON (no markdown, no extra text):
{{
  "entities": [
    {{"name": "microgravity", "type": "Condition"}},
    {{"name": "bone_loss", "type": "Effect"}}
  ],
  "relationships": [
    {{"source": "microgravity", "target": "bone_loss", "type": "CAUSES"}}
  ]
}}

Focus on: organisms, genes, conditions (microgravity/radiation), effects (bone loss/muscle atrophy), tissues."""

        try:
            response = self.llm.invoke(prompt)
            response = response.strip()
            if response.startswith("```"):
                response = response.split("```")[1]
                if response.startswith("json"):
                    response = response[4:]
            response = response.strip()
            
            return json.loads(response)
        except Exception as e:
            print(f"  Error extracting: {e}")
            return {"entities": [], "relationships": []}
    
    def create_graph_schema(self):
        """Create Neo4j schema"""
        with self.driver.session() as session:
            try:
                session.run("CREATE CONSTRAINT pub_id IF NOT EXISTS FOR (p:Publication) REQUIRE p.id IS UNIQUE")
                session.run("CREATE CONSTRAINT entity_key IF NOT EXISTS FOR (e:Entity) REQUIRE (e.name, e.type) IS UNIQUE")
            except:
                pass
    
    def load_publications(self, publications_file: str):
        """Load publications and build knowledge graph"""
        with open(publications_file, 'r') as f:
            publications = json.load(f)
        
        self.create_graph_schema()
        
        # Process first 10 publications
        for idx, pub in enumerate(publications[:10]):
            print(f"\n[{idx+1}/10] Processing: {pub['title'][:60]}...")
            
            kg_data = self.extract_entities_relations(pub)
            print(f"  → Found {len(kg_data.get('entities', []))} entities, {len(kg_data.get('relationships', []))} relationships")
            
            self._create_publication_node(pub, idx)
            self._create_entities_and_relationships(kg_data, pub['link'])
        
        print("\n✓ Knowledge graph built successfully!")
    
    def _create_publication_node(self, pub: Dict, idx: int):
        """Create publication node"""
        with self.driver.session() as session:
            embedding = self.embeddings.embed_query(pub['abstract'][:500])
            
            session.run("""
                MERGE (p:Publication {id: $id})
                SET p.title = $title,
                    p.link = $link,
                    p.abstract = $abstract,
                    p.keywords = $keywords,
                    p.embedding = $embedding
            """, 
                id=f"pub_{idx}",
                title=pub['title'],
                link=pub['link'],
                abstract=pub['abstract'][:1000],
                keywords=pub.get('keywords', ''),
                embedding=embedding
            )
    
    def _create_entities_and_relationships(self, kg_data: Dict, pub_link: str):
        """Create entities and relationships"""
        with self.driver.session() as session:
            for entity in kg_data.get('entities', []):
                name = entity.get('name', '').strip()
                etype = entity.get('type', 'Entity').strip()
                
                if not name:
                    continue
                    
                embedding = self.embeddings.embed_query(name)
                
                session.run("""
                    MERGE (e:Entity {name: $name, type: $type})
                    SET e.embedding = $embedding
                    WITH e
                    MATCH (p:Publication {link: $pub_link})
                    MERGE (p)-[:MENTIONS]->(e)
                """, name=name, type=etype, embedding=embedding, pub_link=pub_link)
            
            for rel in kg_data.get('relationships', []):
                source = rel.get('source', '').strip()
                target = rel.get('target', '').strip()
                rel_type = rel.get('type', 'RELATES_TO').strip()
                
                if not source or not target:
                    continue
                
                session.run("""
                    MATCH (s:Entity {name: $source})
                    MATCH (t:Entity {name: $target})
                    MERGE (s)-[:RELATES_TO {type: $rel_type}]->(t)
                """, source=source, target=target, rel_type=rel_type)