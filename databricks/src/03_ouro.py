# Databricks notebook source
# Ouro: receita por mês e canal, pronta para consumo.
import re

from pyspark.sql import functions as F

for nome, padrao in {"catalogo": "main", "schema": "ingestao_adf"}.items():
    dbutils.widgets.text(nome, padrao)
catalogo = dbutils.widgets.get("catalogo")
schema = dbutils.widgets.get("schema")

# Estes nomes são interpolados em SQL; a validação impede identificadores inesperados.
for valor in (catalogo, schema):
    if not re.fullmatch(r"\w+", valor):
        raise ValueError(f"Nome inválido: {valor!r}")
base = f"{catalogo}.{schema}"

# COMMAND ----------

# A camada Ouro consolida a Prata para consumo analítico.
ouro = (
    spark.table(f"{base}.prata_vendas")
    .groupBy(F.date_format("data_venda", "yyyy-MM").alias("mes"), "canal")
    .agg(F.count("*").alias("vendas"), F.sum("receita").alias("receita"))
)
ouro.write.mode("overwrite").saveAsTable(f"{base}.ouro_receita_mensal")
display(spark.table(f"{base}.ouro_receita_mensal").orderBy("mes", "canal"))
