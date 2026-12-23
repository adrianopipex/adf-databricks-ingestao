"""Gera data/vendas.csv: vendas fictícias, com erros propositais para testar a Prata."""
import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)
PRODUTOS = {"Teclado": 189.90, "Mouse": 89.90, "Monitor": 1149.00, "Headset": 259.90, "Webcam": 219.00}
CANAIS = ["Site", "App", "Loja"]

linhas = []
for i in range(1, 501):
    produto = random.choice(list(PRODUTOS))
    linhas.append([
        f"V{i:04d}",
        (date(2026, 7, 1) + timedelta(days=random.randrange(153))).isoformat(),
        random.choices(CANAIS, weights=[5, 3, 2])[0],
        produto,
        random.randint(1, 4),
        f"{PRODUTOS[produto]:.2f}",
    ])

ruins = random.sample(range(500), 18)
for n in ruins[:8]:
    linhas[n][1] = random.choice(["", "2026-13-40"])   # data ausente ou impossível
for n in ruins[8:14]:
    linhas[n][4] = 0                                    # quantidade inválida
for n in ruins[14:]:
    linhas[n][5] = "-" + linhas[n][5]                   # valor negativo
boas = [l for n, l in enumerate(linhas) if n not in ruins]
linhas += [list(l) for l in random.sample(boas, 12)]    # vendas repetidas
random.shuffle(linhas)

with open(Path(__file__).with_name("vendas.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["id_venda", "data_venda", "canal", "produto", "quantidade", "valor_unitario"])
    w.writerows(linhas)
