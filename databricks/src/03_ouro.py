# Databricks notebook source
# Ouro: receita por mês e canal, pronta para consumo.
from pyspark.sql import functions as F

for nome, padrao in {"catalogo": "main", "schema": "ingestao_adf"}.items():
    dbutils.widgets.text(nome, padrao)
base = f"{dbutils.widgets.get('catalogo')}.{dbutils.widgets.get('schema')}"

# COMMAND ----------

ouro = (
    spark.table(f"{base}.prata_vendas")
    .groupBy(F.date_format("data_venda", "yyyy-MM").alias("mes"), "canal")
    .agg(F.count("*").alias("vendas"), F.sum("receita").alias("receita"))
)
ouro.write.mode("overwrite").saveAsTable(f"{base}.ouro_receita_mensal")
display(spark.table(f"{base}.ouro_receita_mensal").orderBy("mes", "canal"))
