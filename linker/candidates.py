"""Candidate generation against the recipe KG.

Given a surface form (the literal text of an NER span), return all
:Entity nodes whose `name` matches case-insensitively. Candidates may
span multiple domain labels — the disambiguator resolves which one is
correct.
"""

from neo4j import Driver

def candidates(driver: Driver, surface: str) -> list[dict]:
    """
    Returns all (:Entity) nodes whose name matches surface case-insensitively.
    Each dict has keys: id, name, labels (excluding 'Entity').
    """
    query = """
    MATCH (n:Entity)
    WHERE toLower(n.name) = toLower($surface)
    RETURN n.id AS id, n.name AS name, labels(n) AS labels
    """
    
    results = []
    with driver.session() as session:
        result = session.run(query, surface=surface)
        for record in result:
            domain_labels = [lbl for lbl in record["labels"] if lbl != "Entity"]
            results.append({
                "id": record["id"],
                "name": record["name"],
                "labels": domain_labels
            })
            
    return results