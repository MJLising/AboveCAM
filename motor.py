# motor.py (lazy-init, safe for import)
import threading
import pigpio
import time

# --- Configure pins here (change if you want different GPIOs) ---
# NOTE: these are BCM numbers
MOTOR_PINS = {
    "hor_in1": 7,   # BCM7  (physical pin 26)
    "hor_in2": 8,   # BCM8  (physical pin 24)
    "hor_ena": 19,  # BCM19 PWM-capable (physical pin 35)
}

# PWM frequency in Hz
PWM_FREQ_HZ = 1000

# --- internal state ---
_lock = threading.Lock()
_pi = None
_initialized = False

def _init_pigpio():
    """
    Initialize pigpio and configure pins.
    This is safe to call multiple times; runs only once.
    Raises RuntimeError if pigpio daemon not available or permissions missing.
    """
    global _pi, _initialized
    with _lock:
        if _initialized:
            return
        _pi = pigpio.pi()
        if not _pi.connected:
            # Don't try to silently start daemon — require user to start pigpiod
            raise RuntimeError("Cannot connect to pigpio daemon. Run: sudo systemctl start pigpiod")
        # configure pins as outputs and set PWM freq for ena pin
        for name, pin in MOTOR_PINS.items():
            _pi.set_mode(pin, pigpio.OUTPUT)
            _pi.write(pin, 0)
        # set PWM frequency for enable pin (some drivers ignore frequency; okay)
        _pi.set_PWM_frequency(MOTOR_PINS["hor_ena"], PWM_FREQ_HZ)
        _initialized = True

def _ensure_init():
    if not _initialized:
        _init_pigpio()

# --- Public API ---

def set_motor(left: float = 0.0, right: float = 0.0):
    """
    Set horizontal motor power using the 'left' value (UI compatibility).
    left: -1.0 .. +1.0  (negative = one direction, positive = opposite)
    right is ignored but accepted for compatibility with UI payloads.
    """
    try:
        _ensure_init()
    except Exception as e:
        # re-raise as RuntimeError so server can return clear message
        raise RuntimeError(f"pigpio init error: {e}")

    # clamp input
    power = float(left)
    if power > 1.0:
        power = 1.0
    elif power < -1.0:
        power = -1.0

    duty = int(abs(power) * 255)  # pigpio uses 0-255 dutycycle for set_PWM_dutycycle

    in1 = MOTOR_PINS["hor_in1"]
    in2 = MOTOR_PINS["hor_in2"]
    ena = MOTOR_PINS["hor_ena"]

    if power > 0:
        _pi.write(in1, 1)
        _pi.write(in2, 0)
        _pi.set_PWM_dutycycle(ena, duty)
    elif power < 0:
        _pi.write(in1, 0)
        _pi.write(in2, 1)
        _pi.set_PWM_dutycycle(ena, duty)
    else:
        # stop
        _pi.write(in1, 0)
        _pi.write(in2, 0)
        _pi.set_PWM_dutycycle(ena, 0)

def stop_all():
    """Stop motor immediately."""
    # If not initialized, nothing to do
    if not _initialized:
        return
    _pi.write(MOTOR_PINS["hor_in1"], 0)
    _pi.write(MOTOR_PINS["hor_in2"], 0)
    _pi.set_PWM_dutycycle(MOTOR_PINS["hor_ena"], 0)

def cleanup():
    """Cleanly stop and close pigpio connection (call at program exit)."""
    global _pi, _initialized
    with _lock:
        if _initialized and _pi is not None:
            stop_all()
            _pi.stop()
        _pi = None
        _initialized = False

# quick manual test when running this file directly
if __name__ == "__main__":
    try:
        print("Testing motor: init...")
        _init_pigpio()
        print("Forward 50%")
        set_motor(0.5)
        time.sleep(2)
        print("Backward 50%")
        set_motor(-0.5)
        time.sleep(2)
        print("Stop")
        stop_all()
    except Exception as exc:
        print("ERROR:", exc)
    finally:
        cleanup()
