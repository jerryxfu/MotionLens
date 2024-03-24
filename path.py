import os
import matplotlib.pyplot as plt
import matplotlib.image as mpimg
import numpy as np
import json

dataIn = "nyli2_qm1"

# Load the data
with open("./input/" + dataIn + ".json", "r") as f:
    response_data = json.load(f)

# Load the background image
bg_img = mpimg.imread("./2024_field.png")

# Create a new figure
plt.figure(figsize=(22, 12))

# Plot the background image
plt.imshow(bg_img, extent=[0, 54, 0, 27])

# For each robot
for alliance in response_data["alliances"]:
    for robot in response_data["alliances"][alliance]:
        # Get the xs and ys arrays
        xs = np.array(robot["xs"])
        ys = np.array(robot["ys"])

        # Plot the robot's path
        plt.plot(xs, ys, marker="o")

# Set the title and labels
plt.title("Robot Paths")
plt.xlabel("x (ft)")
plt.ylabel("y (ft)")

# Save the plot
output_dir = "./output"
os.makedirs(output_dir, exist_ok=True)  # Ensure the directory exists
plt.savefig(os.path.join(output_dir, "paths_" + dataIn + ".png"))

plt.show()
