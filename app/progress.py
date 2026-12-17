LOADING_STEPS = 6
BAR_WIDTH = 30


def show_progress(step, label):
    filled = BAR_WIDTH * step // LOADING_STEPS
    bar = "#" * filled + "-" * (BAR_WIDTH - filled)
    print(f"\r[{bar}] {step}/{LOADING_STEPS}  {label:<40}", end="", flush=True)