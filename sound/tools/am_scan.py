# Read-only: scan the Qw/ST bus, read the Sound Box's 16 status bytes. Sends nothing.
from machine import I2C, Pin
i2c = I2C(1, sda=Pin(14), scl=Pin(15), freq=400_000)
print("Qw/ST bus:", [hex(a) for a in i2c.scan()])
try:
    head = i2c.readfrom_mem(0x2A, 0, 16, addrsize=16)
    print("status bytes:", list(head))
    print("id %#x version %d ack %d flags %d supply %.2f V free %d kB error %d" % (
        head[0], head[1], head[2], head[3], head[4] / 20, head[5] | head[6] << 8, head[7]))
except OSError as e:
    print("no answer at 0x2a:", e)
