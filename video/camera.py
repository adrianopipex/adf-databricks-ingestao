"""Recorta o rosto do vídeo ou da foto e aplica o círculo no quadro."""
import cv2
import numpy as np

X, Y, R = 175, 1190, 115
LADO = 2 * R
OURO_BGR = (0x4A, 0xB5, 0xE5)


def _mascara(raio):
    m = np.zeros((LADO * 4, LADO * 4), np.uint8)
    cv2.circle(m, (R * 4, R * 4), raio * 4, 255, -1)
    return (cv2.resize(m, (LADO, LADO), interpolation=cv2.INTER_AREA) / 255.0)[:, :, None]


FORA, DENTRO = _mascara(R - 1), _mascara(R - 6)


def recorte(quadros):
    """Quadrado em volta do rosto; sem rosto encontrado, usa o centro."""
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    h, w = quadros[0].shape[:2]
    achados = []
    for q in quadros:
        cinza = cv2.cvtColor(q, cv2.COLOR_BGR2GRAY)
        rostos = det.detectMultiScale(cinza, 1.1, 6, minSize=(min(h, w) // 8,) * 2)
        if len(rostos):
            achados.append(max(rostos, key=lambda r: r[2]))
    if achados:
        x, y, l, _ = np.median(achados, axis=0)
        lado, cx, cy = l * 2.1, x + l / 2, y + l * 0.55
    else:
        lado, cx, cy = min(h, w), w / 2, h / 2
    lado = int(min(lado, h, w))
    x0 = int(np.clip(cx - lado / 2, 0, w - lado))
    y0 = int(np.clip(cy - lado / 2, 0, h - lado))
    return x0, y0, lado


def silhueta():
    img = np.full((800, 800, 3), (0x59, 0x41, 0x2A), np.uint8)
    cv2.ellipse(img, (400, 324), (136, 144), 0, 0, 360, (0xB7, 0xA3, 0x8F), -1, cv2.LINE_AA)
    cv2.ellipse(img, (400, 800), (272, 280), 0, 0, 360, (0xB7, 0xA3, 0x8F), -1, cv2.LINE_AA)
    return img


class Foto:
    def __init__(self, img):
        # Foto quadrada já está enquadrada; nas outras, procura o rosto.
        h, w = img.shape[:2]
        x, y, l = (0, 0, w) if h == w else recorte([img])
        self.img = cv2.resize(img[y:y + l, x:x + l], (LADO, LADO), interpolation=cv2.INTER_AREA)

    def em(self, t):
        return self.img


class Video:
    """Entrega o quadro certo pelo tempo gravado no arquivo, mesmo com taxa de quadros variável."""

    def __init__(self, caminho, inicio):
        self.cap, self.inicio = cv2.VideoCapture(str(caminho)), inicio
        n = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
        amostras = []
        for i in range(5):
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, n * (i + 1) // 6)
            ok, q = self.cap.read()
            if ok:
                amostras.append(q)
        if not amostras:
            raise SystemExit(f"Não consegui ler a imagem de {caminho}")
        self.corte = recorte(amostras)
        self.cap.release()
        self.cap = cv2.VideoCapture(str(caminho))
        self.atual = self.prox = self._ler()

    def _ler(self):
        ok, q = self.cap.read()
        if not ok:
            return None
        t = self.cap.get(cv2.CAP_PROP_POS_MSEC) / 1000
        x, y, l = self.corte
        return t, cv2.resize(q[y:y + l, x:x + l], (LADO, LADO), interpolation=cv2.INTER_AREA)

    def em(self, t):
        while self.prox and self.prox[0] <= t + self.inicio + 0.001:
            self.atual, self.prox = self.prox, self._ler()
        return self.atual[1]


def aplicar(quadro, rosto):
    area = quadro[Y - R:Y + R, X - R:X + R]
    borda = area * (1 - FORA) + np.array(OURO_BGR) * FORA
    area[:] = (borda * (1 - DENTRO) + rosto * DENTRO).round().astype(np.uint8)
    return quadro
