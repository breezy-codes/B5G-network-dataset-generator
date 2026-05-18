import json, math, random
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, box
from scripts import config

def generate_demands():
    """Generates demand points on a grid within the polygon, assigns user counts, and saves to a JSON file."""

    polygon = Polygon(config.POLYGON_COORDS)

    def calculate_distance_m(lat1, lon1, lat2, lon2):
        """Calculate distance in metres between two lat/lon points using Haversine formula"""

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
    # Generate Demand Grid
    # ============================================================

    print("Generating demand points...")

    min_lon, min_lat, max_lon, max_lat = polygon.bounds

    grid_size_deg_lat = config.GRID_SIZE_M / 111320
    grid_size_deg_lon = config.GRID_SIZE_M / (40075000 * np.cos(np.radians(min_lat)) / 360)

    demand_points = []
    demand_id_counter = 1
    lat = min_lat

    while lat <= max_lat:

        lon = min_lon

        while lon <= max_lon:

            grid_square = box(lon, lat, lon + grid_size_deg_lon, lat + grid_size_deg_lat)

            if grid_square.intersects(polygon):

                center_lat = lat + grid_size_deg_lat / 2
                center_lon = lon + grid_size_deg_lon / 2

                demand_points.append({
                    "demand_id": f"dem_{demand_id_counter}",
                    "latitude": center_lat,
                    "longitude": center_lon,
                    "users": config.BASE_USERS_PER_DEMAND,
                    "size": config.GRID_SIZE_M
                })

                demand_id_counter += 1

            lon += grid_size_deg_lon

        lat += grid_size_deg_lat

    print(f"Generated {len(demand_points)} demand points")

    # ============================================================
    # Load Road Nodes
    # ============================================================

    with open(config.ROAD_NODES_FILE, "r") as f:
        road_nodes_data = json.load(f)

    road_nodes = road_nodes_data["road_nodes"]

    # ============================================================
    # Build KDTree
    # ============================================================

    road_coords = np.array([[node["latitude"], node["longitude"]] for node in road_nodes])
    road_tree = cKDTree(road_coords)

    # ============================================================
    # Remove Demand Points Too Far From Roads
    # ============================================================

    print("Filtering demand points by road proximity...")

    filtered_demand_points = []

    for dp in demand_points:

        _, nearest_index = road_tree.query([
            dp["latitude"],
            dp["longitude"]
        ])

        nearest_node = road_nodes[nearest_index]

        road_distance = calculate_distance_m(
            dp["latitude"],
            dp["longitude"],
            nearest_node["latitude"],
            nearest_node["longitude"]
        )

        if road_distance <= config.MAX_ROAD_DISTANCE_M:
            filtered_demand_points.append(dp)

    removed_count = len(demand_points) - len(filtered_demand_points)

    demand_points = filtered_demand_points

    print(f"Removed {removed_count} isolated demand points")
    print(f"Remaining demand points: {len(demand_points)}")

    # ============================================================
    # Generate User Density Clusters
    # ============================================================

    print("Generating density clusters...")

    cluster_centers = random.sample(demand_points, config.NUM_CLUSTERS)

    for cluster in cluster_centers:

        cluster_lat = cluster["latitude"]
        cluster_lon = cluster["longitude"]

        for dp in demand_points:

            dist = calculate_distance_m(cluster_lat, cluster_lon, dp["latitude"], dp["longitude"])

            # Core cluster
            if dist <= config.CLUSTER_RADIUS_M * 0.4:
                dp["users"] = config.CLUSTER_CORE_USERS

            # Outer cluster ring
            elif dist <= config.CLUSTER_RADIUS_M:

                # Only overwrite if not already core
                if dp["users"] != config.CLUSTER_CORE_USERS:
                    dp["users"] = config.CLUSTER_EDGE_USERS

    unique_users = set(dp["users"] for dp in demand_points)
    print(unique_users)

    # ============================================================
    # Save Demand Points
    # ============================================================

    with open(config.DEMAND_POINTS_FILE, "w") as f:
        json.dump({"demand_points": demand_points}, f, indent=4)
    print(f"Saved to: {config.DEMAND_POINTS_FILE}")

if __name__ == "__main__":
    generate_demands()