import json
import numpy as np


def get_robot_paths(file_name):
    # Load the data
    with open("./input/" + file_name + ".json", "r") as f:
        response_data = json.load(f)

    robot_paths = {}

    # For each robot
    for alliance in response_data["alliances"]:
        for robot in response_data["alliances"][alliance]:
            # Get the xs and ys arrays
            xs = np.array(robot["xs"])
            ys = np.array(robot["ys"])

            # Combine xs and ys into a list of tuples
            path = list(zip(xs, ys))

            # Add the path to the dictionary
            robot_paths[robot["team_key"]] = path

    return robot_paths
