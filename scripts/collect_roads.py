import json, os
from math import radians, cos, sin, sqrt, atan2

import osmnx as ox
from shapely.geometry import Polygon

from scripts import config

def collect_roads():
    ox.settings.use_cache = True
    ox.settings.log_console = True

    POLYGON_COORDS = config.POLYGON_COORDS

    CUSTOM_FILTER = (
        '["highway"~"motorway|trunk|primary|secondary|residential|tertiary"]'
        '["surface"!~"dirt|unpaved|gravel|earth"]'
        '["highway"!~"track|path"]'
        '["service"!~"parking|parking_aisle|driveway"]'
        '["access"!~"private|no"]'
    )

    # ============================================================
    # Utility Functions
    # ============================================================
    def calculate_distance(lat1, lon1, lat2, lon2):
        R = 6371.0

        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])

        dlat = lat2 - lat1
        dlon = lon2 - lon1

        a = sin(dlat / 2)**2 + cos(lat1) * cos(lat2) * sin(dlon / 2)**2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))

        return round(R * c * 1000)

    def edge_length(geometry):
        return sum(
            calculate_distance(
                geometry[i]["latitude"],
                geometry[i]["longitude"],
                geometry[i + 1]["latitude"],
                geometry[i + 1]["longitude"]
            )
            for i in range(len(geometry) - 1)
        )

    def find_degree_two_nodes(edges):
        degree_count = {}

        for edge in edges:
            degree_count[edge["from"]] = degree_count.get(edge["from"], 0) + 1
            degree_count[edge["to"]] = degree_count.get(edge["to"], 0) + 1

        return {node for node, degree in degree_count.items() if degree == 2}

    # ============================================================
    # Merge Edges
    # ============================================================

    def merge_edges(edges, degree_two_nodes):
        adjacency = {}

        for i, edge in enumerate(edges):
            adjacency.setdefault(edge["from"], []).append((i, edge))
            adjacency.setdefault(edge["to"], []).append((i, edge))

        merged = []
        visited = set()

        for i, edge in enumerate(edges):

            if i in visited:
                continue

            visited.add(i)

            current = edge.copy()

            while current["to"] in degree_two_nodes:

                candidates = [
                    (j, e)
                    for j, e in adjacency[current["to"]]
                    if j not in visited
                ]

                if not candidates:
                    break

                j, next_edge = candidates[0]

                visited.add(j)

                if next_edge["from"] == current["to"]:
                    next_geometry = next_edge["geometry"][1:]
                    current["to"] = next_edge["to"]
                else:
                    next_geometry = list(reversed(next_edge["geometry"]))[1:]
                    current["to"] = next_edge["from"]

                current["geometry"].extend(next_geometry)

            current["length"] = edge_length(current["geometry"])

            merged.append(current)

        return merged

    # ============================================================
    # Build Polygon
    # ============================================================

    polygon = Polygon(POLYGON_COORDS)

    if not polygon.is_valid:
        polygon = polygon.buffer(0)

    if not polygon.is_valid:
        raise ValueError("Polygon is invalid")

    # ============================================================
    # Download Graph
    # ============================================================

    G = ox.graph_from_polygon(
        polygon,
        network_type="drive",
        simplify=True,
        custom_filter=CUSTOM_FILTER
    )

    nodes_gdf, edges_gdf = ox.graph_to_gdfs(G, nodes=True, edges=True)

    # ============================================================
    # Convert Nodes
    # ============================================================

    nodes_list = [
        {
            "id": node,
            "latitude": data["y"],
            "longitude": data["x"]
        }
        for node, data in nodes_gdf.iterrows()
    ]

    # ============================================================
    # Convert Edges
    # ============================================================

    edges = []

    seen = set()

    for index, row in edges_gdf.iterrows():

        u, v, _ = index

        # Prevent storing both directions
        edge_key = tuple(sorted((u, v)))

        if edge_key in seen:
            continue

        seen.add(edge_key)

        geometry = [
            {
                "latitude": point[1],
                "longitude": point[0]
            }
            for point in row["geometry"].coords
        ]

        edges.append({
            "id": len(edges),
            "from": u,
            "to": v,
            "geometry": geometry,
            "length": edge_length(geometry)
        })

    print(f"Initial edges: {len(edges)}")

    # ============================================================
    # Remove Dangling Leaf Segments
    # ============================================================

    def prune_leaf_nodes(edges, nodes):

        while True:

            # Count node usage
            node_counts = {}

            for edge in edges:
                node_counts[edge["from"]] = node_counts.get(edge["from"], 0) + 1
                node_counts[edge["to"]] = node_counts.get(edge["to"], 0) + 1

            # Find nodes only used once
            leaf_nodes = {
                node
                for node, count in node_counts.items()
                if count == 1
            }

            if not leaf_nodes:
                break

            # Remove edges touching leaf nodes
            edges = [
                edge for edge in edges
                if edge["from"] not in leaf_nodes
                and edge["to"] not in leaf_nodes
            ]

        # Keep only nodes still referenced
        used_nodes = {
            edge["from"]
            for edge in edges
        } | {
            edge["to"]
            for edge in edges
        }

        nodes = [
            node for node in nodes
            if node["id"] in used_nodes
        ]

        return edges, nodes

    # ============================================================
    # Merge Degree-2 Connector Nodes
    # ============================================================

    def canonical_edge_key(edge):
        return (edge["from"], edge["to"])

    def merge_degree_two_nodes(edges, nodes):

        while True:

            # Build node -> connected edge mapping
            node_edges = {}

            for i, edge in enumerate(edges):

                node_edges.setdefault(edge["from"], []).append(i)
                node_edges.setdefault(edge["to"], []).append(i)

            # Find degree-2 nodes
            degree_two_nodes = [
                node
                for node, connected in node_edges.items()
                if len(connected) == 2
            ]

            if not degree_two_nodes:
                break

            merged_any = False

            for node in degree_two_nodes:

                edge_indices = node_edges[node]

                if len(edge_indices) != 2:
                    continue

                i1, i2 = edge_indices

                if i1 >= len(edges) or i2 >= len(edges):
                    continue

                edge1 = edges[i1]
                edge2 = edges[i2]

                # Skip self loops
                if edge1 == edge2:
                    continue

                # Determine orientations
                def orient_edge(edge, middle_node):

                    if edge["to"] == middle_node:
                        return (
                            edge["from"],
                            edge["to"],
                            edge["geometry"]
                        )

                    return (
                        edge["to"],
                        edge["from"],
                        list(reversed(edge["geometry"]))
                    )

                start1, end1, geom1 = orient_edge(edge1, node)
                start2, end2, geom2 = orient_edge(edge2, node)

                # Both geometries now end/start at middle node
                new_geometry = geom1 + geom2[::-1][1:]

                new_edge = {
                    "id": min(edge1["id"], edge2["id"]),
                    "from": start1,
                    "to": start2,
                    "geometry": new_geometry,
                    "length": edge1["length"] + edge2["length"]
                }

                # Remove old edges
                remove_indices = sorted([i1, i2], reverse=True)

                for idx in remove_indices:
                    edges.pop(idx)

                # Check if connection already exists
                new_key = canonical_edge_key(new_edge)

                existing_index = next(
                    (
                        idx for idx, e in enumerate(edges)
                        if (
                            e["from"] == new_edge["from"] and
                            e["to"] == new_edge["to"]
                        )
                    ),
                    None
                )

                if existing_index is not None:

                    existing_edge = edges[existing_index]

                    # Keep shortest edge
                    if new_edge["length"] < existing_edge["length"]:
                        edges[existing_index] = new_edge

                else:
                    edges.append(new_edge)

                # Remove node
                nodes = [
                    n for n in nodes
                    if n["id"] != node
                ]

                merged_any = True
                break

            if not merged_any:
                break

        return edges, nodes

    # ============================================================
    # Collapse Small Roundabouts
    # ============================================================

    def collapse_roundabouts(edges, nodes, max_edge_length=30):

        # Build adjacency graph using only short edges
        adjacency = {}
        short_edges = []

        for i, edge in enumerate(edges):

            if edge["length"] > max_edge_length:
                continue

            short_edges.append(i)

            adjacency.setdefault(edge["from"], set()).add(edge["to"])
            adjacency.setdefault(edge["to"], set()).add(edge["from"])

        # Find connected components of short edges
        visited = set()
        roundabout_groups = []

        for node in adjacency:

            if node in visited:
                continue

            stack = [node]
            component = set()

            while stack:

                current = stack.pop()

                if current in visited:
                    continue

                visited.add(current)
                component.add(current)

                for neighbor in adjacency[current]:

                    if neighbor not in visited:
                        stack.append(neighbor)

            # Small cyclic group
            if len(component) >= 3:
                roundabout_groups.append(component)

        # Process each roundabout
        for group in roundabout_groups:

            # Find centroid
            group_nodes = [
                node for node in nodes
                if node["id"] in group
            ]

            if not group_nodes:
                continue

            centroid_lat = sum(n["latitude"] for n in group_nodes) / len(group_nodes)
            centroid_lon = sum(n["longitude"] for n in group_nodes) / len(group_nodes)

            new_node_id = min(group)

            # Redirect external edges
            new_edges = []

            for edge in edges:

                from_in = edge["from"] in group
                to_in = edge["to"] in group

                # Remove internal roundabout edges
                if from_in and to_in:
                    continue

                updated = False

                if from_in:

                    edge["from"] = new_node_id

                    edge["geometry"][0] = {
                        "latitude": centroid_lat,
                        "longitude": centroid_lon
                    }

                    updated = True

                if to_in:

                    edge["to"] = new_node_id

                    edge["geometry"][-1] = {
                        "latitude": centroid_lat,
                        "longitude": centroid_lon
                    }

                    updated = True

                # Prevent self-loops
                if edge["from"] == edge["to"]:
                    continue

                new_edges.append(edge)

            edges = new_edges

            # Remove old nodes
            nodes = [
                node for node in nodes
                if node["id"] not in group
            ]

            # Add centroid node
            nodes.append({
                "id": new_node_id,
                "latitude": centroid_lat,
                "longitude": centroid_lon
            })

        return edges, nodes

    # ============================================================
    # Remove Tiny Redundant Loops
    # ============================================================
    def remove_redundant_parallel_edges(edges, relative_tolerance=0.15, absolute_tolerance=25):

        grouped = {}

        # Group by undirected endpoints
        for edge in edges:

            key = tuple(sorted((edge["from"], edge["to"])))

            grouped.setdefault(key, []).append(edge)

        cleaned_edges = []

        # Process groups
        for key, group in grouped.items():

            # Only one edge -> keep
            if len(group) == 1:
                cleaned_edges.extend(group)
                continue

            # Compare lengths

            group = sorted(group, key=lambda e: e["length"])

            kept = []

            for edge in group:

                duplicate = False

                for existing in kept:

                    length_diff = abs(edge["length"] - existing["length"])
                    relative_diff = (length_diff / max(existing["length"], 1))

                    # Similar length -> redundant
                    if (
                        length_diff <= absolute_tolerance or
                        relative_diff <= relative_tolerance
                    ):
                        duplicate = True
                        break

                if not duplicate:
                    kept.append(edge)

            cleaned_edges.extend(kept)

        return cleaned_edges

    # ============================================================
    # Recompute Edge Lengths
    # ============================================================

    def recompute_all_edge_lengths(edges, tolerance=1):

        updated = 0

        for edge in edges:
            actual_length = edge_length(edge["geometry"])
            stored_length = edge.get("length", 0)

            if abs(actual_length - stored_length) > tolerance:
                edge["length"] = actual_length
                updated += 1

        print(f"Updated {updated} edge lengths")

        return edges

    # ============================================================
    # Process Steps
    # ============================================================

    degree_two_nodes = find_degree_two_nodes(edges)

    merged_edges = merge_edges(edges, degree_two_nodes)

    print(f"Merged edges: {len(merged_edges)}")

    merged_edges, nodes_list = prune_leaf_nodes(merged_edges, nodes_list)

    print(f"Pruned leaf nodes: {len(merged_edges)}")

    merged_edges, nodes_list = merge_degree_two_nodes(merged_edges, nodes_list)

    print(f"Merged degree-2 nodes: {len(merged_edges)}")

    merged_edges, nodes_list = collapse_roundabouts(merged_edges, nodes_list)

    print(f"Merged roundabouts: {len(merged_edges)}")

    merged_edges = remove_redundant_parallel_edges(merged_edges)

    print(f"Merged parallel edges: {len(merged_edges)}")

    merged_edges, nodes_list = prune_leaf_nodes(merged_edges, nodes_list)

    print(f"Pruned leaf nodes: {len(merged_edges)}")

    merged_edges, nodes_list = merge_degree_two_nodes(merged_edges, nodes_list)

    print(f"Merged degree-2 nodes: {len(merged_edges)}")

    merged_edges = recompute_all_edge_lengths(merged_edges)

    # ============================================================
    # Export
    # ============================================================

    with open(os.path.join(config.ROAD_NODES_FILE), "w") as f:
        json.dump({"road_nodes": nodes_list}, f, indent=4)

    with open(os.path.join(config.ROAD_EDGES_FILE), "w") as f:
        json.dump({"road_edges": merged_edges}, f, indent=4)

    print("Done.")

if __name__ == "__main__":
    collect_roads()