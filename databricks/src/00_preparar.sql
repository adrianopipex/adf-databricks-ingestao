-- Databricks notebook source
-- Rode uma vez, depois de criar a storage credential "cred_adls" (etapa 3 do README).
-- Troque SUA_CONTA_STORAGE e, se preciso, o catálogo main no CREATE SCHEMA abaixo.
-- Esta external location permite ao job ler o landing entregue pelo Data Factory.

CREATE EXTERNAL LOCATION IF NOT EXISTS `landing_adf`
URL 'abfss://landing@SUA_CONTA_STORAGE.dfs.core.windows.net/'
WITH (STORAGE CREDENTIAL `cred_adls`)
COMMENT 'Arquivos entregues pelo Azure Data Factory';

-- COMMAND ----------

-- Ajuste o catálogo também em databricks.yml e nos parâmetros do job, se não usar main.
CREATE SCHEMA IF NOT EXISTS main.ingestao_adf;
