import os


def save_plot(file_name, plt, sub_dir=None):
    output_dir = "../../output"
    if sub_dir is not None:
        output_dir = os.path.join(output_dir, sub_dir)
    os.makedirs(output_dir, exist_ok=True)

    plt.savefig(os.path.join(output_dir, file_name + ".png"))
    plt.show()
