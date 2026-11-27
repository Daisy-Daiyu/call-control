import time
import threading

def recall(x,wait_time):
    
    last_call_time = 0
    last_args = None
    last_kwargs = None
    event = threading.Event()

    def wrapper(*args,**kwargs):
        nonlocal last_call_time, last_args, last_kwargs
        last_call_time = time.monotonic()
        last_args = args
        last_kwargs = kwargs
        event.set()  # Set the event to allow the thread to continue

    def worker():
        while True:
            event.wait()  # Wait for the event to be set
            event.clear()
            while True:
                c = event.wait(wait_time)  # Wait for the event to be set
                if c:  # Check if the event is set without blocking
                    event.clear()  # Clear the event for future use
                else:
                    x(*last_args, **last_kwargs)  # Call the function with the last arguments
                    break  # Exit the loop if the event is not set within the timeout
           
    t = threading.Thread(target=worker)
    t.start()
    return wrapper

call_control = recall(a, 5)
call_control(*args, **kwargs)


