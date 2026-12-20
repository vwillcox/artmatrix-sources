# Tiny FX W: Sound Box for the Art Matrix (see soundbox.py).
# Hold the Boot button while it starts to skip it and keep the board at the REPL.
import sys
import time

from machine import Pin, reset

if Pin(22, Pin.IN, Pin.PULL_UP).value() == 0:
    print("soundbox: Boot held, not starting")
else:
    box = None
    try:
        import soundbox
        box = soundbox.Box()
        box.run()
    except KeyboardInterrupt:
        print("soundbox: stopped")
    except Exception as e:  # write it down, then start again
        sys.print_exception(e)
        try:
            with open("/error.txt", "w") as f:
                sys.print_exception(e, f)
        except OSError:
            pass
        time.sleep(5)
        reset()
    finally:
        if box:
            box.deinit()
