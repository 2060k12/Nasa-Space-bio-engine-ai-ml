import os
from dotenv import load_dotenv
from src.kg_builder import NASAPublicationKG

load_dotenv()

def main():
    print("Building NASA Bioscience Knowledge Graph...")
    print("=" * 60)
    
    kg = NASAPublicationKG(
        neo4j_uri=os.getenv("NEO4J_URI"),
        neo4j_user=os.getenv("NEO4J_USER"),
        neo4j_password=os.getenv("NEO4J_PASSWORD")
    )
    
    kg.load_publications("data/message.txt")
    kg.close()
    
    print("\n" + "=" * 60)
    print("Done! Open Neo4j Browser to explore the graph:")
    print("http://localhost:7474")

if __name__ == "__main__":
    main()