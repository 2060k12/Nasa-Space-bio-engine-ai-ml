# # # test_neo4j.py
# # from neo4j import GraphDatabase
# # import os
# # from dotenv import load_dotenv

# # load_dotenv()

# # driver = GraphDatabase.driver(
# #     os.getenv("NEO4J_URI"),
# #     auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASSWORD"))
# # )

# # try:
# #     driver.verify_connectivity()
# #     print("✓ Neo4j connected successfully!")
# # except Exception as e:
# #     print(f"✗ Connection failed: {e}")
# # finally:
# #     driver.close()

# cat > test_neo4j.py << 'EOF'
# from neo4j import GraphDatabase
# import os
# from dotenv import load_dotenv

# load_dotenv()

# print("Testing Neo4j connection...")
# print(f"URI: {os.getenv('NEO4J_URI')}")
# print(f"User: {os.getenv('NEO4J_USER')}")

# try:
#     driver = GraphDatabase.driver(
#         os.getenv("NEO4J_URI"),
#         auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASSWORD"))
#     )
#     driver.verify_connectivity()
#     print("✓ Neo4j connected successfully!")
#     driver.close()
# except Exception as e:
#     print(f"✗ Connection failed: {e}")
# EOF

from neo4j import GraphDatabase
import os
from dotenv import load_dotenv

load_dotenv()

print("Testing Neo4j connection...")
print(f"URI: {os.getenv('NEO4J_URI')}")
print(f"User: {os.getenv('NEO4J_USER')}")

try:
    driver = GraphDatabase.driver(
        os.getenv("NEO4J_URI"),
        auth=(os.getenv("NEO4J_USER"), os.getenv("NEO4J_PASSWORD"))
    )
    driver.verify_connectivity()
    print("✓ Neo4j connected successfully!")
    driver.close()
except Exception as e:
    print(f"✗ Connection failed: {e}")