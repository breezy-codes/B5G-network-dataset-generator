import os

current_dir = os.path.dirname(os.path.abspath(__file__))
map_dir = os.path.join(current_dir, "maps")
data_dir = os.path.join(current_dir, "dataset")
os.makedirs(map_dir, exist_ok=True)
os.makedirs(data_dir, exist_ok=True)

from scripts.collect_roads import collect_roads
from scripts.generate_devices import generate_devices
from scripts.generate_hotspots import generate_hotspots
from scripts.generate_users import generate_users
from scripts.generate_demands import generate_demands
from scripts.generate_backup_RUs import generate_backup_rus
from scripts.build_all_paths import build_all_paths
from scripts.build_map_legend import build_map_with_legend
from scripts.generate_dataset_summary import generate_dataset_summary

def main():

    print("================================================")
    print("Generating Dataset")
    print("================================================")

    print("Collecting road data...")
    collect_roads()

    print("Generating demand points...")
    generate_demands()

    print("Generating device placements...")
    generate_devices()

    print("Generating hotspots...")
    generate_hotspots()

    print("Generating backup radio units...")
    generate_backup_rus()

    print("Generating users...")
    generate_users()

    print("Building all paths...")
    build_all_paths()

    print("Generating map with legend...")
    build_map_with_legend()

    print("Generating dataset summary...")
    generate_dataset_summary()

    print("================================================")
    print("Dataset Generation Complete")
    print("================================================")

if __name__ == "__main__":
    main()