from typing import List, Dict, Any
from langchain_community.llms import Ollama
from langchain_community.embeddings import OllamaEmbeddings

class GraphRAGQuery:
    def __init__(self, kg):
        self.kg = kg
        self.llm = Ollama(model="llama3.2:3b", temperature=0)
        self.embeddings = OllamaEmbeddings(model="nomic-embed-text")
    
    def hybrid_search(self, query: str, top_k: int = 5) -> List[Dict]:
        """Semantic search + graph traversal"""
        query_embedding = self.embeddings.embed_query(query)
        
        with self.kg.driver.session() as session:
            results = session.run("""
                MATCH (p:Publication)
                WHERE p.embedding IS NOT NULL
                WITH p, 
                     reduce(dot = 0.0, i IN range(0, size(p.embedding)-1) | 
                         dot + p.embedding[i] * $query_embedding[i]) AS dot_product,
                     reduce(norm1 = 0.0, i IN range(0, size(p.embedding)-1) | 
                         norm1 + p.embedding[i] * p.embedding[i]) AS norm1,
                     reduce(norm2 = 0.0, i IN range(0, size($query_embedding)-1) | 
                         norm2 + $query_embedding[i] * $query_embedding[i]) AS norm2
                WITH p, dot_product / (sqrt(norm1) * sqrt(norm2)) AS similarity
                WHERE similarity > 0.3
                RETURN p.id as id, p.title as title, p.abstract as abstract,
                       p.link as link, similarity
                ORDER BY similarity DESC
                LIMIT $top_k
            """, query_embedding=query_embedding, top_k=top_k)
            
            publications = [dict(record) for record in results]
        
        for pub in publications:
            context = self._get_publication_context(pub['id'])
            pub['entities'] = context['entities']
            pub['relationships'] = context['relationships']
        
        return publications
    
    def _get_publication_context(self, pub_id: str) -> Dict:
        """Get connected entities and relationships"""
        with self.kg.driver.session() as session:
            entities_result = session.run("""
                MATCH (p:Publication {id: $pub_id})-[:MENTIONS]->(e:Entity)
                RETURN e.name as name, e.type as type
                LIMIT 20
            """, pub_id=pub_id)
            
            entities = [dict(record) for record in entities_result]
            
            rels_result = session.run("""
                MATCH (p:Publication {id: $pub_id})-[:MENTIONS]->(e1:Entity)
                MATCH (e1)-[r:RELATES_TO]->(e2:Entity)
                RETURN e1.name as source, r.type as rel_type, e2.name as target
                LIMIT 20
            """, pub_id=pub_id)
            
            relationships = [dict(record) for record in rels_result]
        
        return {'entities': entities, 'relationships': relationships}
    
    def query_with_reasoning(self, query: str) -> Dict[str, Any]:
        """Answer query using GraphRAG"""
        context_docs = self.hybrid_search(query, top_k=3)
        
        if not context_docs:
            return {
                "answer": "No relevant publications found for this query.",
                "sources": [],
                "entities": [],
                "relationships": []
            }
        
        context_text = "\n\n".join([
            f"Title: {doc['title']}\nAbstract: {doc['abstract'][:300]}...\n"
            f"Key entities: {', '.join([e['name'] for e in doc['entities'][:5]])}"
            for doc in context_docs
        ])
        
        prompt = f"""Based on the following research papers, answer the question.

Context:
{context_text}

Question: {query}

Provide a concise answer citing specific findings from the papers."""

        answer = self.llm.invoke(prompt)
        
        return {
            "answer": answer,
            "sources": [{"title": doc['title'], "link": doc['link']} 
                       for doc in context_docs],
            "entities": self._extract_key_entities(context_docs),
            "relationships": self._extract_key_relationships(context_docs)
        }
    
    def _extract_key_entities(self, docs: List[Dict]) -> List[Dict]:
        """Get most frequent entities"""
        entity_counts = {}
        for doc in docs:
            for entity in doc.get('entities', []):
                key = (entity['name'], entity['type'])
                entity_counts[key] = entity_counts.get(key, 0) + 1
        
        sorted_entities = sorted(entity_counts.items(), 
                                key=lambda x: x[1], reverse=True)
        return [{"name": k[0], "type": k[1], "count": v} 
                for k, v in sorted_entities[:15]]
    
    def _extract_key_relationships(self, docs: List[Dict]) -> List[Dict]:
        """Get most frequent relationships"""
        rel_counts = {}
        for doc in docs:
            for rel in doc.get('relationships', []):
                key = (rel['source'], rel['rel_type'], rel['target'])
                rel_counts[key] = rel_counts.get(key, 0) + 1
        
        sorted_rels = sorted(rel_counts.items(), 
                            key=lambda x: x[1], reverse=True)
        return [{"source": k[0], "type": k[1], "target": k[2], "count": v} 
                for k, v in sorted_rels[:15]]