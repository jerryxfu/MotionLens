import matplotlib.pyplot as plt
from matplotlib import image as mpimg

from io_helper import get_robot_path
from math_helper import point_in_triangle

# Global figure and axis
fig, ax = plt.subplots(figsize=(22, 12))
ax.imshow(mpimg.imread("./2024_field.png"), extent=[0, 54, 0, 27])


def draw_paths(robot_paths):
    """
    Draws a robot's path or multiple robot paths on the plot.
    """
    # If a single path is provided, wrap it in a dictionary
    if isinstance(robot_paths, list):
        robot_paths = {"single_path": robot_paths}

    for team_key, path in robot_paths.items():
        # Unzip the path into xs and ys
        xs, ys = zip(*path)

        # Plot the robot's path
        ax.plot(xs, ys, marker="o", label=team_key)

    ax.legend()


def add_markers(ax, points, marker="D", color="lime", markersize=12):
    """
    Adds markers to the plot.
    """
    for point in points:
        ax.plot(*point, marker=marker, color=color, markersize=markersize)


def did_pass_under_stage(robot_paths):
    """
    Checks whether at least three points of a robot's path are inside any triangle in a list of triangles.
    """
    triangles = [
        [(11.5, 13.5), (18.2, 9.5), (18.2, 17.5)],
        [(42.5, 13.5), (35.8, 9.5), (35.8, 17.5)]
    ]

    for triangle in triangles:
        add_markers(ax, triangle, marker="D", color="lime", markersize=12)

    for robot_path in robot_paths.values():
        for triangle in triangles:
            points_inside = 0
            for point in robot_path:
                if point_in_triangle(point, *triangle):
                    points_inside += 1
                if points_inside >= 3:
                    return True

    return False


# Get the robot paths
robot_path = get_robot_path("nyli2_qm1", 2)
# Draw the path
draw_paths(robot_path)

"""
SCOUTING FUNCTIONS CALLS
"""
can_pass_under_stage = did_pass_under_stage(robot_path)
print(f"Can pass under stage: {can_pass_under_stage}")

# Show the plot
ax.set_title("AutoScout")
ax.set_xlabel("x (ft)")
ax.set_ylabel("y (ft)")
plt.show()
