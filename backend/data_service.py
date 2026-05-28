from typing import Optional, Dict, Any, List
import pandas as pd
from .data_loader import load_garbage_data
from .matrix_processor import clean_matrix


def get_garbage_flow(garbage_type: Optional[str] = None) -> Dict[str, Any]:
    df = load_garbage_data()

    if garbage_type and garbage_type != "全部":
        df = df[df["garbage_type"] == garbage_type]

    nodes, links, impurity_warnings = clean_matrix(df)

    if not nodes:
        return {
            "nodes": [],
            "links": [],
            "summary": {
                "totalWeight": 0,
                "stationCount": 0,
                "transferCount": 0,
                "plantCount": 0,
            },
            "details": [],
            "impurityWarnings": [],
        }

    station_count = sum(1 for n in nodes if n["depth"] == 0)
    transfer_count = sum(1 for n in nodes if n["depth"] == 1)
    plant_count = sum(1 for n in nodes if n["depth"] == 2)
    total_weight = sum(lnk["value"] for lnk in links)

    details = [
        {
            "source": lnk["source"],
            "target": lnk["target"],
            "weight": lnk["value"],
            "garbageType": lnk["garbageType"],
        }
        for lnk in links
    ]
    details.sort(key=lambda x: x["weight"], reverse=True)

    return {
        "nodes": nodes,
        "links": links,
        "summary": {
            "totalWeight": round(total_weight, 2),
            "stationCount": station_count,
            "transferCount": transfer_count,
            "plantCount": plant_count,
        },
        "details": details,
        "impurityWarnings": impurity_warnings,
    }


def get_garbage_types() -> List[str]:
    df = load_garbage_data()
    types = sorted(df["garbage_type"].unique().tolist())
    return ["全部"] + types
