"""Офлайн-распознавание WAV и оценка WER на размеченных записях."""

import argparse
import csv
import json
import math
import random
import re
import struct
import wave
from pathlib import Path

from vosk import KaldiRecognizer, Model, SetLogLevel

RATE = 16000
SNR_DB = 10
SEED = 2026


def read_pcm(path):
    with wave.open(str(path), "rb") as wav:
        if (wav.getnchannels(), wav.getsampwidth(),
                wav.getframerate(), wav.getcomptype()) != (1, 2, RATE, "NONE"):
            raise ValueError(f"{path}: нужен WAV PCM 16 бит, 16 кГц, моно")
        pcm = wav.readframes(wav.getnframes())
        if not pcm or len(pcm) != wav.getnframes() * 2:
            raise ValueError(f"{path}: пустой или неполный WAV")
        return pcm


def add_noise(pcm, seed):
    samples = [value for (value,) in struct.iter_unpack("<h", pcm)]
    power = sum(value * value for value in samples)
    if not power:
        raise ValueError("Для тишины невозможно задать отношение сигнал/шум")
    rng = random.Random(seed)
    noise = [rng.gauss(0, 1) for _ in samples]
    scale = math.sqrt(power / (10 ** (SNR_DB / 10) *
                               sum(value * value for value in noise)))
    mixed = [s + scale * n for s, n in zip(samples, noise)]
    peak = max(abs(value) for value in mixed)
    gain = min(1.0, 32767 / peak)
    return struct.pack(f"<{len(mixed)}h", *(round(gain * x) for x in mixed))


def recognize(model, pcm):
    recognizer = KaldiRecognizer(model, RATE)
    segments = []
    for offset in range(0, len(pcm), 8000):
        if recognizer.AcceptWaveform(pcm[offset:offset + 8000]):
            segments.append(json.loads(recognizer.Result())["text"])
    segments.append(json.loads(recognizer.FinalResult())["text"])
    return " ".join(segment for segment in segments if segment)


def words(text):
    return re.findall(r"[а-яa-z0-9]+", text.lower().replace("ё", "е"))


def errors(ref, hyp):
    # Ячейка хранит расстояние и (S, D, I) для префиксов.
    previous = [(j, 0, 0, j) for j in range(len(hyp) + 1)]
    for i, expected in enumerate(ref, start=1):
        current = [(i, 0, i, 0)]
        for j, actual in enumerate(hyp, start=1):
            cost, s, d, ins = previous[j - 1]
            mismatch = int(expected != actual)
            diagonal = (cost + mismatch, s + mismatch, d, ins)
            cost, s, d, ins = previous[j]
            deletion = (cost + 1, s, d + 1, ins)
            cost, s, d, ins = current[j - 1]
            insertion = (cost + 1, s, d, ins + 1)
            current.append(min((diagonal, deletion, insertion),
                               key=lambda item: item[0]))
        previous = current
    return previous[-1][1:]


def evaluate(model, manifest):
    records = []
    with manifest.open(encoding="utf-8", newline="") as stream:
        for index, row in enumerate(csv.DictReader(stream, delimiter="\t")):
            pcm = read_pcm(manifest.parent / row["file"])
            ref = words(row["reference"])
            if not ref:
                raise ValueError(f"{row['file']}: пустой эталон")
            variants = {"clean": pcm, "noise": add_noise(pcm, SEED + index)}
            for condition, audio in variants.items():
                hyp = recognize(model, audio)
                s, d, ins = errors(ref, words(hyp))
                records.append({**row, "condition": condition, "hyp": hyp,
                                "seconds": len(pcm) / (2 * RATE),
                                "N": len(ref), "S": s, "D": d, "I": ins})
    if not records:
        raise ValueError("Манифест не содержит записей")
    summary = {}
    for condition in ("clean", "noise"):
        group = [r for r in records if r["condition"] == condition]
        totals = {key: sum(r[key] for r in group) for key in "NSDI"}
        n, s, d, ins = (totals[key] for key in "NSDI")
        summary[condition] = {**totals, "WER": (s + d + ins) / n,
                              "exact": sum(r["S"] + r["D"] + r["I"] == 0
                                           for r in group)}
    return {"summary": summary, "records": records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--wav", type=Path)
    modes.add_argument("--manifest", type=Path)
    parser.add_argument("--out", type=Path, default=Path("results.json"))
    args = parser.parse_args()
    SetLogLevel(-1)
    try:
        if not args.model.is_dir():
            raise ValueError(f"Каталог модели не найден: {args.model}")
        model = Model(str(args.model))
        if args.wav:
            print(recognize(model, read_pcm(args.wav)))
        else:
            report = evaluate(model, args.manifest)
            args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2)
                                + "\n", encoding="utf-8")
            print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    except (OSError, ValueError, wave.Error, EOFError, KeyError) as error:
        parser.exit(1, f"Ошибка: {error}\n")


if __name__ == "__main__":
    main()
