import ctypes

user32 = ctypes.windll.user32


def get_active_window():
    return user32.GetForegroundWindow()


def switch_to(target_window):
    # Windows only lets the app you're currently using hand over keyboard focus,
    # so this briefly joins that app's input thread to make the switch allowed
    current_window = get_active_window()
    current_thread = user32.GetWindowThreadProcessId(current_window, None)
    our_thread = ctypes.windll.kernel32.GetCurrentThreadId()
    user32.AttachThreadInput(current_thread, our_thread, True)
    user32.BringWindowToTop(target_window)
    user32.SetForegroundWindow(target_window)
    user32.AttachThreadInput(current_thread, our_thread, False)