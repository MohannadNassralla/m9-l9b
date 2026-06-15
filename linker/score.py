"""Linker P/R/F1 scoring."""
def score(predictions: list, gold: list) -> dict:
    """
    Computes macro-averaged Precision, Recall, and F1 score across documents.
    """
   
    gold_by_doc = {}
    for g in gold:
        gold_by_doc.setdefault(g["doc_id"], []).append(g)
        
    pred_by_doc = {}
    for p in predictions:
        
        doc_id = p.doc_id if hasattr(p, "doc_id") else p["doc_id"]
        pred_by_doc.setdefault(doc_id, []).append(p)

    doc_precisions = []
    doc_recalls = []

    for doc_id, gold_spans in gold_by_doc.items():
        if not gold_spans:
            continue
            
     
        gold_map = {(g["start"], g["end"]): g for g in gold_spans}
        
        doc_preds = pred_by_doc.get(doc_id, [])
        
        tp = 0
        fp = 0
        fn = 0
        
     
        for p in doc_preds:
            p_start = p.start if hasattr(p, "start") else p["start"]
            p_end = p.end if hasattr(p, "end") else p["end"]
            p_node_id = p.predicted_node_id if hasattr(p, "predicted_node_id") else p["predicted_node_id"]
            p_type_label = p.predicted_type_label if hasattr(p, "predicted_type_label") else p["predicted_type_label"]
            
            if (p_start, p_end) in gold_map:
                g = gold_map[(p_start, p_end)]
                g_node_id = g.get("node_id") or g.get("predicted_node_id")
                g_type_label = g.get("type_label") or g.get("predicted_type_label")
                
              
                p_is_nil = (p_node_id is None)
                g_is_nil = (g_node_id is None or g_node_id == "NIL")
                
                if not p_is_nil and not g_is_nil:
                    if p_node_id == g_node_id and p_type_label == g_type_label:
                        tp += 1
                    else:
                        fp += 1
                        fn += 1
                elif p_is_nil and not g_is_nil:
                    fn += 1
                elif not p_is_nil and g_is_nil:
                    fp += 1
                elif p_is_nil and g_is_nil:
                    
                    pass

        pred_spans_set = {(p.start if hasattr(p, "start") else p["start"], p.end if hasattr(p, "end") else p["end"]) for p in doc_preds}
        for (g_start, g_end), g in gold_map.items():
            if (g_start, g_end) not in pred_spans_set:
                g_node_id = g.get("node_id") or g.get("predicted_node_id")
                g_is_nil = (g_node_id is None or g_node_id == "NIL")
                if not g_is_nil:
                    fn += 1

        
        p_denom = tp + fp
        doc_p = tp / p_denom if p_denom > 0 else 0.0
        
        r_denom = tp + fn
        doc_r = tp / r_denom if r_denom > 0 else 0.0
        
        doc_precisions.append(doc_p)
        doc_recalls.append(doc_r)

    
    macro_precision = sum(doc_precisions) / len(doc_precisions) if doc_precisions else 0.0
    macro_recall = sum(doc_recalls) / len(doc_recalls) if doc_recalls else 0.0
    
    if macro_precision + macro_recall > 0:
        macro_f1 = 2 * (macro_precision * macro_recall) / (macro_precision + macro_recall)
    else:
        macro_f1 = 0.0
        
    return {
        "precision": float(macro_precision),
        "recall": float(macro_recall),
        "f1": float(macro_f1)
    }