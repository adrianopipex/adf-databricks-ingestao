# Databricks notebook source
# Testa Bronze, Prata e Ouro sem Azure: o CSV do repositório faz o papel do arquivo entregue pelo Data Factory.
# Abra o repositório como Git folder e clique em Run all.
import os
import shutil

catalogo = spark.sql("SELECT current_catalog()").first()[0]
schema = "ingestao_adf"
base = f"{catalogo}.{schema}"

# O volume substitui o Data Lake/landing neste teste local no Databricks.
spark.sql(f"CREATE SCHEMA IF NOT EXISTS {base}")
spark.sql(f"CREATE VOLUME IF NOT EXISTS {base}.landing")

# COMMAND ----------

origem = os.path.abspath(os.path.join(os.getcwd(), "..", "..", "data", "vendas.csv"))
pasta = f"/Volumes/{catalogo}/{schema}/landing/vendas"
arquivo = f"{pasta}/vendas_teste.csv"

# Git folder: o diretório atual normalmente é databricks/src; a origem sobe dois níveis até data/.
os.makedirs(pasta, exist_ok=True)
if not os.path.exists(arquivo):
    shutil.copyfile(origem, arquivo)
print(arquivo)

# COMMAND ----------

parametros = {"catalogo": catalogo, "schema": schema, "entidade": "vendas", "arquivo": arquivo}

# A Bronze roda duas vezes com o mesmo arquivo: a segunda não pode acrescentar linhas.
for notebook in ("01_bronze", "01_bronze", "02_prata", "03_ouro"):
    dbutils.notebook.run(f"./{notebook}", 1200, parametros)
    print(notebook, "ok")

# COMMAND ----------

obtido = {
    t: spark.table(f"{base}.{t}").count()
    for t in ("bronze_vendas", "quarentena_vendas", "prata_vendas", "ouro_receita_mensal")
}
obtido["receita"] = str(spark.sql(f"SELECT sum(receita) FROM {base}.ouro_receita_mensal").first()[0])
esperado = {
    "bronze_vendas": 512,
    "quarentena_vendas": 18,
    "prata_vendas": 482,
    "ouro_receita_mensal": 15,
    "receita": "467215.20",
}

# Imprime cada comparação para facilitar a identificação da etapa divergente.
for item, valor in esperado.items():
    print(f"{'OK  ' if obtido[item] == valor else 'ERRO'} {item}: {obtido[item]} (esperado {valor})")
assert obtido == esperado, "Os totais não batem com o esperado"

# COMMAND ----------

display(spark.table(f"{base}.ouro_receita_mensal").orderBy("mes", "canal"))
