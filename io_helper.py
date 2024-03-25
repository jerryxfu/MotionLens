import json
import numpy as np


def get_robot_path(file_name, team_identifier=None):
    # Load the data
    with open("./input/" + file_name + ".json", "r") as f:
        response_data = json.load(f)

    robot_paths = []
    team_keys = []

    for alliance in response_data["alliances"]:
        for robot in response_data["alliances"][alliance]:
            # Get the xs and ys arrays
            xs = np.array(robot["xs"])
            ys = np.array(robot["ys"])

            # Combine xs and ys into a list of tuples
            path = list(zip(xs, ys))

            # Add the path to the list
            robot_paths.append(path)
            team_keys.append(robot["team_key"])

    # If a team identifier is provided
    if team_identifier is not None:
        # If the team identifier is an integer, use it as an index
        if isinstance(team_identifier, int):
            return {team_keys[team_identifier]: robot_paths[team_identifier]}
        # If the team identifier is a string, use it as a team name
        elif isinstance(team_identifier, str):
            index = team_keys.index(team_identifier)
            return {team_keys[index]: robot_paths[index]}

    # If no team identifier is provided, return all paths
    return dict(zip(team_keys, robot_paths))
