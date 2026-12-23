"""Monta o vídeo a partir do roteiro e da voz.

python video/montar.py         usa as gravações de video/voz (00 a 08, em .m4a, .wav ou .mp3)
python video/montar.py --guia  usa voz sintética e silhueta onde faltar gravação
python video/montar.py --cena 00  monta só uma cena, para conferir a gravação

Imagem: video/camera/00 a 08 (.mp4 ou .mov, com a própria voz) ou video/camera/foto (.jpg ou .png).
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import wave
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from camera import Foto, Video, aplicar, silhueta
from desenho import RAIZ, quadro

AQUI = RAIZ / "video"
FPS, TAXA, ANTES, DEPOIS = 30, 48000, 0.25, 0.55


def ps(*args):
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(AQUI / "audio.ps1"), *map(str, args)], check=True)


def ler_wav(p):
    with wave.open(str(p)) as w:
        if w.getsampwidth() != 2:
            raise SystemExit(f"{p.name}: esperado WAV de 16 bits")
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32).reshape(-1, w.getnchannels()).mean(1)
        taxa = w.getframerate()
    n = int(len(x) * TAXA / taxa)
    x = np.interp(np.arange(n) * (taxa / TAXA), np.arange(len(x)), x)
    if not np.abs(x).max() > 60:
        raise SystemExit(f"{p.name}: gravação sem som")
    x = limpar(x)
    # corta o silêncio das pontas, medindo o volume em janelas de 20 ms
    j = TAXA // 50
    vol = np.sqrt((x[: len(x) // j * j].reshape(-1, j) ** 2).mean(1))
    fala = np.convolve(vol > np.percentile(vol, 95) * 0.08, np.ones(4), "same") >= 3
    alto = np.flatnonzero(fala)
    # um estalo curto e isolado no começo (clique do mouse) não faz parte da fala
    pulo = np.flatnonzero(np.diff(alto) > 17)
    if len(pulo) and alto[pulo[0]] - alto[0] < 8:
        alto = alto[pulo[0] + 1:]
    corte = max(0, (alto[0] - 6) * j)
    x = x[corte: (alto[-1] + 10) * j].copy()
    borda = TAXA // 100
    x[:borda] *= np.linspace(0, 1, borda)
    x[-borda:] *= np.linspace(1, 0, borda)
    # iguala o volume da fala entre as cenas e segura os picos
    ativo = vol[vol > np.percentile(vol, 95) * 0.15]
    x = x * (3600 / np.sqrt(np.mean(ativo ** 2)))
    joelho, teto = 20000, 29000
    a = np.abs(x)
    x = np.where(a > joelho, np.sign(x) * (joelho + (teto - joelho) * np.tanh((a - joelho) / (teto - joelho))), x)
    return x, corte / TAXA


def limpar(x, n=2048, piso=0.12):
    """Reduz o chiado constante: aprende o ruído nos trechos mais baixos e atenua o que não passa dele."""
    salto, jan = n // 4, np.hanning(n + 1)[:-1]
    y = np.pad(x, (n, n + salto))
    idx = np.arange(0, len(y) - n + 1, salto)[:, None] + np.arange(n)
    esp = np.fft.rfft(y[idx] * jan, axis=1)
    mag = np.abs(esp)
    dentro = mag[4:-5]
    energia = (dentro ** 2).sum(1)
    ruido = np.sqrt((dentro[energia <= np.percentile(energia, 8)] ** 2).mean(0))
    # média entre quadros e frequências vizinhas evita o som "metálico"
    pot = mag ** 2
    pot = (np.roll(pot, 1, 0) + 2 * pot + np.roll(pot, -1, 0)) / 4
    pot = (np.roll(pot, 1, 1) + pot + np.roll(pot, -1, 1)) / 3
    ganho = np.clip(1 - 2.5 * ruido ** 2 / np.maximum(pot, 1e-9), piso ** 2, 1) ** 0.5
    ganho[:, np.fft.rfftfreq(n, 1 / TAXA) < 75] = 0
    saida, peso = np.zeros(len(y)), np.zeros(len(y))
    partes = np.fft.irfft(esp * ganho, n, axis=1) * jan
    for i, parte in zip(idx[:, 0], partes):
        saida[i:i + n] += parte
        peso[i:i + n] += jan ** 2
    return (saida / np.maximum(peso, 1e-3))[n:n + len(x)]


def achar(pasta, nome, *exts):
    return next((p for e in exts if (p := AQUI / pasta / f"{nome}.{e}").exists()), None)


def legendas(fala, dur):
    """Divide a fala em trechos curtos, com tempo proporcional ao tamanho."""
    trechos = []
    for frase in re.findall(r"[^.:?]+[.:?]?", fala):
        ps_, atual = frase.split(), ""
        n = max(1, -(-len(frase.strip()) // 68))
        alvo = len(frase.strip()) / n
        for p in ps_:
            if atual and len(atual) + len(p) / 2 > alvo and n > 1:
                trechos.append(atual)
                atual, n = p, n - 1
            else:
                atual = f"{atual} {p}".strip()
        if atual:
            trechos.append(atual)
    total, t, saida = sum(map(len, trechos)), ANTES, []
    for s in trechos:
        fim = t + dur * len(s) / total
        saida.append((t, fim, s))
        t = fim
    return saida


def renderizar(args):
    return np.asarray(quadro(*args))[:, :, ::-1].copy()


def srt(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--guia", action="store_true")
    ap.add_argument("--cena")
    args = ap.parse_args()
    guia = args.guia
    roteiro = [c for c in json.loads((AQUI / "roteiro.json").read_text("utf-8")) if args.cena in (None, c["id"])]
    if not roteiro:
        sys.exit("Cena não encontrada. Use um número de 00 a 08.")
    videos = {c["id"]: achar("camera", c["id"], "mp4", "mov") for c in roteiro}
    # O som do vídeo da câmera tem prioridade: é o único que combina com o movimento da boca.
    vozes = {c["id"]: videos[c["id"]] or achar("voz", c["id"], "wav", "m4a", "mp3") for c in roteiro}
    foto = achar("camera", "foto", "jpg", "jpeg", "png")
    img = silhueta() if guia else None
    if foto:
        img = cv2.imdecode(np.fromfile(foto, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            sys.exit(f"Não consegui abrir {foto}")
    com_rosto = img is not None or any(videos.values())
    sem_rosto = [k for k, v in videos.items() if not v] if img is None and com_rosto else []
    faltam = [k for k, v in vozes.items() if not v]
    if faltam and not guia:
        sys.exit(f"Faltam gravações em video/voz ou video/camera: {', '.join(faltam)}. Para um rascunho com voz sintética, use --guia.")
    if sem_rosto:
        sys.exit(f"Faltam vídeos em video/camera: {', '.join(sem_rosto)}. Grave-os ou inclua uma foto.jpg para essas cenas.")
    if not com_rosto:
        print("Nenhuma imagem em video/camera: o vídeo sairá sem o círculo.")
    saida = AQUI / (f"cena_{args.cena}.mp4" if args.cena else "video_guia.mp4" if faltam else "video_final.mp4")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cenas, faixa = [], []
        for c in roteiro:
            wav = tmp / f"{c['id']}.wav"
            if vozes[c["id"]]:
                ps("-Acao", "converter", "-Entrada", vozes[c["id"]], "-Saida", wav)
            else:
                (tmp / "fala.txt").write_text(c["fala"], "utf-8")
                ps("-Acao", "falar", "-Entrada", tmp / "fala.txt", "-Saida", wav)
            x, corte = ler_wav(wav)
            quadros = round((ANTES + len(x) / TAXA + DEPOIS) * FPS)
            pista = np.zeros(quadros * TAXA // FPS, np.float32)
            ini = int(ANTES * TAXA)
            pista[ini:ini + len(x)] = x[: len(pista) - ini]
            faixa.append(pista)
            cap = AQUI / "capturas" / f"{c['id']}.png"
            rosto = Video(videos[c["id"]], corte - ANTES) if videos[c["id"]] else Foto(img) if img is not None else None
            cenas.append((c, quadros, len(x) / TAXA, Image.open(cap).convert("RGB") if cap.exists() else None, rosto))

        with wave.open(str(tmp / "voz.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(TAXA)
            w.writeframes(np.concatenate(faixa).astype("<i2").tobytes())

        total, feito, blocos = sum(cena[1] for cena in cenas), 0, []
        vid = cv2.VideoWriter(str(tmp / "mudo.avi"), cv2.VideoWriter_fourcc(*"MJPG"), FPS, (1080, 1350))
        vid.set(cv2.VIDEOWRITER_PROP_QUALITY, 97)
        tarefas, rostos = [], []
        for c, quadros, dur, cap, rosto in cenas:
            legs = legendas(c["fala"], dur)
            blocos += [(feito / FPS + a, feito / FPS + b, s) for a, b, s in legs]
            for i in range(quadros):
                t = i / FPS
                leg = next((s for a, b, s in legs if a <= t < b), "")
                tarefas.append((c["id"], t, quadros / FPS, leg, (feito + i) / total, cap, com_rosto))
                rostos.append((rosto, t))
            feito += quadros
        with Pool(max(1, (os.cpu_count() or 2) - 2)) as pool:
            for n, img in enumerate(pool.imap(renderizar, tarefas, chunksize=30), 1):
                rosto, t = rostos[n - 1]
                vid.write(aplicar(img, rosto.em(t)) if rosto else img)
                if n % 600 == 0:
                    print(f"{n}/{total} quadros", flush=True)
        vid.release()
        ps("-Acao", "juntar", "-Entrada", tmp / "mudo.avi", "-Audio", tmp / "voz.wav", "-Saida", saida)
    saida.with_suffix(".srt").write_text("\n".join(f"{i}\n{srt(a)} --> {srt(b)}\n{s}\n" for i, (a, b, s) in enumerate(blocos, 1)), "utf-8")
    print(f"{saida} ({total / FPS:.0f}s)")


if __name__ == "__main__":
    main()
