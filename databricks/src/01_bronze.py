# Databricks notebook source
# Bronze: recebe o CSV e mantém os valores textuais originais.
# Esta camada serve como área de aterrissagem lógica para entidades distintas;
# a conversão de tipos e as regras de qualidade pertencem à Prata.
import re

# Widgets permitem executar o notebook tanto por um job quanto manualmente.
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

# Em uma primeira carga, a tabela precisa existir antes do COPY INTO.
# Em cargas seguintes, IF NOT EXISTS evita recriar ou apagar a tabela.
spark.sql(f"CREATE TABLE IF NOT EXISTS {tabela}")

# O COPY INTO guarda quais arquivos já leu: repetir o job com o mesmo arquivo não duplica linhas.
# Os metadados auxiliam auditoria e permitem que a Prata selecione a carga mais recente.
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
