import matplotlib.pyplot as plt
import numpy as np
from matplotlib import image as mpimg

from io_helper import get_robot_path
from math_helper import point_in_triangle

cc = {
    "BLUE": "\033[94m",
    "CYAN": "\033[96m",
    "GREEN": "\033[92m",
    "WARNING": "\033[93m",
    "FAIL": "\033[91m",
    "GRAY": "\033[90m",
    "ENDC": "\033[0m",
}

# Global figure and axis
fig, ax = plt.subplots(figsize=(22, 12))
ax.imshow(mpimg.imread("./2024_field.png"), extent=[0, 54, 0, 27])

"""
Note: The field image is 54 ft x 27 ft. The origin (0, 0) is at the bottom left corner.
The position of the robot is updated every 0.1 seconds.
"""


def draw_paths(path, label):
    """
    Draws a robot's path on the plot.
    """
    # Unzip the path into xs and ys
    xs, ys = zip(*path)

    # Plot the robot's path
    ax.plot(xs, ys, marker="o", label=label)

    ax.legend()


def add_markers(ax, points, marker="D", color="lime", markersize=12):
    for point in points:
        ax.plot(*point, marker=marker, color=color, markersize=markersize)


def did_pass_under_stage(path):
    """
    Checks whether at least three points of a robot's path are inside any triangle (stage) in a list of triangles.
    """
    triangles = [
        [(11.5, 13.5), (18.2, 9.5), (18.2, 17.5)],
        [(42.5, 13.5), (35.8, 9.5), (35.8, 17.5)]
    ]

    for triangle in triangles:
        add_markers(ax, triangle, marker="D", color="lime", markersize=12)

    for triangle in triangles:
        points_inside = 0
        for point in path:
            if point_in_triangle(point, *triangle):
                points_inside += 1
            if points_inside >= 3:
                return True

    return False


def get_speeds(path):
    speeds = []
    for i in range(len(path) - 1):
        # Calculate the distance between two points
        x1, y1 = path[i]
        x2, y2 = path[i + 1]
        distance = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5

        time = 0.1  # Always 0.1 seconds between two points
        speed = np.round(distance / time, 2)
        print(f"{cc['GRAY']}{i / 10}s ({cc['FAIL']}{x2}{cc['GRAY']}, {cc['BLUE']}{y2}{cc['GRAY']}): {cc['CYAN']}{speed} {cc['GRAY']}ft/s{cc['ENDC']}")

        speeds.append(speed)

    return speeds


def get_speed(path, time):
    """
    Returns the speed (ft/s) of the robot at a specific time based on the robot's path.
    :arg path: A list of (x, y) points representing the robot's path.
    :arg time: The time in seconds.
    """

    # Calculate the index of the point in the path closest to the time
    index = int(time * 10)

    # Calculate the distance between two points
    x1, y1 = path[index]
    x2, y2 = path[index + 1]
    distance = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5

    # Calculate the speed
    speed = np.round(distance / 0.1, 2)

    return speed


def get_top_speed(path):
    """
    Returns the top speed (ft/s) of the robot based on the robot's path.
    :arg path: A list of (x, y) points representing the robot's path.
    """

    speeds = get_speeds(path)

    # Calculate the mean and standard deviation of the speeds
    mean_speed = np.mean(speeds)
    print(f"{cc['GRAY']}mean speed: {mean_speed} ft/s{cc['ENDC']}")
    std_dev_speed = np.std(speeds)
    print(f"{cc['GRAY']}std dev speed: {std_dev_speed} ft/s{cc['ENDC']}")

    # Number of standard deviations to consider
    num_std_dev = 2  # TUNABLE: the higher the number, the higher the threshold

    # Calculate the speed threshold
    speed_threshold = mean_speed + num_std_dev * std_dev_speed
    print(f"{cc['GRAY']}speed threshold: {speed_threshold} ft/s{cc['ENDC']}")

    # Filter out speeds that are above the threshold
    top_speed = max(speed for speed in speeds if speed <= speed_threshold)

    return top_speed, np.round(speed_threshold, 2)


def guesstimate_swerve_type(top_speed):
    """
    MK4/i swerve **free** speeds with Kraken X60s-Falcon 500s (avg. between FOC and no-FOC):
        - L1: 12.65-13.35 ft/s
        - L2: 15.25-16.1 ft/s
        - L3: 16.8-17.75 ft/s
        - L4: 20.05-21.15 ft/s

    :param top_speed: The robot's top speed in ft/s.
    :return: A number representing the (L) guesstimated swerve type. -1 if the speed is too high (possible error).
    """

    free_speeds = [
        13.0,  # L1
        15.675,  # L2
        17.275,  # L3
        20.6  # L4
    ]

    drag_compensation_guesstimate = 0  # TUNABLE: the higher the number, the higher the free speed

    # Calculate the free speed with the drag guesstimate
    guesstimated_free_speed = np.round(top_speed / (1 - drag_compensation_guesstimate), 2)

    if guesstimated_free_speed > free_speeds[-1] + 1:
        return -1, guesstimated_free_speed

    # Find the index of the free speed that is closest to the calculated speed
    swerve_type = min(range(len(free_speeds)), key=lambda i: abs(free_speeds[i] - guesstimated_free_speed))

    # +1 since swerve types start from 1, not 0
    return swerve_type + 1, guesstimated_free_speed


# Get the robot path
path_dict = get_robot_path("nyli2_qm1", 2)

# Extract the team name and path from the dictionary
team_name, path = list(path_dict.items())[0]
draw_paths(path, team_name)

"""
SCOUTING FUNCTIONS CALLS
"""

print("Calculating scouting data...")
can_pass_under_stage = did_pass_under_stage(path)
top_speed, threshold = get_top_speed(path)
swerve_type_guesstimate, guesstimated_free_speed = guesstimate_swerve_type(top_speed)

print("--------------------")

print(f"Here's the scouting data for {cc['FAIL']}{team_name}{cc['ENDC']}:")
print(f"- Can pass under stage: {cc['GREEN' if can_pass_under_stage else 'FAIL']}{can_pass_under_stage}{cc['ENDC']}")
print(f"- Filtered (<= {threshold}) top speed: {cc['CYAN']}{top_speed} {cc['GRAY']}ft/s{cc['ENDC']}")
if swerve_type_guesstimate < 0:
    print(f"- {cc['WARNING']}/!\\{cc['ENDC']} Swerve type guesstimate: {cc['WARNING']}Speed too high, possible error{cc['ENDC']}")
print(f"- Swerve type guesstimate: {cc['WARNING']}L{swerve_type_guesstimate}-like" + cc["ENDC"])
print(f"  - Guesstimated free speed: {cc['CYAN']}{guesstimated_free_speed} {cc['GRAY']}ft/s{cc['ENDC']}")

# Show the plot
ax.set_title("AutoScout")
ax.set_xlabel("x (ft)")
ax.set_ylabel("y (ft)")
plt.show()
