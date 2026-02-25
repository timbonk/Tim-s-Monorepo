import threading
from logger import Backend
from traceback import format_exc

def run_in_thread_with_error_handling(target_func, callback_on_error=None, **kwargs):
    """
    Runs a function in a background thread with error handling.
    
    Args:
        target_func: Function to run in background
        callback_on_error: Function to call if an error occurs
        **kwargs: Arguments to pass to the target function
    """
    def wrapped_func():
        try:
            target_func(**kwargs)
        except Exception as e:
            Backend.error(f"Error in background thread: {str(e)}, traceback: {format_exc()}")
            if callback_on_error:
                callback_on_error(e, **kwargs)
    
    thread = threading.Thread(target=wrapped_func, daemon=True)
    thread.start()
    return thread
