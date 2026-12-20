# Sound Box: the Tiny FX W end of Art Matrix background sounds.
#
# The Art Matrix talks to this board over the Qw/ST cable (I2C, this board answering at
# ADDRESS). Plugins send cues: keep a looping bed playing in a slot, play a one-off sound
# (now or after a delay), set the volume. Up to 10 sounds are mixed here and played
# through the speaker. When the cues stop (the plugin went off screen, the display was
# switched off) everything fades out and the amp is switched off.
#
# The sounds themselves live in /sounds as WAV files: IMA ADPCM (4-bit, what the bank
# tool makes) or 16-bit PCM, mono, 22050 Hz. The Art Matrix keeps the master copy on its
# SD card and copies over whatever is missing or changed, a piece at a time.
#
# The I2C memory the Art Matrix reads and writes (16-bit addresses):
#   0x00 ID, 0x01 VERSION, 0x02 the last packet handled (its seq), 0x03 flags,
#   0x04 supply volts x20, 0x05-06 free flash kB, 0x07 last error, 0x08-0b bank id,
#   0x10-0x3f the reply to the last packet that has one.
#   0x40 a packet: seq, type, length (2 bytes, little-endian), then the payload.
# The Art Matrix sends one packet and waits until 0x02 shows its seq before the next.
import binascii
import gc
import os
import struct
import time

import micropython
from machine import ADC, I2CTarget, I2S, Pin

ADDRESS = 0x2A
ID = 0xA5
VERSION = 1
RATE = 22050
FRAME = 512  # samples mixed at a time (23 ms)
RING = 8192  # bytes of I2S buffer: 186 ms of sound queued ahead
VOICES = 10
QUIET_AFTER_MS = 1500  # no cue for this long: fade everything out
FADE_OUT_MS = 900
AMP_OFF_MS = 1500  # silent this long: amp off
LOW_SUPPLY = 4.2  # volts: under this the board is on the Qw/ST's 3.3 V, so keep it quiet
LOW_SUPPLY_MAX = 1200  # the loudest master gain then, of 4096
DIR = "/sounds"
PACKET = 0x40
PACKET_MAX = 1024

# flags
PLAYING = 1
SYNCING = 2
CAPPED = 4
MISSING = 8

# errors
E_OK, E_MISSING, E_SPACE, E_OFFSET, E_CRC, E_PACKET, E_FILE = range(7)

STEPS = (7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60,
         66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190, 209, 230, 253, 279, 307, 337, 371,
         408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707,
         1878, 2066, 2272, 2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132,
         7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500, 20350, 22385, 24623,
         27086, 29794, 32767)


# ------------------------------------------------------------------ the fast parts
@micropython.viper
def adpcm_block(src: ptr8, nbytes: int, dst: ptr16, steps: ptr16) -> int:
    # one mono IMA ADPCM block (a 4-byte header, then two samples a byte, low nibble first)
    # into 16-bit samples. Returns how many samples it made
    pred = src[0] | (src[1] << 8)
    if pred > 32767:
        pred -= 65536
    idx = src[2]
    if idx > 88:
        idx = 88
    dst[0] = pred
    o = 1
    i = 4
    while i < nbytes:
        b = src[i]
        half = 0
        while half < 2:
            nib = (b >> (half << 2)) & 15
            step = steps[idx]
            diff = step >> 3
            if nib & 4:
                diff += step
            if nib & 2:
                diff += step >> 1
            if nib & 1:
                diff += step >> 2
            if nib & 8:
                pred -= diff
                if pred < -32768:
                    pred = -32768
            else:
                pred += diff
                if pred > 32767:
                    pred = 32767
            k = nib & 7
            if k < 4:
                idx -= 1
                if idx < 0:
                    idx = 0
            else:
                idx += (k - 3) << 1
                if idx > 88:
                    idx = 88
            dst[o] = pred
            o += 1
            half += 1
        i += 1
    return o


@micropython.viper
def mix_into(acc: ptr32, a0: int, src: ptr16, s0: int, n: int, gain: int, step: int, target: int) -> int:
    # add n samples, scaled by a gain (2^20 = 1) that moves by step a sample towards target.
    # Returns the gain it ended on
    i = 0
    while i < n:
        s = src[s0 + i]
        if s > 32767:
            s -= 65536
        k = a0 + i
        acc[k] = acc[k] + ((s * (gain >> 8)) >> 12)
        if gain != target:
            gain += step
            if step > 0:
                if gain > target:
                    gain = target
            elif gain < target:
                gain = target
        i += 1
    return gain


@micropython.viper
def mix_half(acc: ptr32, a0: int, src: ptr16, p: int, n: int, avail: int, gain: int, step: int, target: int) -> int:
    # as mix_into, for a sound at half the rate: p counts half samples, and the odd ones
    # are the average of their neighbours
    i = 0
    while i < n:
        j = p >> 1
        s = src[j]
        if s > 32767:
            s -= 65536
        if (p & 1) and j + 1 < avail:
            t = src[j + 1]
            if t > 32767:
                t -= 65536
            s = (s + t) >> 1
        k = a0 + i
        acc[k] = acc[k] + ((s * (gain >> 8)) >> 12)
        if gain != target:
            gain += step
            if step > 0:
                if gain > target:
                    gain = target
            elif gain < target:
                gain = target
        p += 1
        i += 1
    return gain


@micropython.viper
def finish(acc: ptr32, out: ptr16, n: int, master: int):
    # the mix, scaled by the master gain (4096 = 1), clipped into 16 bits; clears acc
    i = 0
    while i < n:
        v = (acc[i] * master) >> 12
        if v > 32767:
            v = 32767
        elif v < -32768:
            v = -32768
        out[i] = v
        acc[i] = 0
        i += 1


# ------------------------------------------------------------------ sounds
ONE = 1 << 20
headers = {}  # name: (fmt, data start, data length, block align, rate)


def header(name):
    got = headers.get(name)
    if got:
        return got
    with open(DIR + "/" + name + ".wav", "rb") as f:
        riff = f.read(12)
        if riff[0:4] != b"RIFF" or riff[8:12] != b"WAVE":
            raise ValueError("not a wav")
        fmt = align = None
        while True:
            head = f.read(8)
            if len(head) < 8:
                raise ValueError("no data")
            kind = head[0:4]
            size = struct.unpack("<I", head[4:8])[0]
            if kind == b"fmt ":
                body = f.read(size)
                tag, channels, rate, _byte_rate, align = struct.unpack_from("<HHIIH", body)
                if channels != 1 or tag not in (1, 0x11):
                    raise ValueError("needs mono PCM or IMA ADPCM")
                if rate != RATE and rate * 2 != RATE:
                    print("soundbox:", name, "is", rate, "Hz, plays at", RATE)
                fmt = tag
                hz = rate
                if size & 1:
                    f.read(1)
            elif kind == b"data":
                if fmt is None:
                    raise ValueError("data before fmt")
                got = (fmt, f.tell(), size, align, hz)
                headers[name] = got
                return got
            else:
                f.seek(size + (size & 1), 1)


class Voice:
    def __init__(self):
        self.buf = bytearray(2048 + 4)  # decoded samples (an ADPCM block of 512 makes 1017)
        self.blk = bytearray(512)
        self.f = None
        self.name = None
        self.slot = -1  # a bed's slot, -1 a one-off (or a bed fading away)
        self.half = False
        self.avail = 0  # samples in buf
        self.idx = 0
        self.gain = 0
        self.target = 0
        self.step = 0
        self.start_at = 0
        self.loop = False
        self.left = 0  # bytes of sound data still to read

    def start(self, name, gain, slot, loop, start_at, fade_ms, random_start):
        fmt, data, length, align, rate = header(name)
        self.half = rate * 2 == RATE  # 11025 Hz: each sample plays twice, smoothed
        if fmt == 0x11 and align > len(self.blk):
            raise ValueError("ADPCM blocks bigger than 512")
        self.stop()
        self.f = open(DIR + "/" + name + ".wav", "rb")
        self.fmt, self.data, self.length, self.align = fmt, data, length, align
        self.name = name
        self.slot = slot
        self.loop = loop
        self.start_at = start_at
        self.avail = self.idx = 0
        skip = 0
        if random_start and fmt == 0x11 and length > align * 4:
            skip = (time.ticks_us() * 7919 % (length // align)) * align
        elif random_start and fmt == 1 and length > 8192:
            skip = (time.ticks_us() * 7919 % (length // 2048)) * 2048
        self.f.seek(data + skip)
        self.left = length - skip
        if fade_ms > 0:
            self.fade_to(gain, fade_ms, from_silence=True)
        else:
            self.gain = self.target = gain
            self.step = 0

    def fade_to(self, gain, fade_ms, from_silence=False):
        if from_silence:
            self.gain = 0
        self.target = gain
        samples = max(1, fade_ms * RATE // 1000)
        self.step = (gain - self.gain) // samples
        if self.step == 0 and gain != self.gain:
            self.step = 1 if gain > self.gain else -1

    def stop(self):
        if self.f:
            self.f.close()
        self.f = None
        self.name = None
        self.slot = -1

    def refill(self):
        if self.left <= 0:
            if not self.loop:
                return False
            self.f.seek(self.data)
            self.left = self.length
        if self.fmt == 0x11:
            want = min(self.align, self.left)
            n = self.f.readinto(memoryview(self.blk)[:want])
            if n < 4:
                self.left = 0
                return self.refill() if self.loop else False
            self.left -= n
            self.avail = adpcm_block(self.blk, n, self.buf, STEP_TABLE)
        else:
            want = min(2048, self.left) & ~1
            n = self.f.readinto(memoryview(self.buf)[:want])
            if n < 2:
                self.left = 0
                return self.refill() if self.loop else False
            self.left -= n
            self.avail = n >> 1
        self.idx = 0
        return True

    def mix(self, acc, n, clock):
        # adds its part of the frame starting at sample `clock`. False once it has finished
        if self.start_at >= clock + n:
            return True
        off = self.start_at - clock if self.start_at > clock else 0
        if self.half:
            while off < n:
                if self.idx >= self.avail << 1 and not self.refill():
                    return False
                take = min(n - off, (self.avail << 1) - self.idx)
                self.gain = mix_half(acc, off, self.buf, self.idx, take, self.avail, self.gain, self.step,
                                     self.target)
                self.idx += take
                off += take
            return not (self.gain <= 0 and self.target <= 0)
        while off < n:
            if self.idx >= self.avail and not self.refill():
                return False
            take = min(n - off, self.avail - self.idx)
            self.gain = mix_into(acc, off, self.buf, self.idx, take, self.gain, self.step, self.target)
            self.idx += take
            off += take
        # faded right out: done
        return not (self.gain <= 0 and self.target <= 0)


STEP_TABLE = None


class Box:
    def __init__(self):
        global STEP_TABLE
        import array
        STEP_TABLE = array.array("H", STEPS)
        try:
            os.mkdir(DIR)
        except OSError:
            pass
        self.mem = bytearray(PACKET + 4 + PACKET_MAX)
        self.mem[0] = ID
        self.mem[1] = VERSION
        self.state = bytearray(2)  # [0] a write ended, [1] the I2S wants more
        self.voices = [Voice() for _ in range(VOICES)]
        self.playing = []
        self.acc = array.array("i", [0] * FRAME)
        self.outs = [bytearray(FRAME * 2), bytearray(FRAME * 2)]
        self.out_n = 0
        self.clock = 0  # samples mixed so far
        self.master = 2048
        self.asked = 2048  # what the Art Matrix asked for
        self.cue_at = time.ticks_ms() - 100000
        self.silent_at = time.ticks_ms()
        self.quieting = False
        self.last_seq = -1
        self.flags = 0
        self.error = E_OK
        self.part = None  # a file being received: [file, name, size, crc, written, running crc]
        self.kept = None
        self.index = {}
        self.bank = 0
        self.load_index()
        self.free_kb = self.free_bytes() // 1024
        self.amp = Pin(21, Pin.OUT, value=0)
        self.supply = ADC(Pin(28))
        self.volts = 5.0
        self.i2s = None
        self.target = I2CTarget(0, ADDRESS, mem=self.mem, mem_addrsize=16, scl=Pin(17), sda=Pin(16))
        self.target.irq(self._i2c, trigger=I2CTarget.IRQ_END_WRITE, hard=True)
        self.status()

    # -------------------------------------------------- interrupts: only set flags
    def _i2c(self, t):
        self.state[0] = 1

    def _i2s(self, _):
        self.state[1] = 1

    # -------------------------------------------------- the speaker
    def audio_on(self):
        if self.i2s:
            return
        self.i2s = I2S(0, sck=Pin(19), ws=Pin(20), sd=Pin(18), mode=I2S.TX, bits=16,
                       format=I2S.MONO, rate=RATE, ibuf=RING)
        self.i2s.irq(self._i2s)
        self.amp.on()
        self.state[1] = 1

    def audio_off(self):
        for v in self.playing:
            v.stop()
        self.playing = []
        if self.i2s:
            self.amp.off()
            self.i2s.deinit()
            self.i2s = None

    def now(self):
        # the sample being heard about now: what was mixed, less what is still queued
        return self.clock - RING // 2

    def mix(self):
        self.state[1] = 0
        acc = self.acc
        clock = self.clock
        keep = []
        for v in self.playing:
            try:
                alive = v.mix(acc, FRAME, clock)
            except OSError as e:
                print("soundbox: read failed", v.name, e)
                alive = False
            if alive:
                keep.append(v)
            else:
                v.stop()
        self.playing = keep
        out = self.outs[self.out_n]
        self.out_n ^= 1
        finish(acc, out, FRAME, self.master)
        self.i2s.write(out)
        self.clock = clock + FRAME

    def free_voice(self):
        for v in self.voices:
            if v not in self.playing:
                return v
        # all busy: take the oldest one-off
        for v in self.playing:
            if v.slot < 0:
                v.stop()
                self.playing.remove(v)
                return v
        return None

    def bed(self, slot, name, gain, fade_ms):
        current = None
        for v in self.playing:
            if v.slot == slot:
                current = v
        if current and current.name == name and gain > 0:
            current.fade_to(gain, fade_ms)
            return
        if current:
            current.slot = -1
            current.loop = False
            current.fade_to(0, fade_ms)
        if name == "-" or gain <= 0:
            return
        self.start(name, gain, slot, True, 0, fade_ms, True)

    def start(self, name, gain, slot, loop, delay_ms, fade_ms, random_start):
        if self.flags & SYNCING:
            return
        v = self.free_voice()
        if v is None:
            return
        at = max(self.clock, self.now() + delay_ms * RATE // 1000) if delay_ms else self.clock
        try:
            v.start(name, gain, slot, loop, at, fade_ms, random_start)
        except (OSError, ValueError) as e:
            print("soundbox: can't play", name, e)
            self.error = E_MISSING
            self.flags |= MISSING
            return
        self.playing.append(v)
        self.audio_on()

    # -------------------------------------------------- packets
    def packet(self):
        self.state[0] = 0
        mem = self.mem
        seq = mem[PACKET]
        kind = mem[PACKET + 1]
        if seq == self.last_seq or kind == 0:
            return  # a read sets its address with a write: nothing new
        n = mem[PACKET + 2] | (mem[PACKET + 3] << 8)
        if n > PACKET_MAX:
            self.error = E_PACKET
        else:
            body = bytes(mem[PACKET + 4:PACKET + 4 + n])
            try:
                self.handle(kind, body)
            except Exception as e:  # a bad packet mustn't stop the sound
                print("soundbox: packet", chr(kind), "failed:", repr(e))
                self.error = E_PACKET
        self.last_seq = seq
        self.status()
        mem[2] = seq

    def reply(self, data):
        self.mem[0x10:0x10 + len(data)] = data

    def handle(self, kind, body):
        if kind == 0x43:  # C: cues, one a line
            self.cue_at = time.ticks_ms()
            self.quieting = False
            for line in body.decode().split("\n"):
                self.cue(line.split())
        elif kind == 0x53:  # S: a sync begins
            self.sync_mode(True)
            self.kept = set()
        elif kind == 0x51:  # Q: size crc name -> [1] if it is here and the same
            size, crc = struct.unpack_from("<II", body)
            name = body[8:].decode()
            same = self.index.get(name) == (size, crc)
            if same and self.kept is not None:
                self.kept.add(name)
            self.reply(b"\x01" if same else b"\x00")
        elif kind == 0x58:  # X: delete every sound the sync didn't ask to keep
            if self.kept is not None:
                for name in list(self.index):
                    if name not in self.kept:
                        self.remove(name)
                self.save_index()
                self.free_kb = self.free_bytes() // 1024
        elif kind == 0x4F:  # O: size crc name: a file begins
            size, crc = struct.unpack_from("<II", body)
            name = body[8:].decode()
            self.sync_mode(True)
            self.drop_part()
            if size + 16384 > self.free_bytes():
                self.error = E_SPACE
                self.reply(b"\x00")
                return
            self.part = [open(DIR + "/.part", "wb"), name, size, crc, 0, 0]
            self.reply(b"\x01")
        elif kind == 0x44:  # D: offset, then data
            p = self.part
            offset = struct.unpack_from("<I", body)[0]
            if p is None or offset != p[4]:
                self.error = E_OFFSET
                self.reply(struct.pack("<BI", 0, p[4] if p else 0))
                return
            data = memoryview(body)[4:]
            p[0].write(data)
            p[4] += len(data)
            p[5] = binascii.crc32(data, p[5])
            self.reply(struct.pack("<BI", 1, p[4]))
        elif kind == 0x46:  # F: the file is all here
            p = self.part
            if p is None:
                self.reply(b"\x00")
                return
            p[0].close()
            self.part = None
            if p[4] != p[2] or (p[5] & 0xFFFFFFFF) != p[3]:
                os.remove(DIR + "/.part")
                self.error = E_CRC
                self.reply(b"\x00")
                return
            self.remove(p[1])
            os.rename(DIR + "/.part", DIR + "/" + p[1] + ".wav")
            self.index[p[1]] = (p[2], p[3])
            if self.kept is not None:
                self.kept.add(p[1])
            self.save_index()
            self.free_kb = self.free_bytes() // 1024
            self.reply(b"\x01")
        elif kind == 0x45:  # E: the sync is done; its bank id
            self.bank = struct.unpack_from("<I", body)[0]
            with open(DIR + "/bank.txt", "w") as f:
                f.write(str(self.bank))
            self.kept = None
            self.sync_mode(False)
        elif kind == 0x41:  # A: abandon a sync
            self.drop_part()
            self.kept = None
            self.sync_mode(False)
        else:
            self.error = E_PACKET

    def cue(self, w):
        if not w:
            return
        c = w[0]
        if c == "b" and len(w) >= 4:  # b slot name gain [fade_ms]
            self.bed(int(w[1]), w[2], int(w[3]) * ONE // 255, int(w[4]) if len(w) > 4 else 1000)
        elif c == "p" and len(w) >= 3:  # p name gain [delay_ms]
            self.start(w[1], int(w[2]) * ONE // 255, -1, False, int(w[3]) if len(w) > 3 else 0, 0, False)
        elif c == "v" and len(w) >= 2:  # v master (0-255)
            self.asked = min(4096, int(w[1]) * 4096 // 255)
            self.set_master()
        elif c == "x":  # everything off, quickly
            for v in self.playing:
                v.slot = -1
                v.loop = False
                v.fade_to(0, 300)
        # "k" (keep going) needs nothing: any packet of cues counts

    def set_master(self):
        cap = LOW_SUPPLY_MAX if self.volts < LOW_SUPPLY else 4096
        self.master = min(self.asked, cap)
        self.flags = (self.flags | CAPPED) if self.asked > cap else (self.flags & ~CAPPED)

    def sync_mode(self, on):
        if on and not self.flags & SYNCING:
            self.audio_off()  # writing flash stalls the board; quiet beats stutter
            self.flags |= SYNCING
        elif not on:
            self.flags &= ~SYNCING
            self.flags &= ~MISSING

    def drop_part(self):
        if self.part:
            self.part[0].close()
            self.part = None
            try:
                os.remove(DIR + "/.part")
            except OSError:
                pass

    def remove(self, name):
        headers.pop(name, None)
        self.index.pop(name, None)
        try:
            os.remove(DIR + "/" + name + ".wav")
        except OSError:
            pass

    def load_index(self):
        try:
            with open(DIR + "/index.txt") as f:
                for line in f:
                    w = line.split()
                    if len(w) == 3:
                        self.index[w[0]] = (int(w[1]), int(w[2]))
        except OSError:
            pass
        try:
            with open(DIR + "/bank.txt") as f:
                self.bank = int(f.read().strip() or 0)
        except (OSError, ValueError):
            self.bank = 0

    def save_index(self):
        with open(DIR + "/index.txt", "w") as f:
            for name, (size, crc) in self.index.items():
                f.write("%s %d %d\n" % (name, size, crc))

    def free_bytes(self):
        s = os.statvfs("/")
        return s[0] * s[3]

    def status(self):
        mem = self.mem
        flags = self.flags & ~PLAYING
        if self.playing:
            flags |= PLAYING
        self.flags = flags
        mem[3] = flags
        mem[4] = min(255, int(self.volts * 20))
        free = self.free_kb
        mem[5] = free & 0xFF
        mem[6] = (free >> 8) & 0xFF
        mem[7] = self.error
        struct.pack_into("<I", mem, 8, self.bank & 0xFFFFFFFF)

    def read_supply(self):
        raw = 0
        for _ in range(8):
            raw += self.supply.read_u16()
        self.volts = raw / 8 * 3.3 * 2 / 65535 + 0.3
        self.set_master()

    # -------------------------------------------------- the loop
    def run(self):
        print("soundbox: listening at I2C address", hex(ADDRESS), "with", len(self.index), "sounds")
        self.read_supply()
        looked = time.ticks_ms()
        state = self.state
        while True:
            if state[0]:
                self.packet()
            if self.i2s and state[1]:
                self.mix()
                continue
            now = time.ticks_ms()
            if time.ticks_diff(now, looked) >= 250:
                looked = now
                self.read_supply()
                self.tick(now)
                self.status()
            if not state[0] and not (self.i2s and state[1]):
                time.sleep_ms(1)

    def tick(self, now):
        # the cues stopped: fade out; silent a while: amp off
        if self.playing and not self.quieting and time.ticks_diff(now, self.cue_at) > QUIET_AFTER_MS:
            self.quieting = True
            for v in self.playing:
                v.slot = -1
                v.loop = False
                v.fade_to(0, FADE_OUT_MS)
        if self.playing:
            self.silent_at = now
        elif self.i2s and time.ticks_diff(now, self.silent_at) > AMP_OFF_MS:
            self.audio_off()
            gc.collect()

    def deinit(self):
        self.audio_off()
        self.drop_part()
        self.target.deinit()
