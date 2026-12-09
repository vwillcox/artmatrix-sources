#!/usr/bin/env python3
"""Makes clips for the Art Matrix's Video Player, and streams video to it.

    amv.py convert film.mp4 film.amv            a clip to copy to the board
    amv.py stream film.mp4 --board 10.0.0.51    play it on the board now, over Wi-Fi

Anything ffmpeg can read will do: a file, a URL, a webcam. Or give "demo" as the
video for Big Buck Bunny, fetched the first time (250 MB). Needs ffmpeg and Python 3.9 or later,
nothing else.

An .amv is 128x128 JPEG frames, each with its length in front, after a 12 byte
header. A stream is the same bytes, sent a frame at a time as each falls due.
"""
import argparse
import os
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request
import zipfile

MAGIC = b"AMV1"
PORT = 8700
SIZE = 128
# the plugin holds a frame in a buffer this big
BIGGEST = 24 * 1024
# what "demo" plays: Big Buck Bunny, (c) Blender Foundation, CC BY 3.0, peach.blender.org.
# the 480p film from Blender's own downloads, a 250 MB zip fetched once and kept in CACHE
DEMO = "https://download.blender.org/peach/bigbuckbunny_movies/big_buck_bunny_480p_h264.mov.zip"
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "artmatrix-video-player")


def demo():
    """The demo film's path, fetching it the first time."""
    film = os.path.join(CACHE, os.path.basename(DEMO)[:-4])
    if os.path.exists(film):
        return film
    os.makedirs(CACHE, exist_ok=True)
    packed = film + ".zip.part"
    print(f"fetching Big Buck Bunny (480p, about 250 MB) into {CACHE} ...")
    request = urllib.request.Request(DEMO, headers={"User-Agent": "artmatrix-video-player amv.py"})
    with urllib.request.urlopen(request) as response, open(packed, "wb") as out:
        size = int(response.headers.get("Content-Length") or 0)
        done = 0
        while True:
            block = response.read(1 << 20)
            if not block:
                break
            out.write(block)
            done += len(block)
            print(f"\r  {done >> 20} MB" + (f" of {size >> 20}" if size else ""), end="", flush=True)
    print()
    with zipfile.ZipFile(packed) as archive:
        name = next(name for name in archive.namelist() if name.endswith(".mov"))
        with archive.open(name) as inside, open(film + ".part", "wb") as out:
            shutil.copyfileobj(inside, out)
    os.replace(film + ".part", film)
    os.remove(packed)
    return film


def ffmpeg(source, args, loop=False):
    """ffmpeg turning source into JPEG frames on its stdout."""
    if args.fit == "fill":
        shape = f"scale={SIZE}:{SIZE}:force_original_aspect_ratio=increase:flags=lanczos,crop={SIZE}:{SIZE}"
    elif args.fit == "fit":
        shape = f"scale={SIZE}:{SIZE}:force_original_aspect_ratio=decrease:flags=lanczos,pad={SIZE}:{SIZE}:(ow-iw)/2:(oh-ih)/2"
    else:
        shape = f"scale={SIZE}:{SIZE}:flags=lanczos"
    filters = f"fps={args.fps},{shape}"
    if args.filter:
        filters += "," + args.filter
    command = ["ffmpeg", "-v", "error", "-nostdin"]
    if loop:
        command += ["-stream_loop", "-1"]
    if args.start:
        command += ["-ss", str(args.start)]
    if source == "demo":
        source = demo()
    command += args.input_args.split() + ["-i", source]
    if args.duration:
        command += ["-t", str(args.duration)]
    command += ["-an", "-vf", filters, "-pix_fmt", "yuvj420p", "-q:v", str(args.quality),
                "-c:v", "mjpeg", "-f", "image2pipe", "-"]
    return subprocess.Popen(command, stdout=subprocess.PIPE)


def frames(pipe):
    """Each JPEG off ffmpeg's pipe: from its start marker to its end marker."""
    held = b""
    while True:
        end = held.find(b"\xff\xd9")
        while end < 0:
            more = pipe.read1(65536)
            if not more:
                return
            # the end marker may straddle the two reads
            scan_from = max(0, len(held) - 1)
            held += more
            end = held.find(b"\xff\xd9", scan_from)
        start = held.find(b"\xff\xd8")
        if start >= 0 and start < end:
            yield held[start:end + 2]
        held = held[end + 2:]


def header(fps, biggest, count):
    return struct.pack("<4sHHI", MAGIC, round(fps * 100), biggest, count)


def convert(args):
    process = ffmpeg(args.source, args)
    count = biggest = total = 0
    with open(args.output, "wb") as out:
        out.write(header(args.fps, 0, 0))
        for jpeg in frames(process.stdout):
            if len(jpeg) > BIGGEST:
                sys.exit(f"frame {count} is {len(jpeg)} bytes, over the {BIGGEST} the plugin holds: raise --quality's number")
            out.write(struct.pack("<H", len(jpeg)) + jpeg)
            count += 1
            biggest = max(biggest, len(jpeg))
            total += len(jpeg) + 2
        out.seek(0)
        out.write(header(args.fps, biggest, count))
    if process.wait() or not count:
        sys.exit("ffmpeg made no frames" if not count else "ffmpeg stopped with an error")
    seconds = count / args.fps
    print(f"{args.output}: {count} frames, {seconds:.1f} s at {args.fps:g} fps, "
          f"{(total + 12) / 1024:.0f} kB ({total / 1024 / seconds:.0f} kB a second)")


def stream(args):
    gap = 1 / args.fps
    while True:
        print(f"connecting to {args.board}:{args.port} ...")
        try:
            board = socket.create_connection((args.board, args.port), timeout=10)
        except OSError as error:
            print(f"  {error}. is Video Player installed, switched on, and streaming on in its settings?")
            time.sleep(3)
            continue
        board.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        # sends wait for as long as another plugin has the board's screen
        board.settimeout(None)
        print("  connected. sending, ctrl-c to stop")
        try:
            board.sendall(header(args.fps, 0, 0))
            for source in args.source * (1 if args.once else 10 ** 9):
                process = ffmpeg(source, args)
                due = time.monotonic()
                sent = 0
                try:
                    for jpeg in frames(process.stdout):
                        if len(jpeg) > BIGGEST:
                            continue
                        wait = due - time.monotonic()
                        if wait > 0:
                            time.sleep(wait)
                        elif wait < -0.5:
                            # the board stopped reading for a while: carry on from here
                            due = time.monotonic()
                        began = time.monotonic()
                        board.sendall(struct.pack("<H", len(jpeg)) + jpeg)
                        if time.monotonic() - began > 1:
                            print("  the board was showing something else; carrying on")
                        due += gap
                        sent += 1
                        if sent % round(args.fps * 10) == 0:
                            print(f"  {source}: {sent / args.fps:.0f} s sent")
                finally:
                    process.kill()
                    process.wait()
                if not sent:
                    sys.exit(f"ffmpeg made no frames from {source}")
            board.close()
            return
        except OSError as error:
            print(f"  lost the board: {error}")
            time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--fps", type=float, default=25, help="frames a second (default 25)")
    shared.add_argument("--quality", type=int, default=4, help="JPEG quality, 2 best to 31 worst (default 4)")
    shared.add_argument("--fit", choices=("fill", "fit", "stretch"), default="fill",
                        help="fill crops to the square, fit adds bars, stretch squashes (default fill)")
    shared.add_argument("--start", help="where to start, in seconds or h:mm:ss")
    shared.add_argument("--duration", help="how much to take, in seconds or h:mm:ss")
    shared.add_argument("--filter", help="an extra ffmpeg video filter, such as eq=saturation=1.3")
    shared.add_argument("--input-args", default="", help="ffmpeg options to go before the input, such as '-f v4l2'")
    one = commands.add_parser("convert", parents=[shared], help="make an .amv clip")
    one.add_argument("source", help='a video, or "demo" for Big Buck Bunny')
    one.add_argument("output")
    live = commands.add_parser("stream", parents=[shared], help="play on the board now")
    live.add_argument("source", nargs="+", help='videos, or "demo" for Big Buck Bunny')
    live.add_argument("--board", required=True, help="the board's address or name, such as 10.0.0.51 or artmatrix.local")
    live.add_argument("--port", type=int, default=PORT)
    live.add_argument("--once", action="store_true", help="stop at the end instead of going round again")
    args = parser.parse_args()
    try:
        convert(args) if args.command == "convert" else stream(args)
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
