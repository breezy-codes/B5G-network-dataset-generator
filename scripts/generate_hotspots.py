import json, math, os, random
from scripts import config

def generate_hotspots():
        
    # ============================================================
    # Configuration
    # ============================================================

    NUM_HOTSPOTS = config.NUM_HOTSPOTS
    HOTSPOT_SIZE = config.HOTSPOT_SIZE
    MIN_HOTSPOT_SPACING_M = config.MIN_HOTSPOT_SPACING_M

    with open(config.ROAD_NODES_FILE, "r") as f: road_nodes = json.load(f)["road_nodes"]
    with open(config.DEMAND_POINTS_FILE, "r") as f: demand_points = json.load(f)["demand_points"]

    # ============================================================
    # Distance
    # ============================================================

    def calculate_distance_m(lat1, lon1, lat2, lon2):

        R = 6371000

        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)

        dphi = math.radians(lat2 - lat1)
        dlambda = math.radians(lon2 - lon1)

        a = (
            math.sin(dphi / 2) ** 2 +
            math.cos(phi1) *
            math.cos(phi2) *
            math.sin(dlambda / 2) ** 2
        )

        return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    # ============================================================
    # Hotspot Placement
    # ============================================================

    print("Generating hotspots...")
    selected_hotspots = []
    candidate_nodes = road_nodes.copy()
    random.shuffle(candidate_nodes)

    # ============================================================
    # Density Scoring
    # ============================================================

    print("Calculating density scores...")
    candidate_nodes = []
    DENSITY_RADIUS_M = 1200

    for node in road_nodes:
        density_score = 0

        for demand in demand_points:
            dist = calculate_distance_m(node["latitude"], node["longitude"], demand["latitude"], demand["longitude"])

            if dist <= DENSITY_RADIUS_M:
                density_score += 1

        # Ignore sparse edge regions
        if density_score > 0:
            candidate_nodes.append({"node": node, "density": density_score})

    # Sort Densest First
    candidate_nodes.sort(key=lambda x: x["density"], reverse=True)

    # ============================================================
    # Hotspot Placement
    # ============================================================

    print("Generating hotspots...")
    selected_hotspots = []

    for candidate in candidate_nodes:
        node = candidate["node"]

        # First hotspot
        if not selected_hotspots:
            selected_hotspots.append(node)
            print("Placed hotspot1")
            continue

        # Keep hotspots separated
        too_close = False

        for existing in selected_hotspots:
            dist = calculate_distance_m(node["latitude"], node["longitude"], existing["latitude"], existing["longitude"])

            if dist < MIN_HOTSPOT_SPACING_M:
                too_close = True
                break

        # Accept hotspot
        if not too_close:
            selected_hotspots.append(node)
            print(f"Placed hotspot{len(selected_hotspots)}")

        # Stop condition
        if len(selected_hotspots) >= NUM_HOTSPOTS:
            break

    # ============================================================
    # Build Hotspot Objects
    # ============================================================

    hotspots = []

    for i, node in enumerate(selected_hotspots, start=1):
        hotspots.append({
            "demand_id": f"hotspot{i}",
            "latitude": node["latitude"],
            "longitude": node["longitude"],
            "size": HOTSPOT_SIZE
        })

    # ============================================================
    # Export
    # ============================================================

    with open(config.HOTSPOT_FILE, "w") as f: json.dump({"hotspots": hotspots}, f, indent=4)
    print(f"\nGenerated {len(hotspots)} hotspots")
    print(f"Saved to: {config.HOTSPOT_FILE}")

if __name__ == "__main__":
    generate_hotspots()