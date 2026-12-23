"""Desenha as cenas do vídeo e a arquitetura. Coordenadas em pixels finais; o traço é feito em 2x."""
import sys
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "data"))
from conferir import calcular  # noqa: E402

N = calcular()
E = 2
FUNDO, PAINEL, LINHA = "#0E1B2A", "#17293D", "#34495F"
BRANCO, TEXTO = "#FFFFFF", "#C9D5E1"
BRONZE, PRATA, OURO, AZUL, VERMELHO = "#C4804A", "#B8C2CC", "#E5B54A", "#5AA9E6", "#F08A7B"
ARQ = {"r": "segoeui", "s": "seguisb", "b": "segoeuib", "m": "consola"}


@lru_cache(None)
def fonte(peso, tam):
    return ImageFont.truetype(f"C:/Windows/Fonts/{ARQ[peso]}.ttf", int(tam * E))


def mistura(cor, a, base=FUNDO):
    a = max(0.0, min(1.0, a))
    c, b = ([int(x[i:i + 2], 16) for i in (1, 3, 5)] for x in (cor, base))
    return tuple(round(q + (p - q) * a) for p, q in zip(c, b))


def suave(t, ini, dur=0.5):
    x = max(0.0, min(1.0, (t - ini) / dur))
    return 1 - (1 - x) ** 3


class Tracos:
    """Anota os traços sem desenhar, para reconhecer quadros iguais ao anterior."""

    def __init__(self):
        self.lista = []

    def __getattr__(self, nome):
        return lambda *a, **k: self.lista.append((nome, a, k))


class Tela:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.d = Tracos()
        self.pontos = []  # dados em movimento: desenhados por último, sobre a cena parada

    def imagem(self, captura=None):
        img = Image.new("RGB", (self.w * E, self.h * E), FUNDO)
        if captura:
            im = captura.copy()
            im.thumbnail((1000 * E, 1000 * E))
            img.paste(im, ((self.w * E - im.width) // 2, 40 * E + (1000 * E - im.height) // 2))
        d = ImageDraw.Draw(img)
        for nome, a, k in self.d.lista:
            getattr(d, nome)(*a, **k)
        return img.resize((self.w, self.h), Image.BOX)

    def texto(self, x, y, s, tam=36, cor=TEXTO, peso="r", a=1.0, anc="la", base=FUNDO):
        if a > 0:
            self.d.text((x * E, y * E), s, font=fonte(peso, tam), fill=mistura(cor, a, base), anchor=anc)

    def largura(self, s, tam, peso="r"):
        return fonte(peso, tam).getlength(s) / E

    def caixa(self, x, y, w, h, cor=PAINEL, borda=None, a=1.0, r=16):
        if a > 0:
            self.d.rounded_rectangle([x * E, y * E, (x + w) * E, (y + h) * E], r * E, fill=mistura(cor, a),
                                     outline=mistura(borda, a) if borda else None, width=3 * E)

    def linha(self, x1, y1, x2, y2, cor=LINHA, a=1.0, esp=4):
        if a > 0:
            self.d.line([x1 * E, y1 * E, x2 * E, y2 * E], fill=mistura(cor, a), width=esp * E)

    def bola(self, x, y, r, cor, a=1.0):
        if a > 0:
            self.d.ellipse([(x - r) * E, (y - r) * E, (x + r) * E, (y + r) * E], fill=mistura(cor, a))

    def ponto(self, x, y, cor, a=1.0, r=9):
        if a > 0.02:
            self.pontos.append((x, y, r, cor, a))

    def seta(self, x1, y1, x2, y2, a=1.0, cor=TEXTO):
        if a <= 0:
            return
        x, y = x1 + (x2 - x1) * a, y1 + (y2 - y1) * a
        self.linha(x1, y1, x, y, cor)
        if a > 0.9:
            pts = [(x2, y2), (x2 - 12, y2 - 18), (x2 + 12, y2 - 18)] if x1 == x2 else [(x2, y2), (x2 - 18, y2 - 12), (x2 - 18, y2 + 12)]
            self.d.polygon([(p * E, q * E) for p, q in pts], fill=mistura(cor, 1))


def titulo(c, t, *linhas):
    for i, l in enumerate(linhas):
        c.texto(70, 90 + i * 80, l, 64, BRANCO, "b", suave(t, 0.05 + i * 0.12))


def cena00(c, t, T):
    c.texto(70, 250, "Do CSV à tabela", 84, BRANCO, "b", suave(t, 0.05))
    c.texto(70, 355, "no Databricks", 84, OURO, "b", suave(t, 0.2))
    c.texto(70, 490, "Com Azure Data Factory, passo a passo", 40, TEXTO, "r", suave(t, 0.5))
    a = suave(t, 0.8)
    c.caixa(70, 700, 8, 120, cor=OURO, a=a, r=4)
    c.texto(105, 700, "Adriano", 52, BRANCO, "b", a)
    c.texto(105, 772, "Engenharia de dados", 36, TEXTO, "r", a)


def cena01(c, t, T):
    fontes = ["vendas.csv", "clientes.csv", "estoque.csv", "metas.csv"]
    titulo(c, t, "Um pipeline só para", "qualquer CSV")
    for i, f in enumerate(fontes):
        a, y = suave(t, 0.5 + i * 0.35), 340 + i * 105
        c.caixa(70, y, 330, 78, a=a)
        c.texto(100, y + 39, f, 32, TEXTO, "m", a, "lm", PAINEL)
        s = suave(t, T * 0.45 + i * 0.12)
        if s > 0:
            c.linha(400, y + 39, 400 + 190 * s, y + 39 + (536 - y - 39) * s, AZUL)
    a = suave(t, T * 0.45)
    c.caixa(590, 446, 420, 180, borda=AZUL, a=a)
    c.texto(800, 510, "Azure Data Factory", 38, BRANCO, "b", a, "mm", PAINEL)
    c.texto(800, 565, "1 pipeline", 32, AZUL, "s", a, "mm", PAINEL)
    b = suave(t, T * 0.7)
    c.seta(800, 626, 800, 760, b)
    c.caixa(590, 770, 420, 150, borda=OURO, a=b)
    c.texto(800, 825, "Databricks", 38, BRANCO, "b", b, "mm", PAINEL)
    c.texto(800, 875, "tabelas Delta", 32, OURO, "s", b, "mm", PAINEL)


def no_caminho(pts, x):
    """Posição em uma linha quebrada; x vai de 0 (primeiro ponto) a len(pts) - 1 (último)."""
    i = min(int(x), len(pts) - 2)
    f = x - i
    return pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f


def cena02(c, t, T):
    titulo(c, t, "O caminho do dado")
    X = 115
    itens = [("Origem", "CSV por HTTP", TEXTO, 0.0), ("Azure Data Factory", "copia e aciona o job", AZUL, 0.03),
             ("Data Lake (ADLS Gen2)", "arquivo original, em landing", AZUL, 0.24), ("Databricks", "job com três tarefas", OURO, 0.45)]
    camadas = [("Bronze", BRONZE, 0.72), ("Prata", PRATA, 0.8), ("Ouro", OURO, 0.87)]
    nos = [(X, 265 + i * 160) for i in range(4)] + [(X, 945)] + [(360 + i * 270, 945) for i in range(3)]
    chegada = [T * q for q in (0.04, 0.14, 0.3, 0.5, 0.64, 0.72, 0.8, 0.87)]
    # trilho: cresce junto com o primeiro dado
    frente = float(np.interp(t, chegada, range(8)))
    for i in range(7):
        if frente > i:
            x, y = no_caminho(nos, min(frente, i + 1))
            c.linha(*nos[i], x, y)
    for (x, y), (n, s, cor, q) in zip(nos, itens):
        a = suave(t, T * q)
        c.bola(x, y, 22, cor, a)
        c.bola(x, y, 15, FUNDO, a)
        c.caixa(190, y - 56, 820, 112, borda=cor, a=a)
        c.texto(600, y - 19, n, 38, BRANCO, "b", a, "mm", PAINEL)
        c.texto(600, y + 25, s, 29, TEXTO, "r", a, "mm", PAINEL)
    for (x, y), (n, cor, q) in zip(nos[5:], camadas):
        a = suave(t, T * (q - 0.03))
        c.bola(x, y, 36, cor, a)
        c.texto(x, 1010, n, 32, BRANCO, "s", a, "mm")
    # cada dado repete o percurso do primeiro, com atraso, e muda de cor ao sair de cada camada
    for k in range(int(t / 0.55) + 1):
        x = float(np.interp(t - k * 0.55, chegada, range(8)))
        if 0 < x < 7:
            cor = BRONZE if 5 <= x < 6 else PRATA if x >= 6 else BRANCO
            if x < 5 or min(x % 1, 1 - x % 1) > 0.15:
                c.ponto(*no_caminho(nos, x), cor)


def cena03(c, t, T):
    titulo(c, t, "A origem é um parâmetro")
    troca = t > T * 0.5
    vals = [("url_base", "https://raw.githubusercontent.com/", "https://dados.exemplo.com/"),
            ("caminho", ".../main/data/vendas.csv", "publico/clientes.csv"), ("entidade", "vendas", "clientes")]
    c.texto(70, 215, "pl_ingestao_csv  ·  parâmetros", 32, AZUL, "s", suave(t, 0.3))
    for i, (n, v1, v2) in enumerate(vals):
        y, a = 285 + i * 175, suave(t, 0.5 + i * 0.5)
        c.texto(70, y, n, 31, TEXTO, "s", a)
        c.caixa(70, y + 48, 940, 84, borda=OURO if troca else LINHA, a=a)
        b = suave(t, T * 0.5 + i * 0.15) if troca else a
        c.texto(100, y + 90, v2 if troca else v1, 34, BRANCO, "m", b, "lm", PAINEL)
    a = suave(t, T * 0.78)
    c.texto(70, 850, "Origem em banco de dados?", 36, BRANCO, "s", a)
    c.texto(70, 902, "Muda a atividade de cópia. O job do Databricks fica.", 34, TEXTO, "r", a)


def cena04(c, t, T):
    titulo(c, t, "O arquivo chega intacto")
    for x, n, cor, q in [(70, "Origem", TEXTO, 0.2), (620, "Data Lake", AZUL, 0.8)]:
        a = suave(t, q)
        c.caixa(x, 260, 390, 330, borda=cor, a=a)
        c.texto(x + 195, 310, n, 36, BRANCO, "b", a, "mm", PAINEL)
        for i, l in enumerate(["V0001,2026-...", "V0002,,Site...", "V0003,2026-..."]):
            b = a if x == 70 else suave(t, T * 0.3 + i * 0.3)
            c.texto(x + 40, 375 + i * 62, l, 32, TEXTO, "m", b, "la", PAINEL)
    c.seta(475, 425, 605, 425, suave(t, 1.0), AZUL)
    a = suave(t, T * 0.45)
    c.texto(70, 670, "Onde ele fica", 34, AZUL, "s", a)
    c.caixa(70, 725, 940, 90, a=a)
    c.texto(100, 770, "landing/vendas/vendas_<data>_<hora>.csv", 36, BRANCO, "m", a, "lm", PAINEL)
    c.texto(70, 875, "Mudou uma regra? O original continua aqui.", 36, TEXTO, "r", suave(t, T * 0.65))


def cena05(c, t, T):
    titulo(c, t, "Bronze: carregar sem mexer")
    c.bola(975, 135, 28, BRONZE, suave(t, 0.3))
    cod = ["COPY INTO bronze_vendas", "FROM (", "  SELECT *,", "    _metadata.file_path AS _arquivo,",
           "    current_timestamp() AS _ingerido_em", "  FROM '<arquivo>'", ")", "FILEFORMAT = CSV", "FORMAT_OPTIONS (",
           "  'header' = 'true',", "  'inferSchema' = 'false'", ")", "COPY_OPTIONS ('mergeSchema' = 'true')"]
    c.caixa(70, 220, 940, 640, a=suave(t, 0.2))
    foco = {3} if T * 0.4 < t < T * 0.62 else {10} if T * 0.12 < t <= T * 0.4 else set()
    for i, l in enumerate(cod):
        c.texto(105, 245 + i * 46, l, 33, OURO if i in foco or i == 0 else TEXTO, "m", suave(t, 0.3 + i * 0.1), "la", PAINEL)
    a = suave(t, T * 0.66)
    c.texto(70, 900, "Mesmo arquivo, segunda execução:", 34, TEXTO, "r", a)
    c.texto(70, 950, "0 linhas novas", 46, OURO, "b", a)


def cena06(c, t, T):
    titulo(c, t, "Prata: só passa o que é válido")
    a = suave(t, 0.2)
    c.linha(130, 330, 330, 330, a=a)
    c.linha(750, 330, 950, 330, a=a)
    c.bola(118, 330, 40, BRONZE, a)
    c.texto(118, 400, "Bronze", 30, BRANCO, "s", a, "mm")
    c.bola(962, 330, 40, PRATA, a)
    c.texto(962, 400, "Prata", 30, BRANCO, "s", a, "mm")
    c.caixa(330, 215, 420, 230, borda=PRATA, a=a)
    for i, r in enumerate(["data válida", "quantidade e valor > 0", "sem venda repetida"]):
        b, y = suave(t, T * (0.05, 0.12, 0.27)[i]), 268 + i * 62
        c.bola(368, y, 9, PRATA, b)
        c.texto(394, y, r, 31, BRANCO, "r", b, "lm", PAINEL)
    # os reprovados caem do filtro para a quarentena
    q = suave(t, T * 0.12)
    c.linha(690, 445, 690, 490, VERMELHO, q)
    c.caixa(560, 492, 450, 72, borda=VERMELHO, a=q)
    c.texto(785, 528, "Quarentena, com o motivo", 30, BRANCO, "s", q, "mm", PAINEL)
    for k in range(int(max(0, t - 0.8) / 0.22) + 1):
        u = t - 0.8 - k * 0.22
        ruim, repetido = k % 7 == 5, k % 11 == 8
        if 0 < u < 0.9:
            c.ponto(158 + 172 * u / 0.9, 330 + 14 * np.sin(k * 2.4), BRONZE)
        elif ruim and 1.5 < u < 2.0:
            c.ponto(690, 445 + 47 * (u - 1.5) / 0.5, VERMELHO, r=11)
        elif not ruim and not repetido and 1.5 < u < 2.4:
            c.ponto(750 + 172 * (u - 1.5) / 0.9, 330, PRATA)
    a = suave(t, T * 0.45)
    c.texto(70, 528, f"{N['bronze']}", 84, BRANCO, "b", a, "lm")
    c.texto(245, 538, "linhas na Bronze", 34, TEXTO, "r", a, "lm")
    for i, (k, n, cor) in enumerate([("prata", "seguem para a Prata", PRATA), ("quarentena", "vão para a quarentena", VERMELHO), ("repetidas", "eram repetidas", AZUL)]):
        a, y = suave(t, T * (0.57 + (0, 0.1, 0.29)[i])), 625 + i * 130
        c.caixa(70, y, 940, 108, a=a)
        c.caixa(70, y, 14, 108, cor=cor, a=a, r=6)
        c.texto(240, y + 54, str(N[k]), 58, BRANCO, "b", a, "rm", PAINEL)
        c.texto(280, y + 54, n, 38, BRANCO, "r", a, "lm", PAINEL)


def reais(v):
    return "R$ " + f"{v:,.0f}".replace(",", ".")


MESES = {"07": "jul", "08": "ago", "09": "set", "10": "out", "11": "nov"}


def cena07(c, t, T):
    troca = T * 0.42
    if t < troca:
        titulo(c, t, "Ouro: receita somada")
    else:
        titulo(c, t - troca, "Do Databricks ao painel")
    # caminho Ouro -> Power BI
    a, b = suave(t, 0.2), suave(t, troca)
    c.bola(96, 232, 26, OURO, a)
    c.texto(136, 232, "Ouro", 34, BRANCO, "s", a, "lm")
    c.linha(235, 232, 235 + 575 * b, 232, a=b)
    c.texto(830, 232, "Power BI", 38, BRANCO, "b", b, "lm")
    for k in range(int(max(0, t - troca - 0.3) / 0.28) + 1):
        u = (t - troca - 0.3 - k * 0.28) / 1.5
        if 0 < u < 1:
            c.ponto(235 + 575 * u, 232, OURO)
    if t < troca:
        c.caixa(70, 300, 940, 640, a=suave(t, 0.3))
        for x, n, anc in ((110, "mês", "lm"), (420, "canal", "lm"), (970, "receita", "rm")):
            c.texto(x, 345, n, 31, TEXTO, "s", suave(t, 0.4), anc, PAINEL)
        c.linha(105, 380, 975, 380, a=suave(t, 0.4), esp=2)
        for i, (mes, canal, v) in enumerate(N["mes_canal"][:8]):
            f = suave(t, 0.7 + i * 0.3, 0.7)
            y = 418 + i * 64
            c.texto(110, y, mes, 33, BRANCO, "r", f, "lm", PAINEL)
            c.texto(420, y, canal, 33, BRANCO, "r", f, "lm", PAINEL)
            c.texto(970, y, reais(v * f), 33, BRANCO, "s", f, "rm", PAINEL)
        c.texto(70, 975, f"8 das {N['ouro']} linhas da tabela", 29, TEXTO, "r", suave(t, 1.5))
        return
    u = t - troca
    # indicadores
    for i, (n, v, fmt) in enumerate([("Receita total", N["receita"], reais), ("Vendas", N["prata"], lambda v: f"{v:.0f}"),
                                     ("Receita por venda", N["receita"] / N["prata"], reais)]):
        a, x = suave(u, 0.4 + i * 0.2), 70 + i * 318
        c.caixa(x, 290, 304, 128, a=a)
        c.texto(x + 24, 324, n, 27, TEXTO, "r", a, "lm", PAINEL)
        c.texto(x + 24, 376, fmt(v * suave(u, 0.5 + i * 0.2, 1.2)), 42, BRANCO, "b", a, "lm", PAINEL)
    # receita por mês
    a = suave(u, 1.0)
    c.caixa(70, 434, 940, 300, a=a)
    c.texto(94, 464, "Receita por mês (R$ mil)", 28, BRANCO, "s", a, "lm", PAINEL)
    topo = max(N["mes"].values())
    c.linha(94, 690, 986, 690, a=a, esp=2)
    for i, (m, v) in enumerate(N["mes"].items()):
        g, x = suave(u, 1.2 + i * 0.15, 0.8), 94 + 178.4 * (i + 0.5)
        h = 150 * v / topo * g
        if h > 6:
            c.caixa(x - 38, 690 - h, 76, h, cor=OURO, r=4)
            c.d.rectangle([(x - 38) * E, 685 * E, (x + 38) * E, 690 * E], fill=OURO)
        c.texto(x, 690 - h - 20, f"{v / 1000:.0f}", 27, BRANCO, "s", g, "mm", PAINEL)
        c.texto(x, 712, MESES[m[-2:]], 26, TEXTO, "r", a, "mm", PAINEL)
    # receita por canal
    a = suave(u, 1.8)
    c.caixa(70, 750, 940, 206, a=a)
    c.texto(94, 780, "Receita por canal", 28, BRANCO, "s", a, "lm", PAINEL)
    topo = max(N["canal"].values())
    for i, (k, v) in enumerate(N["canal"].items()):
        g, y = suave(u, 2.0 + i * 0.15, 0.8), 824 + i * 46
        c.texto(94, y, k, 28, BRANCO, "r", a, "lm", PAINEL)
        w = 610 * v / topo * g
        if w > 10:
            c.caixa(185, y - 12, w, 24, cor=OURO, r=4)
            c.d.rectangle([185 * E, (y - 12) * E, 190 * E, (y + 12) * E], fill=OURO)
        c.texto(185 + w + 14, y, reais(v), 27, BRANCO, "s", g, "lm", PAINEL)
    c.texto(70, 985, "Painel ilustrativo, com vendas fictícias de jul a nov de 2026", 29, TEXTO, "r", suave(u, 0.6), "lm")
    c.texto(70, 1032, "SELECT mes, canal, receita FROM ouro_receita_mensal", 29, OURO, "m", suave(t, T * 0.75), "lm")


def cena08(c, t, T):
    titulo(c, t, "Está tudo no GitHub")
    for i, (n, s) in enumerate([("adf/", "pipeline, datasets e conexões"), ("databricks/", "job e notebooks"),
                                ("data/", "CSV de exemplo"), ("README.md", "passo a passo")]):
        a, y = suave(t, 0.4 + i * 0.4), 250 + i * 120
        c.caixa(70, y, 940, 96, a=a)
        c.texto(105, y + 48, n, 36, OURO, "m", a, "lm", PAINEL)
        c.texto(400, y + 48, s, 36, BRANCO, "r", a, "lm", PAINEL)
    a = suave(t, T * 0.55)
    c.texto(70, 800, "Qual origem você", 60, BRANCO, "b", a)
    c.texto(70, 872, "ligaria primeiro?", 60, OURO, "b", a)


CENAS = {f"{i:02d}": f for i, f in enumerate([cena00, cena01, cena02, cena03, cena04, cena05, cena06, cena07, cena08])}


def quebrar(c, s, tam, larg):
    linhas, atual = [], ""
    for p in s.split():
        if atual and c.largura(f"{atual} {p}", tam, "s") > larg:
            linhas.append(atual)
            atual = p
        else:
            atual = f"{atual} {p}".strip()
    return linhas + [atual]


_ultimo = {}


def quadro(cid, t, T, legenda="", progresso=0.0, captura=None, com_rosto=False):
    c = Tela(1080, 1350)
    if not captura:
        CENAS[cid](c, t, T)
    if legenda:
        x, larg = (660, 700) if com_rosto else (540, 940)
        ls = quebrar(c, legenda, 42, larg)
        for i, l in enumerate(ls):
            c.texto(x, 1190 + (i - (len(ls) - 1) / 2) * 56, l, 42, BRANCO, "s", 1, "mm")
    chave = (cid, repr([(n, a, {**k, "font": id(k.get("font"))}) for n, a, k in c.d.lista]))
    if _ultimo.get("chave") != chave:
        _ultimo.update(chave=chave, img=c.imagem(captura))
    img = _ultimo["img"].copy()
    if c.pontos:
        px = np.array(img)
        for x, y, r, cor, a in c.pontos:
            cv2.circle(px, (round(x * 16), round(y * 16)), round(r * 16 * min(1, 0.4 + a)), mistura(cor, a), -1, cv2.LINE_AA, 4)
        img = Image.fromarray(px)
    ImageDraw.Draw(img).rectangle([0, 1342, round(1080 * progresso), 1350], fill=OURO)
    return img


def arquitetura():
    c = Tela(1920, 1080)
    c.texto(80, 60, "Ingestão de CSV com Azure Data Factory e Databricks", 52, BRANCO, "b")
    # Azure Data Factory
    c.caixa(480, 190, 1360, 260, cor=FUNDO, borda=AZUL)
    c.texto(510, 208, "Azure Data Factory  ·  pl_ingestao_csv", 30, AZUL, "s")
    c.caixa(80, 270, 300, 140, borda=TEXTO)
    c.texto(230, 320, "Origem", 34, BRANCO, "b", 1, "mm", PAINEL)
    c.texto(230, 366, "CSV por HTTP", 27, TEXTO, "r", 1, "mm", PAINEL)
    for x, n, s in [(520, "1. Definir nome", "entidade + data e hora"), (960, "2. Copiar CSV", "cópia binária"), (1400, "3. Executar job", "atividade DatabricksJob")]:
        c.caixa(x, 270, 390, 140)
        c.texto(x + 195, 320, n, 32, BRANCO, "b", 1, "mm", PAINEL)
        c.texto(x + 195, 366, s, 27, TEXTO, "r", 1, "mm", PAINEL)
    c.seta(910, 340, 956, 340)
    c.seta(1350, 340, 1396, 340)
    # origem -> cópia, por baixo da atividade 1
    c.linha(230, 410, 230, 490, TEXTO); c.linha(230, 490, 1060, 490, TEXTO)
    c.linha(1060, 490, 1060, 428, TEXTO)
    c.d.polygon([(1060 * E, 412 * E), (1048 * E, 430 * E), (1072 * E, 430 * E)], fill=TEXTO)
    c.texto(250, 500, "lê o arquivo", 25, TEXTO)
    # Data Lake
    c.caixa(80, 620, 400, 300, borda=AZUL)
    c.texto(280, 675, "ADLS Gen2", 34, BRANCO, "b", 1, "mm", PAINEL)
    c.texto(280, 725, "container landing", 27, TEXTO, "r", 1, "mm", PAINEL)
    c.texto(280, 805, "<entidade>/", 26, TEXTO, "m", 1, "mm", PAINEL)
    c.texto(280, 845, "<entidade>_<data>.csv", 26, TEXTO, "m", 1, "mm", PAINEL)
    c.linha(1230, 410, 1230, 550, TEXTO); c.linha(1230, 550, 280, 550, TEXTO); c.seta(280, 550, 280, 614)
    c.texto(500, 560, "grava o original", 25, TEXTO)
    # Databricks
    c.caixa(600, 620, 1240, 300, cor=FUNDO, borda=OURO)
    c.texto(630, 638, "Azure Databricks  ·  job ingestao_csv (serverless)", 30, OURO, "s")
    c.seta(1595, 410, 1595, 614)
    c.texto(1612, 500, "entidade e arquivo", 25, TEXTO)
    for x, n, s, cor in [(640, "Bronze", "COPY INTO", BRONZE), (1050, "Prata", "regras e quarentena", PRATA), (1460, "Ouro", "receita por mês e canal", OURO)]:
        c.caixa(x, 710, 340, 170)
        c.bola(x + 170, 750, 20, cor)
        c.texto(x + 170, 800, n, 32, BRANCO, "b", 1, "mm", PAINEL)
        c.texto(x + 170, 845, s, 26, TEXTO, "r", 1, "mm", PAINEL)
    c.seta(480, 795, 636, 795); c.seta(980, 795, 1046, 795); c.seta(1390, 795, 1456, 795)
    c.texto(80, 975, "Unity Catalog controla o acesso ao lake e às tabelas. ADF e Databricks usam identidade gerenciada: nenhuma senha no código.", 28, TEXTO)
    c.imagem().save(RAIZ / "docs/arquitetura.png", optimize=True)


if __name__ == "__main__":
    arquitetura()
