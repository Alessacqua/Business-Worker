"""
Moteur de rendu : transforme un "job" (script découpé en segments) en vidéo
verticale 1080x1920 prête pour TikTok / Shorts / Reels.

Étapes :
  1. Voix de synthèse, segment par segment (Piper, ou espeak-ng en secours)
  2. Minutage mot à mot (calculé à partir de la durée de chaque segment)
  3. Sous-titres animés (.ass) : mot surligné, hook, textes "accent"
  4. Fond de chaque segment : dégradé animé, image (lent travelling) ou graphique
  5. Montage final : fond + sous-titres + barre de progression + voix + musique
"""
from __future__ import annotations

import json
import math
import os
import random
import re
import shutil
import subprocess
import urllib.request
import wave
from dataclasses import dataclass, field
from pathlib import Path

W, H, FPS = 1080, 1920, 30
SAMPLE_RATE = 44100
PAUSE_BETWEEN = 0.22      # silence entre deux segments (secondes)
TAIL = 0.8                # silence à la fin
MIN_REWARDS_DURATION = 61.0

APP_DIR = Path(__file__).resolve().parent
FONTS_DIR = Path(os.environ.get("FONTS_DIR", APP_DIR.parent / "fonts"))
MODELS_DIR = Path(os.environ.get("MODELS_DIR", "/models"))
MUSIC_DIR = Path(os.environ.get("MUSIC_DIR", "/data/music"))
TTS_ENGINE = os.environ.get("TTS_ENGINE", "piper")          # piper | espeak
DEFAULT_VOICE = os.environ.get("DEFAULT_VOICE", "fr_FR-siwis-medium")

CAPTION_FONT = "Archivo Black"
TITLE_FONT = "Anton"

# Couleurs par compte (fond dégradé, couleur d'accent)
THEMES = {
    "ia":       {"bg": ("0x070B1F", "0x2A1170", "0x0B3A5C"), "accent": "#00E5FF"},
    "business": {"bg": ("0x04120C", "0x0B3D2E", "0x1F2A08"), "accent": "#FFD60A"},
    "story":    {"bg": ("0x140806", "0x3D1F0F", "0x24120A"), "accent": "#FF9F1C"},
    "default":  {"bg": ("0x0D0D12", "0x2B2B3A", "0x15151F"), "accent": "#FFFFFF"},
}


class RenderError(Exception):
    pass


# ----------------------------------------------------------------- outils ---
def run(cmd: list[str], cwd: Path | None = None) -> str:
    """Lance une commande ; en cas d'échec, remonte la fin du message d'erreur."""
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if p.returncode != 0:
        tail = (p.stderr or p.stdout)[-1500:]
        raise RenderError(f"Commande échouée : {' '.join(cmd[:3])}…\n{tail}")
    return p.stdout


def ffprobe_duration(path: Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(path)])
    return float(out.strip())


def ass_color(hex_rgb: str, alpha: int = 0) -> str:
    """#RRGGBB -> &HAABBGGRR (format des couleurs ASS)."""
    h = hex_rgb.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H{alpha:02X}{b}{g}{r}".upper()


def ass_escape(text: str) -> str:
    return text.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\n", " ")


def fmt_ts(t: float) -> str:
    t = max(0.0, t)
    cs = int(round(t * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


# ------------------------------------------------------------ structures ----
@dataclass
class Word:
    text: str
    start: float
    end: float


@dataclass
class Segment:
    text: str
    accent: str | None = None
    image: str | None = None
    chart: dict | None = None
    start: float = 0.0
    end: float = 0.0
    words: list[Word] = field(default_factory=list)


# ------------------------------------------------------------------- voix ---
_piper_cache: dict = {}


def synth_piper(text: str, out_wav: Path, voice: str, speed: float) -> None:
    from piper_tts import PiperVoice
    from piper_tts.config import SynthesisConfig
    model = MODELS_DIR / f"{voice}.onnx"
    if not model.exists():
        raise RenderError(f"Voix Piper introuvable : {model}")
    if voice not in _piper_cache:
        _piper_cache[voice] = PiperVoice.load(str(model))
    cfg = SynthesisConfig(length_scale=1.0 / max(0.5, speed))
    with wave.open(str(out_wav), "wb") as wf:
        _piper_cache[voice].synthesize_wav(text, wf, syn_config=cfg)


def synth_espeak(text: str, out_wav: Path, voice: str, speed: float) -> None:
    run(["espeak-ng", "-v", "fr-fr", "-s", str(int(170 * speed)), "-w", str(out_wav), text])


def synthesize(text: str, out_wav: Path, voice: str, speed: float) -> None:
    if TTS_ENGINE == "espeak":
        synth_espeak(text, out_wav, voice, speed)
    else:
        synth_piper(text, out_wav, voice, speed)


def to_pcm(wav: Path) -> bytes:
    """Convertit en PCM 16 bits mono 44,1 kHz et retire les silences au début/fin."""
    trim = ("silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
            "silenceremove=start_periods=1:start_threshold=-45dB,areverse")
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(wav), "-af", trim,
                        "-f", "s16le", "-ac", "1", "-ar", str(SAMPLE_RATE), "-"],
                       capture_output=True)
    if p.returncode != 0:
        raise RenderError(p.stderr.decode()[-800:])
    return p.stdout


def word_timings(text: str, start: float, end: float) -> list[Word]:
    """Répartit la durée du segment sur ses mots, au prorata de leur longueur
    (avec un petit bonus pour les mots suivis d'une ponctuation = pause)."""
    tokens = text.split()
    if not tokens:
        return []
    weights = []
    for t in tokens:
        letters = len(re.sub(r"[^\w€$%]", "", t)) or 1
        w = letters + 2.5
        if re.search(r"[,;:]$", t):
            w += 3
        elif re.search(r"[.!?…]$", t):
            w += 4
        weights.append(w)
    total = sum(weights)
    words, cur = [], start
    for t, w in zip(tokens, weights):
        d = (end - start) * w / total
        words.append(Word(t, cur, cur + d))
        cur += d
    return words


def build_voice(segments: list[Segment], work: Path, voice: str, speed: float) -> tuple[Path, float]:
    pcm = bytearray()
    t = 0.0
    silence = b"\x00\x00" * int(SAMPLE_RATE * PAUSE_BETWEEN)
    for i, seg in enumerate(segments):
        raw = work / f"seg_{i:02d}.wav"
        synthesize(seg.text, raw, voice, speed)
        data = to_pcm(raw)
        dur = len(data) / (2 * SAMPLE_RATE)
        seg.start, seg.end = t, t + dur
        seg.words = word_timings(seg.text, seg.start, seg.end)
        pcm += data
        t += dur
        if i < len(segments) - 1:
            pcm += silence
            t += PAUSE_BETWEEN
    pcm += b"\x00\x00" * int(SAMPLE_RATE * TAIL)
    total = len(pcm) / (2 * SAMPLE_RATE)
    out = work / "voice.wav"
    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(bytes(pcm))
    return out, total


# ------------------------------------------------------------ sous-titres ---
def chunk_words(words: list[Word], max_words: int = 3, max_chars: int = 17) -> list[list[Word]]:
    chunks, cur = [], []
    for w in words:
        cur_len = sum(len(x.text) + 1 for x in cur)
        if cur and (len(cur) >= max_words or cur_len + len(w.text) > max_chars):
            chunks.append(cur)
            cur = []
        cur.append(w)
        if re.search(r"[.!?…,;:]$", w.text):
            chunks.append(cur)
            cur = []
    if cur:
        chunks.append(cur)
    return chunks


def build_ass(job: dict, segments: list[Segment], total: float, theme: dict, out: Path) -> None:
    accent = theme["accent"]
    white, black = ass_color("#FFFFFF"), ass_color("#000000")
    hi = ass_color(accent)
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,{CAPTION_FONT},92,{white},{white},{black},{ass_color('#000000', 0x60)},0,0,0,0,100,100,0,0,1,7,3,5,90,90,0,1
Style: Hook,{TITLE_FONT},128,{white},{white},{ass_color(accent)},{ass_color('#000000', 0x30)},0,0,0,0,100,100,1,0,1,0,6,8,80,80,300,1
Style: Accent,{TITLE_FONT},170,{hi},{hi},{black},{ass_color('#000000', 0x50)},0,0,0,0,100,100,2,0,1,8,5,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    cap_y = 1180  # centre vertical des sous-titres (au-dessus de l'interface TikTok)

    # Hook : grand titre en haut pendant les premières secondes
    hook = (job.get("hook") or "").strip()
    if hook:
        hook_end = min(max(3.0, segments[0].end), 4.5)
        lines.append(
            f"Dialogue: 2,{fmt_ts(0)},{fmt_ts(hook_end)},Hook,,0,0,0,,"
            f"{{\\fad(0,250)\\fscx80\\fscy80\\t(0,180,\\fscx100\\fscy100)}}{ass_escape(hook.upper())}")

    # Textes "accent" (chiffre clé, mot fort) pendant leur segment
    for seg in segments:
        if seg.accent:
            lines.append(
                f"Dialogue: 1,{fmt_ts(seg.start)},{fmt_ts(seg.end + PAUSE_BETWEEN)},Accent,,0,0,0,,"
                f"{{\\pos({W // 2},760)\\fad(120,120)\\fscx40\\fscy40\\t(0,160,\\fscx112\\fscy112)"
                f"\\t(160,260,\\fscx100\\fscy100)}}{ass_escape(seg.accent.upper())}")

    # Sous-titres : 1 à 3 mots, le mot prononcé est surligné
    for seg in segments:
        for chunk in chunk_words(seg.words):
            for i, w in enumerate(chunk):
                end = chunk[i + 1].start if i + 1 < len(chunk) else w.end
                parts = []
                for j, x in enumerate(chunk):
                    txt = ass_escape(x.text.upper())
                    if j == i:
                        parts.append(f"{{\\c{hi}}}{txt}{{\\c{white}}}")
                    else:
                        parts.append(txt)
                pop = "\\fscx85\\fscy85\\t(0,90,\\fscx100\\fscy100)" if i == 0 else ""
                lines.append(
                    f"Dialogue: 3,{fmt_ts(w.start)},{fmt_ts(end)},Caption,,0,0,0,,"
                    f"{{\\pos({W // 2},{cap_y}){pop}}}{' '.join(parts)}")
    out.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ fonds ---
def fetch_image(src: str, work: Path, idx: int) -> Path:
    if src.startswith(("http://", "https://")):
        dst = work / f"img_{idx:02d}{Path(src.split('?')[0]).suffix or '.jpg'}"
        req = urllib.request.Request(src, headers={"User-Agent": "usine-worker/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r, open(dst, "wb") as f:
            shutil.copyfileobj(r, f)
        return dst
    p = Path(src)
    if not p.exists():
        raise RenderError(f"Image introuvable : {src}")
    return p


def fr_num(v: float, unit: str = "") -> str:
    """14974 -> '14\u202f974 €' (format français)."""
    txt = f"{v:,.0f}" if float(v).is_integer() else f"{v:,.1f}"
    txt = txt.replace(",", "\u202f").replace(".", ",")
    return f"{txt}\u202f{unit}" if unit else txt


def render_chart(spec: dict, theme: dict, out: Path) -> None:
    """Graphique (barres ou courbe) aux couleurs du compte, au format 1080x1920."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    for f in FONTS_DIR.glob("*.ttf"):
        font_manager.fontManager.addfont(str(f))
    accent = theme["accent"]
    bg = "#" + theme["bg"][0][2:]
    labels = [str(x) for x in spec.get("labels", [])]
    values = [float(v) for v in spec.get("values", [])]
    unit = spec.get("unit", "")

    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=bg)
    ax = fig.add_axes([0.1, 0.52, 0.82, 0.28], facecolor=bg)  # zone haute, au-dessus des sous-titres
    if spec.get("type", "bar") == "line":
        ax.plot(labels, values, color=accent, linewidth=9, marker="o", markersize=18)
        ax.fill_between(range(len(values)), values, color=accent, alpha=0.15)
        for x, v in enumerate(values):
            ax.annotate(fr_num(v, unit), (x, v), textcoords="offset points", xytext=(0, 22),
                        ha="center", color="white", fontsize=30, fontname="Archivo Black")
    else:
        bars = ax.bar(labels, values, color=accent, width=0.62)
        bars[-1].set_color("white")
        for b, v in zip(bars, values):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height(), fr_num(v, unit),
                    ha="center", va="bottom", color="white", fontsize=32, fontname="Archivo Black")
    ax.tick_params(colors="white", labelsize=26, length=0)
    for lbl in ax.get_xticklabels():
        lbl.set_fontname("Archivo Black")
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.margins(y=0.18)
    if spec.get("title"):
        fig.text(0.5, 0.85, spec["title"], ha="center", color="white", fontsize=48, fontname="Anton")
    if spec.get("source"):
        fig.text(0.5, 0.465, f"Source : {spec['source']}", ha="center", color="#BBBBBB", fontsize=20)
    fig.savefig(out, facecolor=bg)
    plt.close(fig)


def bg_clip(seg: Segment, idx: int, dur: float, theme: dict, work: Path) -> Path:
    out = work / f"bg_{idx:02d}.mp4"
    enc = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "20", "-pix_fmt", "yuv420p", "-an"]
    if seg.chart:
        png = work / f"chart_{idx:02d}.png"
        render_chart(seg.chart, theme, png)
        vf = (f"scale={int(W * 1.04)}:{int(H * 1.04)},"
              f"crop={W}:{H}:x='(iw-{W})/2':y='(ih-{H})*(1-t/{dur:.3f})',fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", f"{dur:.3f}", "-i", str(png),
             "-vf", vf, *enc, str(out)])
    elif seg.image:
        img = fetch_image(seg.image, work, idx)
        sw, sh = int(W * 1.12), int(H * 1.12)
        # travelling lent dans une direction qui change à chaque segment
        dx, dy = random.choice([("t", "0.5"), ("1-t", "0.5"), ("0.5", "t"), ("0.5", "1-t")])
        xe = f"(iw-{W})*({dx.replace('t', f'(t/{dur:.3f})')})"
        ye = f"(ih-{H})*({dy.replace('t', f'(t/{dur:.3f})')})"
        vf = (f"scale={sw}:{sh}:force_original_aspect_ratio=increase,crop={sw}:{sh},"
              f"crop={W}:{H}:x='{xe}':y='{ye}',eq=brightness=-0.06:saturation=1.08,"
              f"drawbox=x=0:y=0:w=iw:h=ih:color=black@0.38:t=fill,fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-t", f"{dur:.3f}", "-i", str(img),
             "-vf", vf, *enc, str(out)])
    else:
        c0, c1, c2 = theme["bg"]
        src = (f"gradients=s={W}x{H}:c0={c0}:c1={c1}:c2={c2}:nb_colors=3:"
               f"speed=0.012:r={FPS}:d={dur:.3f}:seed={idx + 1}")
        vf = "eq=brightness=0.04:saturation=1.25,noise=alls=3,vignette=PI/5,setsar=1"  # grain fixe (anti-banding)
        run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", src, "-vf", vf,
             "-t", f"{dur:.3f}", *enc, str(out)])
    return out


def build_background(segments: list[Segment], total: float, theme: dict, work: Path) -> Path:
    clips = []
    for i, seg in enumerate(segments):
        start = 0.0 if i == 0 else seg.start
        end = segments[i + 1].start if i + 1 < len(segments) else total
        clips.append(bg_clip(seg, i, end - start, theme, work))
    lst = work / "bg_list.txt"
    lst.write_text("".join(f"file '{c.name}'\n" for c in clips))
    out = work / "background.mp4"
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst.name,
         "-c", "copy", out.name], cwd=work)
    return out


# ----------------------------------------------------------------- montage ---
def pick_music(name: str | None) -> Path | None:
    if not name:
        return None
    if name == "random":
        tracks = sorted(MUSIC_DIR.glob("*.mp3")) + sorted(MUSIC_DIR.glob("*.m4a"))
        return random.choice(tracks) if tracks else None
    p = Path(name) if Path(name).is_absolute() else MUSIC_DIR / name
    return p if p.exists() else None


def final_mix(bg: Path, voice: Path, ass: Path, music: Path | None, total: float,
              theme: dict, out: Path, work: Path) -> None:
    accent = theme["accent"].lstrip("#")
    inputs = ["-i", bg.name, "-i", voice.name,
              "-f", "lavfi", "-i", f"color=c=0x{accent}:s={W}x10:r={FPS}:d={total:.3f}"]
    vgraph = (f"[0:v][2:v]overlay=x='-w+w*t/{total:.3f}':y=0:shortest=1[pv];"
              f"[pv]subtitles={ass.name}:fontsdir='{FONTS_DIR}'[v]")
    if music:
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        agraph = (f"[1:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,asplit=2[vo][sc];"
                  f"[3:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,volume=0.22,"
                  f"afade=t=out:st={max(0, total - 2):.3f}:d=2[mu];"
                  f"[mu][sc]sidechaincompress=threshold=0.03:ratio=9:attack=15:release=350[duck];"
                  f"[vo][duck]amix=inputs=2:duration=first:normalize=0,"
                  f"loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    else:
        agraph = (f"[1:a]aformat=sample_rates={SAMPLE_RATE}:channel_layouts=stereo,"
                  f"loudnorm=I=-14:TP=-1.5:LRA=11[a]")
    run(["ffmpeg", "-y", "-v", "error", *inputs,
         "-filter_complex", f"{vgraph};{agraph}", "-map", "[v]", "-map", "[a]",
         "-t", f"{total:.3f}", "-r", str(FPS),
         "-c:v", "libx264", "-preset", os.environ.get("X264_PRESET", "veryfast"), "-crf", "21",
         "-maxrate", "9M", "-bufsize", "18M", "-profile:v", "high", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "192k", "-ar", str(SAMPLE_RATE),
         "-movflags", "+faststart", str(out)], cwd=work)


# --------------------------------------------------------------- principal ---
def render(job: dict, work: Path, out: Path) -> dict:
    """Rend la vidéo du job dans `out`. Retourne des infos (durée, alertes)."""
    work.mkdir(parents=True, exist_ok=True)
    raw_segments = job.get("segments") or []
    if not raw_segments:
        raise RenderError("Le job ne contient aucun segment.")
    segments = [Segment(text=s["text"].strip(), accent=s.get("accent"),
                        image=s.get("image"), chart=s.get("chart"))
                for s in raw_segments if s.get("text", "").strip()]
    theme = THEMES.get(job.get("account", "default"), THEMES["default"])
    if job.get("accent_color"):
        theme = {**theme, "accent": job["accent_color"]}
    random.seed(job.get("id", "x"))

    voice, total = build_voice(segments, work, job.get("voice") or DEFAULT_VOICE,
                               float(job.get("speed", 1.0)))
    ass = work / "captions.ass"
    build_ass(job, segments, total, theme, ass)
    bg = build_background(segments, total, theme, work)
    music = pick_music(job.get("music"))
    out.parent.mkdir(parents=True, exist_ok=True)
    final_mix(bg, voice, ass, music, total, theme, out.resolve(), work)

    duration = ffprobe_duration(out)
    warnings = []
    if duration < MIN_REWARDS_DURATION:
        warnings.append(f"Vidéo de {duration:.1f} s : moins de 61 s, non éligible au Creator Rewards.")
    if job.get("music") and not music:
        warnings.append(f"Musique « {job['music']} » introuvable : vidéo rendue sans musique.")
    return {"duration": round(duration, 2), "segments": len(segments),
            "words": sum(len(s.words) for s in segments), "warnings": warnings}


if __name__ == "__main__":
    import sys
    import time
    job_file, out_file = sys.argv[1], sys.argv[2]
    job = json.loads(Path(job_file).read_text(encoding="utf-8"))
    t0 = time.time()
    info = render(job, Path(out_file).with_suffix(".work"), Path(out_file))
    info["render_seconds"] = round(time.time() - t0, 1)
    print(json.dumps(info, ensure_ascii=False, indent=2))
