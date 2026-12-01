#!/usr/bin/env python3
"""Transcribe a clip with Groq Whisper, keeping word-level timestamps.

    python kit/transcribe.py <video> [--out file.json] [--language en]

Writes <video dir>/<stem>.transcript.json (Groq's verbose_json: segments + words, times in seconds from the
start of the video). Needs GROQ_API_KEY (free at console.groq.com). Long videos are sent in 10-minute chunks.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

MODEL = 'whisper-large-v3'
CHUNK = 600
# a messy priming prompt keeps Whisper verbatim (repeats and fillers stay, so the word times stay honest)
PROMPT = 'Um, so, uh, the the thing is, wait, okay. So, like, verbatim.'


def duration(video):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'default=nw=1:nk=1', str(video)]))


def audio(video, dst, start, dur):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', str(start), '-i', str(video), '-t', str(dur),
                    '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'flac', str(dst)], check=True)


def call(client, path, language):
    kw = dict(file=(path.name, path.read_bytes()), model=MODEL, response_format='verbose_json',
              timestamp_granularities=['word', 'segment'], temperature=0.0, prompt=PROMPT)
    if language:
        kw['language'] = language
    r = client.audio.transcriptions.create(**kw)
    return r.model_dump() if hasattr(r, 'model_dump') else dict(r)


def local(video, out, language):
    # ponytail: no Groq key -> faster-whisper on the CPU (same model cache hookcut uses); slower, slightly less verbatim
    import numpy as np
    from faster_whisper import WhisperModel
    model = os.environ.get('WHISPER_MODEL', 'small')
    raw = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', str(video), '-vn', '-ac', '1', '-ar', '16000',
                          '-f', 's16le', '-'], capture_output=True, check=True).stdout
    pcm = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    segs, _ = WhisperModel(model, device='cpu', compute_type='int8').transcribe(
        pcm, word_timestamps=True, language=language, initial_prompt=PROMPT, condition_on_previous_text=False)
    words, segments = [], []
    for s in segs:
        segments.append(dict(start=round(s.start, 3), end=round(s.end, 3), text=s.text))
        words += [dict(word=w.word, start=round(w.start, 3), end=round(w.end, 3)) for w in s.words or []]
    data = dict(text=' '.join(s['text'].strip() for s in segments), segments=segments, words=words,
                duration=duration(video), model=f'faster-whisper-{model}')
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    return out


def transcribe(video, out=None, language=None):
    video = Path(video).resolve()
    out = Path(out) if out else video.with_name(video.stem + '.transcript.json')
    if not os.environ.get('GROQ_API_KEY'):
        try:
            return local(video, out, language)
        except ImportError:
            sys.exit('GROQ_API_KEY is not set (free at https://console.groq.com/keys), '
                     'or pip install faster-whisper into kit/.venv for local transcription.')
    from groq import Groq
    client = Groq()
    total = duration(video)
    words, segments, text = [], [], []
    with tempfile.TemporaryDirectory() as tmp:
        t = 0.0
        while t < total - 0.05:
            dur = min(CHUNK, total - t)
            a = Path(tmp) / f'chunk{int(t)}.flac'
            audio(video, a, t, dur)
            r = call(client, a, language)
            for w in r.get('words') or []:
                words.append(dict(word=w['word'], start=round(w['start'] + t, 3), end=round(w['end'] + t, 3)))
            for s in r.get('segments') or []:
                segments.append(dict(start=round(s['start'] + t, 3), end=round(s['end'] + t, 3), text=s['text']))
            text.append(r.get('text', ''))
            t += dur
    data = dict(text=' '.join(x.strip() for x in text), segments=segments, words=words, duration=total, model=MODEL)
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False))
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('video')
    ap.add_argument('--out')
    ap.add_argument('--language')
    a = ap.parse_args()
    p = transcribe(a.video, a.out, a.language)
    d = json.loads(p.read_text())
    print(f'wrote {p}  ({len(d["words"])} words)')
    for s in d['segments']:
        print(f'{s["start"]:7.2f}-{s["end"]:7.2f}  {s["text"].strip()}')
