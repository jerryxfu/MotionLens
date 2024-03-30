import matplotlib.pyplot as plt
from matplotlib import image as mpimg

from motionlens.io.robot import get_robot
from motionlens.io.plot import save_plot

file_name = "nyli2_qm1"

# Get the robot paths
robot_paths = get_robot(file_name)

# Create a new figure
plt.figure(figsize=(22, 12))

# Plot the background image
plt.imshow(mpimg.imread("./2024_field.png"), extent=[0, 54, 0, 27])

# For each robot path
for team_key, path in robot_paths.items():
    # Unzip the path into xs and ys
    xs, ys = zip(*path)

    # Plot the robot's path
    plt.plot(xs, ys, marker="o", label=team_key.upper())

plt.title("Robot Paths")
plt.xlabel("x (ft)")
plt.ylabel("y (ft)")

plt.legend()

save_plot(file_name, plt)
plt.show()
