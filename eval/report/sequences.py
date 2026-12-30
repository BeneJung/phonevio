"""The report's sequences: short name -> folder in the work folder, and the groups used in the report."""

from __future__ import annotations

EUROC = {
    "MH_01": "MH_01_easy",
    "MH_02": "MH_02_easy",
    "MH_03": "MH_03_medium",
    "MH_04": "MH_04_difficult",
    "MH_05": "MH_05_difficult",
    "V1_01": "V1_01_easy",
    "V1_02": "V1_02_medium",
    "V1_03": "V1_03_difficult",
    "V2_01": "V2_01_easy",
    "V2_02": "V2_02_medium",
    "V2_03": "V2_03_difficult",
}

FOLDER = {q: f"euroc-{f}" for q, f in EUROC.items()}
FOLDER.update({f"room{i}": f"tumvi-room{i}" for i in range(1, 7)})
FOLDER.update({f"corridor{i}": f"tumvi-corridor{i}" for i in range(1, 6)})
FOLDER.update({"hilti-exp14": "hilti-exp14_basement_2", "hilti-uzh2": "hilti-uzh_tracking_area_2"})

ROOMS = [f"room{i}" for i in range(1, 7)]
CORRIDORS = [f"corridor{i}" for i in range(1, 6)]
HILTI = ["hilti-exp14", "hilti-uzh2"]
# EuRoC and TUM-VI (Table 2 without Hilti); development = MH_01, V1_01, the rooms and Hilti
REPORT = list(EUROC) + ROOMS + CORRIDORS
TEST = ["MH_02", "MH_03", "MH_04", "MH_05", "V1_02", "V1_03", "V2_01", "V2_02", "V2_03"]

# time-offset test: IMU clock shifted by d ms on four test flights
OFFSET_SEQS = ["MH_03", "MH_05", "V1_02", "V2_02"]
OFFSET_TAG = {-30: "offm30", -10: "offm10", 10: "offp10", 30: "offp30"}
