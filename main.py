import math
import os
import sys
import time

import numpy as np
import cv2
os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "hide"
from pygame import mixer
try:
    from moviepy import VideoFileClip  # moviepy >= 2.0
except ImportError:
    from moviepy.editor import VideoFileClip  # moviepy < 2.0

CHARS = " .:-=+*#%@"

# you can edit these for your preference
MAX_FRAME_AREA =  12000
MAX_FPS = 30

# for when chars in cmd are not displayed as "perfect squares"
# for no extra scaling, make it equal to 1
W_SCALE_FACTOR = 1.8

# clear console command
clear_console = 'clear' if os.name == 'posix' else 'CLS'

# ANSI escape codes for flicker-free redrawing
CURSOR_HOME = "\x1b[H"
CLEAR_SCREEN = "\x1b[2J"
HIDE_CURSOR = "\x1b[?25l"
SHOW_CURSOR = "\x1b[?25h"

def play_animation(vid: cv2.VideoCapture, dimensions: tuple, seconds=None):
    src_fps = vid.get(cv2.CAP_PROP_FPS) or 30
    fps = min(MAX_FPS, src_fps)
    interval = 1 / fps

    # number of source frames to play, plays all if no duration specified
    total_frames = int(vid.get(cv2.CAP_PROP_FRAME_COUNT))
    if seconds:
        total_frames = min(total_frames, int(seconds * src_fps))

    length, height = dimensions

    # match console size with the animation (+1 line so the last row never scrolls)
    os.system(f'mode con: cols={length} lines={height + 1}')
    os.system("")  # enables ANSI escape codes on Windows consoles
    sys.stdout.write(HIDE_CURSOR + CLEAR_SCREEN)

    src_index = 0  # index of the next frame vid.read() will return
    tick = 0       # number of display ticks elapsed
    start = time.perf_counter()
    mixer.music.play()

    while True:
        try:
            # follow the wall clock so video stays in sync with the audio:
            # if rendering fell behind, drop ticks instead of slowing down
            tick = max(tick, int((time.perf_counter() - start) / interval))
            target = int(tick * interval * src_fps)
            if target >= total_frames:
                break

            # skip source frames we don't need (e.g. 60fps video at 30fps)
            while src_index < target:
                vid.grab()
                src_index += 1

            ret, frame = vid.read()
            if not ret:
                break
            src_index += 1

            # redraw in place instead of printing (printing scrolls = flicker)
            sys.stdout.write(CURSOR_HOME + render_ascii(frame, dimensions))
            sys.stdout.flush()

            tick += 1
            delay = start + tick * interval - time.perf_counter()
            if delay > 0:
                time.sleep(delay)
        except KeyboardInterrupt:
            paused_at = time.perf_counter()
            mixer.music.pause()
            sys.stdout.write(SHOW_CURSOR)
            os.system(clear_console)

            if input("Animation paused. Continue? (y) ") == "y":
                start += time.perf_counter() - paused_at
                sys.stdout.write(HIDE_CURSOR + CLEAR_SCREEN)
                mixer.music.unpause()
                continue
            else:
                break

    mixer.music.stop()
    sys.stdout.write(SHOW_CURSOR)
    os.system(clear_console)
    print(f"animation has ended. ({round(src_index/src_fps, 2)} secs)")

def load_audio(video_path):
    vid_name = os.path.basename(video_path).split(".")[0]

    audio_path = f"./audio/{vid_name}.mp3"

    mixer.init()
    mixer.music.set_volume(0.5)

    # downloads audio if video's audio file is not found
    if not os.path.isfile(audio_path): 
        video = VideoFileClip(video_path)
        video.audio.write_audiofile(audio_path)

    mixer.music.load(audio_path)

# extra calculations done here to speed up rendering:
# lookup table mapping every grayscale value (0-255) straight to a char byte
b = math.ceil(255/(len(CHARS)-1))
CHAR_LUT = np.frombuffer(CHARS.encode("ascii"), dtype=np.uint8)[np.arange(256) // b]
NEWLINE = np.uint8(ord("\n"))

def render_ascii(frame, dimensions: tuple):
    # resize frame >> apply grayscale (OpenCV frames are BGR)
    frame = cv2.resize(frame, dimensions, interpolation=cv2.INTER_AREA)
    frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # vectorised pixel -> char conversion, plus a newline column at row ends
    chars = CHAR_LUT[frame]
    newlines = np.full((chars.shape[0], 1), NEWLINE, dtype=np.uint8)
    text = np.hstack((chars, newlines)).tobytes().decode("ascii")

    return text[:-1]  # no trailing newline, so the console never scrolls

def scale_frame_size(width, height, target_area):
    w_to_h_ratio = (width*W_SCALE_FACTOR)/height

    # scale to target area while mainting aspect ratio
    scaled_width = math.sqrt((target_area*w_to_h_ratio))
    scaled_height = math.sqrt((target_area/w_to_h_ratio))

    # tuple of (width, height) as int
    return (math.floor(scaled_width), math.floor(scaled_height))

def select_video():
    vid_folder = "videos/"
    videos = [ file for file in os.listdir(vid_folder) if file.endswith(".mp4")]

    if not videos:
        print(f"no videos found! in {videos}!")
        exit()
    elif len(videos) == 1:
        return vid_folder + videos[0]

    for i, v in enumerate(videos):
        print(f"{i+1} - {v}")
    while True:
        index = input("respond with the # of the file you would like to play: ")

        if index.isdigit() and int(index) in range(1, len(videos)+1):
            return vid_folder + videos[int(index)-1]

def main():
    vid_path = select_video()
    load_audio(vid_path)
    os.system(clear_console)

    vid = cv2.VideoCapture(vid_path)

    vid_width = vid.get(cv2.CAP_PROP_FRAME_WIDTH)
    vid_height = vid.get(cv2.CAP_PROP_FRAME_HEIGHT)

    size = scale_frame_size(vid_width, vid_height, MAX_FRAME_AREA)
    fps =  vid.get(cv2.CAP_PROP_FPS)

    length = int(vid.get(cv2.CAP_PROP_FRAME_COUNT)/fps)
    print(f"({vid_path}): length: {length} secs  width, height {size} fps: {min(MAX_FPS, int(fps))}")

    secs = input(f"how many seconds would you like to play? (or play the full video) ")

    try:
        secs = float(secs)
        print(f"playing {secs} seconds of {vid_path}...")
    except ValueError:
        secs = None
        print(f"no number specified, playing full video of {vid_path}...")

    time.sleep(1)
    play_animation(vid, size, secs) 

if __name__ == "__main__":
    main()