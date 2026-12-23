"""Aplica as regras da Prata em pandas e mostra os totais que o Databricks deve devolver."""
from pathlib import Path
import pandas as pd


def calcular():
    b = pd.read_csv(Path(__file__).with_name("vendas.csv"), dtype=str)
    data = pd.to_datetime(b.data_venda, format="%Y-%m-%d", errors="coerce")
    qtd = pd.to_numeric(b.quantidade, errors="coerce")
    valor = pd.to_numeric(b.valor_unitario, errors="coerce")
    ok = b.id_venda.notna() & data.notna() & (qtd > 0) & (valor > 0)
    prata = b[ok].assign(receita=(qtd * valor)[ok], mes=data[ok].dt.strftime("%Y-%m")).drop_duplicates("id_venda")
    return {
        "bronze": len(b),
        "quarentena": int((~ok).sum()),
        "repetidas": int(ok.sum()) - len(prata),
        "prata": len(prata),
        "ouro": prata.groupby(["mes", "canal"]).ngroups,
        "receita": round(prata.receita.sum(), 2),
        "mes": prata.groupby("mes").receita.sum().round(2).to_dict(),
        "mes_canal": prata.groupby(["mes", "canal"]).receita.sum().round(2).reset_index().values.tolist(),
        "canal": prata.groupby("canal").receita.sum().round(2).sort_values(ascending=False).to_dict(),
    }


if __name__ == "__main__":
    for k, v in calcular().items():
        print(f"{k}: {v}")
