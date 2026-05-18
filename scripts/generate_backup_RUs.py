import json, math, random
from scripts import config

def generate_backup_rus():
        
    with open(config.ROAD_NODES_FILE, "r") as f: 
        road_nodes = json.load(f)["road_nodes"]

    with open(config.RU_OUTPUT_FILE, "r") as f: 
        radio_units = json.load(f)["radio_units"]

    with open(config.HOTSPOT_FILE, "r") as f: 
        hotspots = json.load(f)["hotspots"]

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
    # Existing RU Locations
    # ============================================================
    used_locations = set()

    for ru in radio_units:
        used_locations.add((round(ru["latitude"], 7), round(ru["longitude"], 7)))

    # ============================================================
    # Generate Backup RUs
    # ============================================================
    print("Generating backup radio units...")

    backup_radio_units = []
    backup_counter = 1

    for hotspot in hotspots:

        hotspot_lat = hotspot["latitude"]
        hotspot_lon = hotspot["longitude"]

        hotspot_radius = hotspot["size"]

        # Candidate road nodes within hotspot radius
        candidate_nodes = []

        for node in road_nodes:
            dist = calculate_distance_m(hotspot_lat, hotspot_lon, node["latitude"], node["longitude"])
            HOTSPOT_LEEWAY_M = 100

            if dist <= hotspot_radius + HOTSPOT_LEEWAY_M:
                location_key = (round(node["latitude"], 7), round(node["longitude"], 7))

                # Cannot overlap existing RU locations
                if location_key not in used_locations:
                    candidate_nodes.append(node)

        # Shuffle for randomness
        random.shuffle(candidate_nodes)
        selected_for_hotspot = []

        # Select backup RUs
        for candidate in candidate_nodes:

            # Keep backup RUs slightly separated
            too_close = False

            for existing in selected_for_hotspot:
                dist = calculate_distance_m(candidate["latitude"], candidate["longitude"], existing["latitude"], existing["longitude"])

                if dist < config.MIN_BACKUP_RU_SPACING_M:

                    too_close = True
                    break

            if too_close:
                continue

            # Add backup RU
            backup_radio_units.append({
                "ru_name": f"RUB{backup_counter}",
                "service": "RadioUnitBackup",
                "latitude": candidate["latitude"],
                "longitude": candidate["longitude"],
                "capacity_bandwidth": config.RU_CAPACITY,
                "range_m": config.RU_RANGE_M,
                "hotspot": hotspot["demand_id"]
            })

            selected_for_hotspot.append(candidate)
            used_locations.add((round(candidate["latitude"], 7), round(candidate["longitude"], 7)))

            print(f"Placed RUB{backup_counter} for {hotspot['demand_id']}")

            backup_counter += 1

            # Stop once enough added
            if (len(selected_for_hotspot) >= config.BACKUP_RUS_PER_HOTSPOT):
                break

        # Warning if insufficient candidates
        if (len(selected_for_hotspot) < config.BACKUP_RUS_PER_HOTSPOT):
            print(f"WARNING: Only placed {len(selected_for_hotspot)} backup RUs for {hotspot['demand_id']}")

    # ============================================================
    # Export
    # ============================================================

    with open(config.RU_BACKUP_FILE, "w") as f:
        json.dump({"radio_units_backup": backup_radio_units}, f, indent=4)

    print(f"\nGenerated {len(backup_radio_units)} backup radio units")
    print(f"Saved to: {config.RU_BACKUP_FILE}")

if __name__ == "__main__":
    generate_backup_rus()