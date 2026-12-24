# Databricks notebook source
# Prata: tipos, regras de qualidade e uma linha por venda. Regras específicas de "vendas".
import re

from pyspark.sql import functions as F
from pyspark.sql.window import Window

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

# try_cast devolve nulo quando o valor não converte, em vez de derrubar o job.
avaliada = (
    spark.table(f"{base}.bronze_vendas")
    .withColumn("dt", F.expr("try_cast(data_venda AS DATE)"))
    .withColumn("qtd", F.expr("try_cast(quantidade AS INT)"))
    .withColumn("valor", F.expr("try_cast(valor_unitario AS DECIMAL(12,2))"))
    .withColumn(
        "motivo",
        F.when(F.col("id_venda").isNull(), "id ausente")
        .when(F.col("dt").isNull(), "data inválida")
        .when(F.col("qtd").isNull() | (F.col("qtd") <= 0), "quantidade inválida")
        .when(F.col("valor").isNull() | (F.col("valor") <= 0), "valor inválido"),
    )
)

# COMMAND ----------

# A quarentena preserva os registros inválidos para correção e auditoria.
colunas = ["id_venda", "data_venda", "canal", "produto", "quantidade", "valor_unitario", "motivo"]
(
    avaliada.where("motivo IS NOT NULL").select(colunas).distinct()
    .write.mode("overwrite").saveAsTable(f"{base}.quarentena_vendas")
)

# COMMAND ----------

# Se o mesmo ID aparecer em mais de uma carga, prevalece a ingestão mais recente.
mais_recente = Window.partitionBy("id_venda").orderBy(F.col("_ingerido_em").desc())
(
    avaliada.where("motivo IS NULL")
    .withColumn("ordem", F.row_number().over(mais_recente))
    .where("ordem = 1")
    .select(
        "id_venda",
        F.col("dt").alias("data_venda"),
        "canal",
        "produto",
        F.col("qtd").alias("quantidade"),
        F.col("valor").alias("valor_unitario"),
        (F.col("qtd") * F.col("valor")).alias("receita"),
    )
    .write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(f"{base}.prata_vendas")
)
