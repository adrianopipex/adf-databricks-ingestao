# Databricks notebook source
# Bronze: carrega o CSV sem alterar valores. Serve para qualquer entidade.
import re

for nome, padrao in {"catalogo": "main", "schema": "ingestao_adf", "entidade": "vendas", "arquivo": ""}.items():
    dbutils.widgets.text(nome, padrao)

catalogo, schema, entidade, arquivo = (
    dbutils.widgets.get(p) for p in ("catalogo", "schema", "entidade", "arquivo")
)

# Estes valores entram no texto do SQL, então são validados antes.
for valor in (catalogo, schema, entidade):
    if not re.fullmatch(r"\w+", valor):
        raise ValueError(f"Nome inválido: {valor!r}")
if not re.fullmatch(r"(abfss://|/Volumes/)[\w.@/-]+\.csv", arquivo):
    raise ValueError(f"Caminho de arquivo inválido: {arquivo!r}")

tabela = f"{catalogo}.{schema}.bronze_{entidade}"

# COMMAND ----------

spark.sql(f"CREATE TABLE IF NOT EXISTS {tabela}")

# O COPY INTO guarda quais arquivos já leu: repetir o job com o mesmo arquivo não duplica linhas.
resultado = spark.sql(f"""
    COPY INTO {tabela}
    FROM (
        SELECT *, _metadata.file_path AS _arquivo, current_timestamp() AS _ingerido_em
        FROM '{arquivo}'
    )
    FILEFORMAT = CSV
    FORMAT_OPTIONS ('header' = 'true', 'inferSchema' = 'false')
    COPY_OPTIONS ('mergeSchema' = 'true')
""")
display(resultado)
