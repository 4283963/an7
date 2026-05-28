from typing import Dict, List, Any, Tuple, Set
from collections import Counter
import pandas as pd


def _aggregate_links(df: pd.DataFrame) -> pd.DataFrame:
    link_agg = df.groupby(["source", "target"], as_index=False).agg(
        weight=("weight", "sum"),
        garbage_types=("garbage_type", lambda s: ",".join(sorted(s.unique()))),
        source_depth=("source_depth", "first"),
        target_depth=("target_depth", "first"),
    )
    return link_agg


def _filter_invalid_links(link_agg: pd.DataFrame) -> pd.DataFrame:
    mask = (
        (link_agg["source"] != link_agg["target"])
        & (link_agg["weight"] > 0)
        & link_agg["source"].notna()
        & link_agg["target"].notna()
        & (link_agg["source"].str.strip() != "")
        & (link_agg["target"].str.strip() != "")
    )
    return link_agg.loc[mask].reset_index(drop=True)


def _extract_nodes_from_links(link_agg: pd.DataFrame) -> Dict[str, int]:
    depth_votes: Dict[str, Counter] = {}
    for _, row in link_agg.iterrows():
        src = row["source"]
        tgt = row["target"]
        depth_votes.setdefault(src, Counter())[int(row["source_depth"])] += 1
        depth_votes.setdefault(tgt, Counter())[int(row["target_depth"])] += 1
    nodes_dict: Dict[str, int] = {}
    for name, counter in depth_votes.items():
        nodes_dict[name] = counter.most_common(1)[0][0]
    return nodes_dict


def _validate_link_nodes(
    link_agg: pd.DataFrame, nodes_dict: Dict[str, int]
) -> pd.DataFrame:
    valid_names = set(nodes_dict.keys())
    mask = link_agg["source"].isin(valid_names) & link_agg["target"].isin(valid_names)
    return link_agg.loc[mask].reset_index(drop=True)


def _remove_orphan_nodes(
    nodes_dict: Dict[str, int], link_agg: pd.DataFrame
) -> Dict[str, int]:
    referenced: Set[str] = set()
    for _, row in link_agg.iterrows():
        referenced.add(row["source"])
        referenced.add(row["target"])
    return {name: depth for name, depth in nodes_dict.items() if name in referenced}


def _ensure_strict_consistency(
    nodes: List[Dict[str, Any]], links: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    node_names = {n["name"] for n in nodes}
    clean_links = [
        lnk
        for lnk in links
        if lnk["source"] in node_names
        and lnk["target"] in node_names
        and lnk["source"] != lnk["target"]
        and lnk["value"] > 0
    ]
    referenced: Set[str] = set()
    for lnk in clean_links:
        referenced.add(lnk["source"])
        referenced.add(lnk["target"])
    clean_nodes = [n for n in nodes if n["name"] in referenced]
    return clean_nodes, clean_links


def _calculate_impurity_rates(
    link_agg: pd.DataFrame,
) -> Dict[str, Dict[str, Any]]:
    transfer_out = link_agg[link_agg["source_depth"] == 1].copy()
    impurity_map: Dict[str, Dict[str, Any]] = {}
    for _, row in transfer_out.iterrows():
        station = row["source"]
        weight = float(row["weight"])
        types = row["garbage_types"].split(",")
        if station not in impurity_map:
            impurity_map[station] = {
                "kitchen_weight": 0.0,
                "recycle_weight": 0.0,
                "total_out": 0.0,
            }
        impurity_map[station]["total_out"] += weight
        if "厨余垃圾" in types:
            impurity_map[station]["kitchen_weight"] += weight
        if "可回收物" in types:
            impurity_map[station]["recycle_weight"] += weight
    return impurity_map


def _detect_warning_transfers(
    impurity_map: Dict[str, Dict[str, Any]],
) -> List[Dict[str, Any]]:
    warnings: List[Dict[str, Any]] = []
    for station, stats in impurity_map.items():
        recycle = stats["recycle_weight"]
        kitchen = stats["kitchen_weight"]
        if recycle <= 0:
            continue
        ratio = kitchen / recycle
        impurity_rate = round(ratio * 100, 2)
        if ratio > 0.10:
            warnings.append(
                {
                    "stationName": station,
                    "kitchenWeight": round(kitchen, 4),
                    "recycleWeight": round(recycle, 4),
                    "totalOutWeight": round(stats["total_out"], 4),
                    "impurityRate": impurity_rate,
                    "threshold": 10.0,
                }
            )
    return warnings


def clean_matrix(
    df: pd.DataFrame,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    if df.empty:
        return [], [], []

    link_agg = _aggregate_links(df)

    link_agg = _filter_invalid_links(link_agg)
    if link_agg.empty:
        return [], [], []

    impurity_map = _calculate_impurity_rates(link_agg)
    impurity_warnings = _detect_warning_transfers(impurity_map)

    nodes_dict = _extract_nodes_from_links(link_agg)

    link_agg = _validate_link_nodes(link_agg, nodes_dict)
    if link_agg.empty:
        return [], [], []

    nodes_dict = _remove_orphan_nodes(nodes_dict, link_agg)
    if not nodes_dict:
        return [], [], []

    nodes: List[Dict[str, Any]] = [
        {"name": name, "depth": depth} for name, depth in nodes_dict.items()
    ]
    nodes.sort(key=lambda x: (x["depth"], x["name"]))

    warning_stations = {w["stationName"] for w in impurity_warnings}

    links: List[Dict[str, Any]] = []
    for _, row in link_agg.iterrows():
        target = row["target"]
        link_data = {
            "source": row["source"],
            "target": target,
            "value": round(float(row["weight"]), 4),
            "garbageType": row["garbage_types"],
            "targetIsWarning": target in warning_stations,
        }
        links.append(link_data)

    nodes, links = _ensure_strict_consistency(nodes, links)

    node_names = {n["name"] for n in nodes}
    link_sources = {lnk["source"] for lnk in links}
    link_targets = {lnk["target"] for lnk in links}
    link_node_names = link_sources | link_targets
    assert node_names == link_node_names, (
        f"Node-link mismatch: extra in nodes={node_names - link_node_names}, "
        f"extra in links={link_node_names - node_names}"
    )

    valid_warnings = [
        w for w in impurity_warnings if w["stationName"] in node_names
    ]

    return nodes, links, valid_warnings
