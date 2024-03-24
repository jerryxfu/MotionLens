import json
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, LinearSegmentedColormap
from scipy.ndimage import gaussian_filter

# Load the data
with open('response.json', 'r') as f:
    response_data = json.load(f)

# Calculate the number of robots
num_robots = sum([len(response_data['alliances'][alliance]) for alliance in response_data['alliances']])

# Create a grid of subplots with larger size
fig, axs = plt.subplots(nrows=int(np.ceil(num_robots / 2)), ncols=2, figsize=(20, 10 * np.ceil(num_robots / 2)))

# Flatten the array of axes
axs = axs.flatten()

# Create a custom colormap
cmap = LinearSegmentedColormap.from_list("mycmap", ["white", "green", "yellow", "red"])

# For each robot
i = 0
for alliance in response_data['alliances']:
    for robot in response_data['alliances'][alliance]:
        # Get the xs and ys arrays
        xs = np.array(robot['xs'])
        ys = np.array(robot['ys'])

        # Create a boolean mask to filter out null values
        mask = np.logical_and(np.isfinite(xs), np.isfinite(ys))

        # Create a 2D histogram ignoring null values
        heatmap, xedges, yedges = np.histogram2d(xs[mask], ys[mask], bins=50, range=[(0, 57), (0, 24)])

        # Apply Gaussian filter to the heatmap to create a diffused effect
        heatmap = gaussian_filter(heatmap, sigma=0.25)

        # Apply a threshold to the heatmap data
        threshold = np.percentile(heatmap, 95)  # Adjust this value as needed
        heatmap[heatmap < threshold] = 0

        # Plot the heatmap
        im = axs[i].imshow(heatmap, origin='lower', extent=[0, 57, 0, 24], cmap=cmap, interpolation='nearest', norm=LogNorm())
        axs[i].set_title(f'Heatmap for {robot["team_key"]}')

        # Set the number of ticks on the x and y axes
        axs[i].set_xticks(np.arange(0, 58, 5))
        axs[i].set_yticks(np.arange(0, 25, 5))

        i += 1

# Remove unused subplots
for j in range(i, len(axs)):
    fig.delaxes(axs[j])

# Create a colorbar for the entire figure
cbar = fig.colorbar(im, ax=axs.ravel().tolist(), label='Frequency', orientation='horizontal')
cbar.ax.set_position([0.1, 0.1, 0.8, 0.04])  # Adjust the position of the colorbar

plt.show()
