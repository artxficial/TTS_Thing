import queue

LOADING_STEPS = 5

# Loading runs on a background thread, which isn't allowed to touch the window,
# so it puts updates here and the window reads them
events = queue.Queue()


def show_progress(step, label):
    events.put(("progress", step, label))