"""Disambiguation: pick a single candidate, or abstain (NIL).

Inputs to disambiguate():
  - candidates_ : the list returned by linker.candidates.candidates()
  - ner_label   : the spaCy NER label of the span (e.g., "ORG", "GPE", "FOOD")
  - doc_resolved: the list of LinkResult records already resolved in this
                  document (in document order). Used for co-occurrence
                  signal — a candidate that connects (1 hop in Cypher) to
                  an already-resolved entity is more likely correct.

Required signals (any subset whose combination cleanly resolves the
candidate set, in priority order):
  (a) Length-1 candidate list -> resolved-unique.
  (b) Type compatibility via NER_LABEL_TO_KG_TYPE -> resolved-by-type
      when exactly one candidate matches the allowed labels.
  (c) Hierarchical type compatibility via [:SUBCLASS_OF*0..] -> e.g.,
      a candidate of label :Cuisine resolves when ner_label is "FOOD"
      because :Cuisine is reachable under the type-compatible umbrella.
      reason token = "resolved-by-hierarchy".
  (d) Co-occurrence with doc_resolved entities via 1-hop Cypher MATCH:
      among the surviving candidates, prefer the one with the highest
      neighbour overlap. reason token = "resolved-by-context".
  (e) None of the above resolve -> (None, "nil-no-candidates") when
      candidates_ is empty, else (None, "nil-ambiguous").

Returns: (chosen_candidate_dict_or_None, reason_token).
"""
from neo4j import Driver


NER_LABEL_TO_KG_TYPE: dict[str, set[str]] = {
    "PERSON": {"Author"},
    "ORG": {"Author"},
    "GPE": {"Cuisine"},
    "FOOD": {"Cuisine", "Ingredient"},
    "INGREDIENT": {"Ingredient"},
    "TECHNIQUE": {"Technique"}
}

def disambiguate(driver: Driver, candidates_: list[dict], ner_label: str, doc_resolved: list) -> tuple[dict | None, str]:
    """
    Disambiguates a list of candidates based on type compatibility, 
    hierarchical traversal, and co-occurrence context.
    """
    if not candidates_:
        return None, "nil-no-candidates"
        
   
    if len(candidates_) == 1:
        return candidates_[0], "resolved-unique"

    compatible_types = NER_LABEL_TO_KG_TYPE.get(ner_label, set())

    # -------------------------------------------------------------------------
    # Signal 1 — NER -> KG label compatibility
    # -------------------------------------------------------------------------
    type_filtered_candidates = []
    for cand in candidates_:
       
        if set(cand["labels"]).intersection(compatible_types):
            type_filtered_candidates.append(cand)
            
    if len(type_filtered_candidates) == 1:
        return type_filtered_candidates[0], "resolved-by-type"
    elif len(type_filtered_candidates) > 1:
     
        surviving_candidates = type_filtered_candidates
    else:
        
        surviving_candidates = candidates_

    # -------------------------------------------------------------------------
    # Signal 2 — Hierarchical type compatibility via [:SUBCLASS_OF*0..]
    # -------------------------------------------------------------------------
    hierarchy_filtered_candidates = []
    hierarchy_query = """
    MATCH (c:Entity {id: $cand_id})
    MATCH (c)-[:SUBCLASS_OF*0..]->(ancestor:Entity)
    RETURN collect(labels(ancestor)) AS ancestor_labels
    """
    
    with driver.session() as session:
        for cand in surviving_candidates:
            res = session.run(hierarchy_query, cand_id=cand["id"])
            record = res.single()
            if record:
                # تجميع كافة التسميات لكل الأسلاف في قائمة واحدة مفلطحة
                all_ancestor_labels = set(lbl for labels_list in record["ancestor_labels"] for lbl in labels_list)
                if all_ancestor_labels.intersection(compatible_types):
                    hierarchy_filtered_candidates.append(cand)

    if len(hierarchy_filtered_candidates) == 1:
        return hierarchy_filtered_candidates[0], "resolved-by-hierarchy"
    elif len(hierarchy_filtered_candidates) > 1:
        surviving_candidates = hierarchy_filtered_candidates

    resolved_ids = [res.predicted_node_id for res in doc_resolved if res.predicted_node_id is not None]
    
    if not resolved_ids:
        return None, "nil-ambiguous"

    context_query = """
    MATCH (c:Entity {id: $cand_id})-[r]-(neighbor:Entity)
    WHERE neighbor.id IN $resolved_ids
    RETURN count(neighbor) AS overlap
    """
    
    best_candidates = []
    max_overlap = -1
    
    with driver.session() as session:
        for cand in surviving_candidates:
            res = session.run(context_query, cand_id=cand["id"], resolved_ids=resolved_ids)
            record = res.single()
            overlap = record["overlap"] if record else 0
            
            if overlap > max_overlap:
                max_overlap = overlap
                best_candidates = [cand]
            elif overlap == max_overlap:
                best_candidates.append(cand)

   
    if len(best_candidates) == 1 and max_overlap > 0:
        return best_candidates[0], "resolved-by-context"
        
    return None, "nil-ambiguous"