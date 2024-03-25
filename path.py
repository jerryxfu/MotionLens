import os
import matplotlib.pyplot as plt
from matplotlib import image as mpimg

from io_helper import get_robot_paths

file_name = "nyli2_qm1"

# Get the robot paths
robot_paths = get_robot_paths(file_name)

# Create a new figure
plt.figure(figsize=(22, 12))

# Plot the background image
plt.imshow(mpimg.imread("./2024_field.png"), extent=[0, 54, 0, 27])

# For each robot path
for team_key, path in robot_paths.items():
    # Unzip the path into xs and ys
    xs, ys = zip(*path)

    # Plot the robot's path
    plt.plot(xs, ys, marker="o", label=team_key)

plt.title("Robot Paths")
plt.xlabel("x (ft)")
plt.ylabel("y (ft)")

plt.legend()

output_dir = "./output"
os.makedirs(output_dir, exist_ok=True)
plt.savefig(os.path.join(output_dir, "paths_" + file_name + ".png"))

plt.show()
