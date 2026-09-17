"""
%┏━┓┏━┓┏━━━┓┏━━━┓━━━━┏┓━━━┏━━━┓┏━━━┓┏━━━┓┏━┓━┏┓┏━━━┓
?┃┃┗┛┃┃┃┏━┓┃┃┏━┓┃━━━━┃┃━━━┃┏━━┛┃┏━┓┃┃┏━━┛┃┃┗┓┃┃┗┓┏┓┃
%┃┏┓┏┓┃┃┃━┃┃┃┗━┛┃━━━━┃┃━━━┃┗━━┓┃┃━┗┛┃┗━━┓┃┏┓┗┛┃━┃┃┃┃
?┃┃┃┃┃┃┃┗━┛┃┃┏━━┛━━━━┃┃━┏┓┃┏━━┛┃┃┏━┓┃┏━━┛┃┃┗┓┃┃━┃┃┃┃
%┃┃┃┃┃┃┃┏━┓┃┃┃━━━━━━━┃┗━┛┃┃┗━━┓┃┗┻━┃┃┗━━┓┃┃━┃┃┃┏┛┗┛┃
?┗┛┗┛┗┛┗┛━┗┛┗┛━━━━━━━┗━━━┛┗━━━┛┗━━━┛┗━━━┛┗┛━┗━┛┗━━━┛
%━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
?━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

This script generates a standalone map legend using the Folium library. The legend displays key network components — Radio Units (RUs), Distributed Units (DUs), and Centralised Units (CUs) — with interactive markers and colour coding.

The script loads data from the dataset JSON files and produces an HTML file showing the legend, which can be used alongside other map outputs for reference and clarity.

Usage:
    python build_map_legend.py

This will generate an HTML file in the `maps/` directory containing the map legend, based on the selected dataset.

Setup:
1. Set the `dataset` variable to "small-dataset" or "full-dataset" to load the appropriate JSON files.

Customisation:
- Adjust the thresholds in the `get_color_by_demand` function (in config.py) if your dataset uses different ranges of user demand.
- Switch datasets by changing the `dataset` variable.
- Update map centre coordinates and zoom level in the `create_map_with_layers` function for a different geographic area.

"""

import folium, os, json
import numpy as np
from branca.element import Template, MacroElement
from scripts import config


# Set base directory for data files
current_dir = os.path.dirname(os.path.abspath(__file__))    # scripts/
base_dir = os.path.dirname(current_dir)                     # project root

def build_map_with_legend():
    def load_json_data(file_name):
        """Loads JSON data from a file."""
        with open(file_name, 'r') as file:
            return json.load(file)

    def load_all_data():
        """Loads all necessary data files for the map legend."""
        file_paths = {
            "centralised_units": os.path.join(config.JSON_DIR, "centralised_units.json"),
            "distributed_units_existing": os.path.join(config.JSON_DIR, "distributed_units_exist.json"),
            "distributed_units_new": os.path.join(config.JSON_DIR, "distributed_units_new.json"),
            "radio_units_existing": os.path.join(config.JSON_DIR, "radio_units_exist.json"),
            "radio_units_new": os.path.join(config.JSON_DIR, "radio_units_new.json"),
            "road_nodes": os.path.join(config.JSON_DIR, "road_nodes.json"),
            "road_edges": os.path.join(config.JSON_DIR, "road_edges.json"),
            "ru_du_paths": os.path.join(config.JSON_DIR, "ru_du_path_exist_graph.json"),
            "du_cu_paths_existing": os.path.join(config.JSON_DIR, "du_cu_path_exist.json"),
            "du_cu_paths_new": os.path.join(config.JSON_DIR, "du_cu_path_new.json"),
            "grid_data": os.path.join(config.JSON_DIR, "demand_points.json")}

        data = {}
        for key, path in file_paths.items():
            data[key] = load_json_data(path)
        return data

    data = load_all_data()
    centralised_units_data = data["centralised_units"]
    distributed_units_data_new = data["distributed_units_new"]
    distributed_units_data_existing = data["distributed_units_existing"]
    radio_units_data_existing = data["radio_units_existing"]
    radio_units_data_new = data["radio_units_new"]
    road_nodes_data = data["road_nodes"]
    road_edges_data = data["road_edges"]
    ru_du_paths = data["ru_du_paths"]
    du_cu_paths_existing = data["du_cu_paths_existing"]
    grid_data = data["grid_data"]

    def get_color_by_demand(users):
        """Returns a color based on the number of users in a demand point."""
        if users >= config.CLUSTER_CORE_USERS:
            return 'red'
        elif users >= config.CLUSTER_EDGE_USERS:
            return 'orange'
        elif users <= config.BASE_USERS_PER_DEMAND:
            return 'green'
        else:
            return 'blue'
        
    def get_radio_unit_color(attribute_value):
        return 'red' if attribute_value == 'selected' else '#710E9D'

    def get_distributed_unit_color(attribute_value):
        return 'blue' if attribute_value == 'selected' else 'green'

    def get_centralised_unit_color(attribute_value):
        return 'black'

    def add_grid_squares(grid_data, map_object):
        """Adds grid squares to the map based on demand points."""
        feature_group = folium.FeatureGroup(name="Grid Squares", show=False)

        for location in grid_data['demand_points']:
            center_lat = location['latitude']
            center_lon = location['longitude']
            size = location.get('size', 500)
            users = location.get('users', 0)
            demand_id = location.get('demand_id', 'N/A')
            half_side = size / 2 / 111320
            half_side_lon = size / 2 / (40075000 * np.cos(np.radians(center_lat)) / 360)
            square = [[center_lat - half_side, center_lon - half_side_lon], [center_lat - half_side, center_lon + half_side_lon], [center_lat + half_side, center_lon + half_side_lon], [center_lat + half_side, center_lon - half_side_lon], [center_lat - half_side, center_lon - half_side_lon]]
            color = get_color_by_demand(users)
            folium.Polygon(locations=square,  color=color,  fill=True,  fill_opacity=0.2,).add_to(feature_group)
            
        feature_group.add_to(map_object)

    def add_existing_paths(map_object, du_cu_paths_data, road_edges_data, layer_name, color, weight=8):
        """Adds DU to CU paths to the map with curvature."""
        existing_paths_group = folium.FeatureGroup(name=layer_name, show=True)
        plot_path_on_map_with_curvature(existing_paths_group, du_cu_paths_data, road_edges_data['road_edges'], color, weight)
        existing_paths_group.add_to(map_object)

    def plot_path_on_map_with_curvature(map_obj, path_data, road_edges, color, weight):
        """Plots paths on the map with curvature based on road edges."""
        pos = {}
        for path_entry in path_data:
            path = path_entry['path']
            for i in range(len(path) - 1):
                start_node = path[i]
                end_node = path[i + 1]

                edge = next((e for e in road_edges if (e['from'] == start_node and e['to'] == end_node) or (e['from'] == end_node and e['to'] == start_node)), None)
                if edge:
                    if edge['geometry']:
                        line_points = [(point['latitude'], point['longitude']) for point in edge['geometry']]
                        folium.PolyLine(locations=line_points, color=color, weight=weight).add_to(map_obj)
                    else:
                        start_pos, end_pos = pos[start_node], pos[end_node]
                        folium.PolyLine(locations=[start_pos[::-1], end_pos[::-1]], color=color, weight=weight).add_to(map_obj)

    def add_legend_feature_group(data, map_object, layer_name, get_color_function, marker_type, service_attribute=None):
        """Adds a feature group to the map with markers based on the provided data."""
        feature_group = folium.FeatureGroup(name=layer_name, show=True)
        
        for location in data:
            attribute_value = location.get(service_attribute, 'N/A') if service_attribute else 'N/A'
            marker_color = get_color_function(attribute_value)
            popup_content = f"ID: {location.get('ru_name') or location.get('du_name') or location.get('cu_name')}, Status: {attribute_value}"
            
            if marker_type == 'circle':
                folium.CircleMarker(location=[location['latitude'], location['longitude']], radius=4, color=marker_color, fill=True, fill_color=marker_color, fill_opacity=1, popup=popup_content).add_to(feature_group)
            elif marker_type == 'triangle':
                folium.RegularPolygonMarker(location=[location['latitude'], location['longitude']], number_of_sides=3, radius=7, color=marker_color, fill=True, fill_color=marker_color, fill_opacity=1, popup=popup_content).add_to(feature_group)
            elif marker_type == 'square':
                folium.RegularPolygonMarker(location=[location['latitude'], location['longitude']], number_of_sides=4, radius=8, color=marker_color, fill=True, fill_color=marker_color, fill_opacity=1, popup=popup_content).add_to(feature_group)
            elif marker_type == 'pentagon':
                folium.RegularPolygonMarker(location=[location['latitude'], location['longitude']], number_of_sides=5, radius=9, color=marker_color, fill=True, fill_color=marker_color, fill_opacity=1, popup=popup_content).add_to(feature_group)
            elif marker_type == 'hexagon':
                folium.RegularPolygonMarker(location=[location['latitude'], location['longitude']], number_of_sides=6, radius=14 if layer_name == "Centralised Units" else 8, color=marker_color, fill=True, fill_color=marker_color, fill_opacity=1, popup=popup_content).add_to(feature_group)
        
        feature_group.add_to(map_object)

    def add_roads_to_map(road_data, map_object):
        """Adds cleaned road paths to the map."""
        feature_group = folium.FeatureGroup(name="Road Paths", show=True)  # Enable toggle
        for edge in road_data['road_edges']:
            coordinates = [[point['latitude'], point['longitude']] for point in edge['geometry']]
            folium.PolyLine(coordinates, color='blue', weight=1.5, opacity=0.8).add_to(feature_group)
        feature_group.add_to(map_object) 

    def add_radio_unit_radii(data, map_object, selected_ids=None, not_selected_ids=None, default_radius=400, mode="base"):
        selected_ids = set(selected_ids or [])
        not_selected_ids = set(not_selected_ids or [])

        if mode == "results":
            selected_group = folium.FeatureGroup(name="Selected Radio Unit Radii", show=True)
            unselected_group = folium.FeatureGroup(name="Unselected Radio Unit Radii", show=False)
        else:
            base_group = folium.FeatureGroup(name="Radio Unit Radii", show=False)

        for location in data:
            unit_id = location.get("ru_name")
            radius = location.get("range_m", default_radius)

            if mode == "results":
                if unit_id in selected_ids:
                    color = "purple"; target = selected_group; opacity = 0.05
                elif unit_id in not_selected_ids:
                    color = "darkpurple"; target = unselected_group; opacity = 0.05
                else:
                    continue
            else:
                color = "purple"; target = base_group; opacity = 0.15

            circle = folium.Circle(location=[location['latitude'], location['longitude']], radius=radius, color=color, fill=True, fill_opacity=opacity, weight=1)
            circle.add_to(target)

        if mode == "results":
            selected_group.add_to(map_object)
            unselected_group.add_to(map_object)
        else:
            base_group.add_to(map_object)

    def map_legend_for_legend(m):
        """Adds a legend to the map with custom shapes for different units for the legend."""

        legend_html = '''
        <style>
            .legend-circle { 
                width: 15px; height: 15px; border-radius: 50%; display: inline-block; 
            }
            .legend-square { 
                width: 15px; height: 15px; display: inline-block; 
            }
            .legend-line { 
                width: 15px; height: 5px; display: inline-block; 
            }
            .legend-pentagon1 {
                width: 15px; height: 15px; background-color: green;
                clip-path: polygon(50% 0%, 100% 38%, 82% 100%, 18% 100%, 0% 38%);
                display: inline-block;
            }
            .legend-pentagon2 {
                width: 15px; height: 15px; background-color: blue;
                clip-path: polygon(50% 0%, 100% 38%, 82% 100%, 18% 100%, 0% 38%);
                display: inline-block;
            }
            .legend-hexagon {
                width: 15px; height: 15px; background-color: black;
                clip-path: polygon(25% 0%, 75% 0%, 100% 50%, 75% 100%, 25% 100%, 0% 50%);
                display: inline-block;
            }
        </style>
        <div style="position: fixed; 
                    bottom: 50px; left: 50px; width: 180px; height: 280px; 
                    background-color: white; z-index:9999; font-size:13px;
                    border:2px solid grey; padding: 10px;">
        <b>Legend</b><br>
        <div><span class="legend-circle" style="background-color:red"></span> RUs (Existing)</div>
        <div><span class="legend-circle" style="background-color:purple"></span> RUs (Candidate)</div>
        <div><span class="legend-pentagon2" style="background-color:blue"></span> DUs (Existing)</div>
        <div><span class="legend-pentagon1" style="background-color:green"></span> DUs (Candidate)</div>
        <div><span class="legend-hexagon"></span> Centralised Units</div>
        <div><span class="legend-line" style="background-color:black"></span> Existing Paths</div>
        <div><span class="legend-line" style="background-color:blue"></span> Road Paths</div>
        <div><span class="legend-line" style="background-color:red"></span> Region Boundary</div>
        <div><span class="legend-square" style="background-color:green"></span> Low Demand</div>
        <div><span class="legend-square" style="background-color:orange"></span> Medium Demand</div>
        <div><span class="legend-square" style="background-color:red"></span> High Demand</div>
        </div>
        '''

        macro = MacroElement()
        macro._template = Template(legend_html)
        m.get_root().add_child(macro)

    def get_map_center_from_roads(road_edges_data):

        latitudes = []
        longitudes = []

        for edge in road_edges_data["road_edges"]:

            for point in edge["geometry"]:

                latitudes.append(point["latitude"])
                longitudes.append(point["longitude"])

        center_lat = (min(latitudes) + max(latitudes)) / 2
        center_lon = (min(longitudes) + max(longitudes)) / 2

        return [center_lat, center_lon]

    def create_map_with_layers():
        """Creates a Folium map with all layers and features."""
        map_centre = get_map_center_from_roads(road_edges_data)
        # Create the map with the specified center and zoom level
        m = folium.Map(location=map_centre, zoom_start=14,tiles=None)

        # Refer to docs/basemaps.md for information about available basemaps.

        # OpenStreetMap (default)
        folium.TileLayer(
            tiles="https://tile.openstreetmap.org/{z}/{x}/{y}.png",
            attr="&copy; <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> contributors",
            name="OpenStreetMap",
            referrer_policy="strict-origin",
        ).add_to(m)

        # CARTO Voyager
        # Requires a personal CARTO API key. See docs/basemaps.md.
        #
        # folium.TileLayer(
        #     tiles="https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png?key=YOUR_KEY",
        #     attr='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>, &copy; <a href="https://carto.com/attributions">CARTO</a>',
        #     subdomains="abcd",
        #     max_zoom=20,
        #     name="CARTO Voyager",
        # ).add_to(m)
        
        add_grid_squares(grid_data, m)
        
        add_existing_paths(m, ru_du_paths, road_edges_data, "RU to DU Paths (Existing)", color="black")
        add_existing_paths(m, du_cu_paths_existing, road_edges_data, "DU to CU Paths (Existing)", color="yellow")
        
        add_legend_feature_group(centralised_units_data["centralised_units"], m, "Centralised Units", lambda _: 'black', marker_type='hexagon')    

        add_legend_feature_group(distributed_units_data_existing["distributed_units_existing"], m, "Distributed Units (Existing)", lambda _: 'blue', marker_type='square', service_attribute='status')
        add_legend_feature_group(distributed_units_data_new["distributed_units_new"], m, "Distributed Units (Candidate)", lambda _: 'green', marker_type='pentagon', service_attribute='status')   
        
        add_legend_feature_group(radio_units_data_existing["radio_units_existing"], m, "Radio Units (Existing)", lambda _: 'red', marker_type='circle')
        add_legend_feature_group(radio_units_data_new["radio_units_new"], m, "Radio Units (Candidate)", lambda _: 'purple', marker_type='circle')
        
        add_roads_to_map(road_edges_data, m)
        
        combined_radio_units_data = radio_units_data_existing["radio_units_existing"] + radio_units_data_new["radio_units_new"]
        add_radio_unit_radii(combined_radio_units_data, m, mode="base")

        folium.LayerControl().add_to(m)
        map_legend_for_legend(m)
        return m

    # Create the map with all layers and features
    m = create_map_with_layers()
    combined_html_map_path = os.path.join(config.MAP_DIR, f"map_legend.html")
    m.save(combined_html_map_path)
    print(f"Combined map with connections has been saved to {combined_html_map_path}")

if __name__ == "__main__":
    build_map_with_legend()