"""ESP32 GSR instrument adapter using the unchanged firmware protocol.

Protocol facts used (observable behavior only):
* UDP: `S` start (resets the buffer), `E` stop, `M:<n>` marker; no replies.
* TCP: connecting returns the whole buffer as `ms;value;marker` lines, then the device closes.
"""
