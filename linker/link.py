"""Linker orchestrator.

Wires candidates() -> disambiguate() into one pass over the NER spans of
a document, producing one LinkResult per span.
"""
from dataclasses import dataclass
from neo4j import Driver
from linker.candidates import candidates
from linker.disambiguate import disambiguate

@dataclass
class LinkResult:
    doc_id: str
    start: int
    end: int
    surface: str
    predicted_node_id: str | None
    predicted_type_label: str | None
    reason: str

def link(driver: Driver, doc_id: str, text: str, ner_spans: list[tuple]) -> list[LinkResult]:
    """
    Orchestrates the entity linking pipeline for a single document.
    """
    output_list = []
    doc_resolved = []  
    
    for start, end, surface, ner_label in ner_spans:
        cands = candidates(driver, surface)
        
        if not cands:
            res = LinkResult(
                doc_id=doc_id,
                start=start,
                end=end,
                surface=surface,
                predicted_node_id=None,
                predicted_type_label=None,
                reason="nil-no-candidates"
            )
        elif len(cands) == 1:
            res = LinkResult(
                doc_id=doc_id,
                start=start,
                end=end,
                surface=surface,
                predicted_node_id=cands[0]["id"],
                predicted_type_label=cands[0]["labels"][0] if cands[0]["labels"] else None,
                reason="resolved-unique"
            )
        else:
            chosen_cand, reason_token = disambiguate(driver, cands, ner_label, doc_resolved)
            if chosen_cand:
                res = LinkResult(
                    doc_id=doc_id,
                    start=start,
                    end=end,
                    surface=surface,
                    predicted_node_id=chosen_cand["id"],
                    predicted_type_label=chosen_cand["labels"][0] if chosen_cand["labels"] else None,
                    reason=reason_token
                )
            else:
                res = LinkResult(
                    doc_id=doc_id,
                    start=start,
                    end=end,
                    surface=surface,
                    predicted_node_id=None,
                    predicted_type_label=None,
                    reason=reason_token
                )
                
        output_list.append(res)
        doc_resolved.append(res)
        
    return output_list