"""Ghép video 10 phút từ ảnh từng bước; đo độ lệch hình và tiếng ở mọi mốc."""
import json, random, re, struct, subprocess, sys, time, wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(sys.argv[1]); OUT.mkdir(exist_ok=True)
RATE, FPS = 48000, int(sys.argv[2])
FONT = next(Path("/usr/share/fonts").rglob("DejaVuSans.ttf"), None)


def color(i):  # Mỗi ảnh một màu nền riêng, hai ảnh liền nhau khác hẳn nhau
    return tuple(40 + 60 * ((i * k + i // d) % 4) for k, d in ((1, 4), (3, 7), (2, 3)))


def build(name, total, seed):
    rnd = random.Random(seed); times = [0.0]
    while times[-1] < total: times.append(times[-1] + rnd.uniform(2, 8))
    font = ImageFont.truetype(str(FONT), 54) if FONT else ImageFont.load_default(54)
    lines, audio, srt = [], np.zeros(int(times[-1] * RATE), np.float32), []
    stamp = lambda t: f"{int(t//3600):02}:{int(t//60%60):02}:{int(t%60):02},{int(t*1000%1000):03}"
    for i, (a, b) in enumerate(zip(times, times[1:])):
        im = Image.new("RGB", (1920, 1080), color(i)); d = ImageDraw.Draw(im)
        for r in range(8): d.text((300, 250 + r * 70), f"Bước {i}, dòng {r}: chữ trên slide để nén thật", font=font, fill="white" if sum(color(i)) < 400 else "black")
        im.save(OUT / f"{name}{i}.png", compress_level=1)
        lines += [f"file '{name}{i}.png'", f"duration {b-a:.6f}"]
        s = int(a * RATE); n = int(.25 * RATE); audio[s:s+n] = .5 * np.sin(2 * np.pi * 880 * np.arange(n) / RATE)
        srt.append(f"{i+1}\n{stamp(a)} --> {stamp(b-.05)}\nPhụ đề bước {i}\n")
    lines.append(lines[-2])  # concat bỏ qua thời lượng của ảnh cuối nếu không lặp lại
    (OUT / f"{name}.txt").write_text("\n".join(lines)); (OUT / f"{name}.srt").write_text("\n".join(srt))
    with wave.open(str(OUT / f"{name}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes((audio * 32767).astype("<i2").tobytes())
    return times


def encode(name, length):
    t = time.time()
    r = subprocess.run(["/usr/bin/time", "-f", "RSS %M", "ffmpeg", "-y", "-v", "error", "-f", "concat", "-i", f"{name}.txt", "-i", f"{name}.wav", "-i", f"{name}.srt",
        "-map", "0:v", "-map", "1:a", "-map", "2:s", "-vf", f"fps={FPS}:round=near,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-tune", "stillimage", "-crf", "20",
        "-profile:v", "high", "-level", "4.0", "-g", str(FPS * 2), "-c:a", "aac", "-b:a", "128k", "-c:s", "mov_text", "-metadata:s:s:0", "language=vie", "-t", f"{length:.3f}", "-movflags", "+faststart", f"{name}.mp4"],
        cwd=OUT, capture_output=True, text=True)
    print(r.stderr.strip()); assert r.returncode == 0
    return time.time() - t, int(re.search(r"RSS (\d+)", r.stderr)[1]) / 1024


def verify(name, times):
    f = OUT / f"{name}.mp4"
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-map", "0:v", "-vf", "crop=200:1000:20:40,scale=1:1:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    px = np.frombuffer(raw, np.uint8).reshape(-1, 3).astype(int)
    steps = len(times) - 1; pal = np.array([color(i) for i in range(steps)])
    video_err, wrong = [], 0
    for i, (a, b) in enumerate(zip(times, times[1:])):
        mid = px[int((a + b) / 2 * FPS)]; wrong += int(np.abs(mid - pal[i]).max() > 12)
        if i:
            lo = max(0, int(a * FPS) - FPS // 3); k = next((j for j in range(lo, lo + FPS) if np.abs(px[j] - pal[i]).max() <= 12), None)
            video_err.append(999 if k is None else k / FPS - a)
    pcm = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-map", "0:a", "-f", "s16le", "-ac", "1", "-"], capture_output=True, check=True).stdout, "<i2").astype(float)
    audio_err = []
    for a in times[1:-1]:
        s = int((a - .1) * RATE); w = np.abs(pcm[s:s + int(.3 * RATE)]); audio_err.append(s / RATE + int(np.argmax(w > 3000)) / RATE - a)
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", f], capture_output=True, check=True).stdout)
    boxes, data, p = [], f.read_bytes(), 0
    while p < len(data): n, k = struct.unpack(">I4s", data[p:p+8]); boxes.append(k.decode()); p += n if n > 1 else len(data)
    v, s = np.array(video_err), np.array(audio_err)
    print(f"{name}: {steps} bước, ảnh sai {wrong}; hình lệch {v.min():+.3f}..{v.max():+.3f}s; tiếng lệch {s.min():+.4f}..{s.max():+.4f}s; mốc cuối hình {v[-1]:+.3f} tiếng {s[-1]:+.4f}")
    print(" ", [(x["codec_type"], x["codec_name"], x.get("profile"), x["duration"]) for x in info["streams"]], f"{len(data)/1e6:.1f} MB", boxes)
    assert wrong == 0 and np.abs(v).max() <= .5 / FPS + .035 and np.abs(s).max() <= .05 and boxes.index("moov") < boxes.index("mdat")


for name, total in (("sample", 20), ("full", 600)):
    times = build(name, total, 7); took, rss = encode(name, times[-1])
    print(f"{name}: dài {times[-1]:.1f}s, ghép {took:.1f}s ({took/times[-1]:.1%} thời lượng), bộ nhớ {rss:.0f} MB"); verify(name, times)
t = time.time(); subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "500", "-i", OUT / "full.mp4", "-frames:v", "1", OUT / "seek.png"], check=True); print(f"tua tới giây 500: {time.time()-t:.2f}s")
print("OK")
