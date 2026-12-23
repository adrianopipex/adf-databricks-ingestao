# Ingestão de CSV com Azure Data Factory e Databricks

Um pipeline parametrizado do Azure Data Factory (ADF) copia um CSV de um endereço HTTP para o Data Lake e aciona um job no Databricks. O job grava as camadas Bronze, Prata e Ouro em tabelas Delta. Para ingerir outro CSV, você muda os parâmetros e mantém o pipeline.

Os dados de exemplo são fictícios e vêm com erros propositais, para mostrar a quarentena funcionando.

## Arquitetura

![Arquitetura: a origem HTTP é copiada pelo Data Factory para o ADLS Gen2, e um job do Databricks processa Bronze, Prata e Ouro](docs/arquitetura.png)

```mermaid
flowchart LR
    O[CSV por HTTP] --> C
    subgraph ADF[Azure Data Factory]
        N[Definir nome] --> C[Copiar CSV] --> J[Executar job]
    end
    C --> L[(ADLS Gen2<br/>landing)]
    J -->|entidade e arquivo| B
    subgraph DBX[Azure Databricks]
        B[Bronze] --> P[Prata] --> G[Ouro]
        P --> Q[Quarentena]
    end
    L --> B
    G --> BI[Power BI ou SQL]
```

| Decisão | Motivo |
|---|---|
| Cópia binária para `landing` | O arquivo original fica guardado e permite reprocessar |
| `COPY INTO` na Bronze | Ignora arquivos já carregados: repetir o job não duplica linhas |
| Bronze toda em texto | Um valor mal formatado não derruba a carga; a Prata decide o que fazer com ele |
| Quarentena com motivo | Linha rejeitada continua visível para correção |
| Identidade gerenciada | Nenhuma senha ou token no repositório |

## O que há no repositório

| Pasta | Conteúdo |
|---|---|
| `adf/` | Pipeline, datasets e conexões, no formato da integração Git do ADF |
| `databricks/` | Definição do job (`databricks.yml`) e notebooks |
| `data/` | CSV de exemplo, seu gerador e a conferência dos totais |
| `video/` | Roteiro e código que gera o vídeo |

## Pré-requisitos

- Assinatura Azure com permissão para criar recursos e atribuir papéis (Owner, ou Contributor com User Access Administrator)
- Workspace Azure Databricks com Unity Catalog e serverless habilitados
- [Databricks CLI](https://learn.microsoft.com/azure/databricks/dev-tools/cli/install) autenticada no workspace

O Databricks Free Edition não atende ao passo a passo completo: ele não é um workspace da sua assinatura Azure, e a conexão usada aqui depende disso. Para testar só as camadas, veja [Testar sem Azure](#testar-sem-azure).

Os recursos geram custo. A última etapa mostra como remover tudo.

## Passo a passo

### 1. Criar os recursos no Azure

No mesmo resource group e na mesma região, crie:

1. Uma **Storage Account** com *hierarchical namespace* habilitado e um container chamado `landing`.
2. Um **Data Factory**.
3. Um **Access Connector for Azure Databricks**. Anote o *Resource ID* dele.

### 2. Dar as permissões

| Quem | Papel | Onde |
|---|---|---|
| Identidade do Data Factory | Storage Blob Data Contributor | Storage Account |
| Access Connector | Storage Blob Data Contributor | Storage Account |
| Identidade do Data Factory | Contributor | Workspace Databricks |

O papel Contributor no workspace é amplo e serve para demonstração. Em produção, cadastre a identidade do Data Factory como service principal no Databricks e conceda apenas *Can Manage Run* no job.

### 3. Ligar o Databricks ao Data Lake

1. No Databricks, abra **Catalog** e crie uma credencial do tipo *Azure Managed Identity* com o nome `cred_adls`. Cole o Resource ID do Access Connector.
2. Importe `databricks/src/00_preparar.sql`, troque `SUA_CONTA_STORAGE` e execute. Ele cria a external location e o schema.

Se o seu workspace não tem o catálogo `main`, troque o nome nesse arquivo e em `databricks/databricks.yml`.

### 4. Publicar o job

Troque `SEU_WORKSPACE` em `databricks/databricks.yml` e rode:

```bash
cd databricks
databricks bundle validate
databricks bundle deploy
```

Abra o job em **Jobs & Pipelines** e copie o ID. No modo `development`, o nome aparece com o prefixo `[dev seu_usuario]`.

### 5. Configurar o Data Factory

Troque os marcadores antes de conectar:

| Marcador | Arquivo |
|---|---|
| `SUA_CONTA_STORAGE` | `adf/linkedService/ls_adls.json` e `adf/pipeline/pl_ingestao_csv.json` |
| `SEU_WORKSPACE`, `SUA_ASSINATURA`, `SEU_RG`, `SEU_WORKSPACE_NOME` | `adf/linkedService/ls_databricks.json` |
| `ID_DO_JOB` | `adf/pipeline/pl_ingestao_csv.json` |

Os arquivos preenchidos contêm o ID da sua assinatura e o endereço do seu workspace. **Não os envie para um repositório público:** coloque uma cópia do projeto em um repositório privado e conecte o Data Factory a ele.

No ADF Studio, em **Manage > Git configuration**, conecte o repositório privado e informe `/adf` como *root folder*. O CSV de exemplo continua vindo deste repositório público.

Abra cada conexão e clique em **Test connection**. Na atividade **Executar job Databricks**, confirme que o job está selecionado e que a opção *Serverless* está marcada; se o campo aparecer vazio, escolha o job na lista. Depois clique em **Publish**.

### 6. Executar

No pipeline `pl_ingestao_csv`, clique em **Debug** e confira os parâmetros:

| Parâmetro | Exemplo |
|---|---|
| `url_base` | `https://raw.githubusercontent.com/` |
| `caminho` | `adrianopipex/adf-databricks-ingestao/main/data/vendas.csv` |
| `entidade` | `vendas` |
| `conta_storage` | nome da Storage Account |

O endereço do CSV precisa ser público, porque a conexão HTTP do exemplo não usa autenticação.

### 7. Conferir o resultado

```sql
SELECT count(*) FROM main.ingestao_adf.bronze_vendas;
SELECT count(*) FROM main.ingestao_adf.prata_vendas;
SELECT motivo, count(*) FROM main.ingestao_adf.quarentena_vendas GROUP BY motivo;
SELECT count(*), sum(receita) FROM main.ingestao_adf.ouro_receita_mensal;
```

Na primeira execução, o esperado é:

| Tabela | Linhas |
|---|---:|
| `bronze_vendas` | 512 |
| `quarentena_vendas` | 18 |
| `prata_vendas` | 482 |
| `ouro_receita_mensal` | 15, somando R$ 467.215,20 |

As outras 12 linhas da Bronze são vendas repetidas. Os números vêm de `python data/conferir.py`, que aplica as mesmas regras em pandas.

Executar o pipeline de novo cria um arquivo novo em `landing`, então a Bronze cresce para 1.024 linhas. Prata, quarentena e Ouro continuam com os mesmos totais.

Para consumir no Power BI, use **Obter dados > Azure Databricks** e escolha a tabela `ouro_receita_mensal`. O painel do vídeo é ilustrativo e não vem no repositório.

### 8. Remover os recursos

Rode `databricks bundle destroy` na pasta `databricks`. Apague o schema `ingestao_adf` e a external location no Databricks e, por fim, o resource group no Azure, se ele só tiver os recursos deste projeto.

## Testar sem Azure

O notebook `databricks/src/10_teste_sem_azure.py` roda as três camadas no [Databricks Free Edition](https://www.databricks.com/learn/free-edition), sem Data Factory e sem Data Lake. Ele copia o CSV do repositório para um volume, executa a Bronze duas vezes com o mesmo arquivo e confere os totais da etapa 7.

1. No Databricks, abra **Workspace**, clique em **Create > Git folder** e informe o endereço deste repositório.
2. Abra `databricks/src/10_teste_sem_azure` e clique em **Run all**.

O teste cobre só o Databricks. A cópia feita pelo Data Factory precisa do passo a passo completo.

## Usar com outras origens

- **Outro CSV por HTTP:** mude `url_base`, `caminho` e `entidade`. A Bronze cria a tabela `bronze_<entidade>`.
- **Banco de dados, SFTP ou outro conector:** troque o dataset de origem da atividade de cópia. Se a origem for uma tabela, o destino passa a ser um dataset *DelimitedText* que grava CSV com cabeçalho.
- **Prata e Ouro:** as regras são específicas de `vendas`. Cada entidade nova precisa das suas.

## Gerar o vídeo

Requer Windows e Python 3.11 com `pillow`, `numpy`, `opencv-python` e `pandas`. Os passos de gravação estão em [video/voz/LEIA-ME.md](video/voz/LEIA-ME.md).

## Referências

- [Atividade Databricks Job no ADF](https://learn.microsoft.com/azure/data-factory/transform-data-databricks-job)
- [Conector ADLS Gen2](https://learn.microsoft.com/azure/data-factory/connector-azure-data-lake-storage)
- [COPY INTO](https://learn.microsoft.com/azure/databricks/ingestion/cloud-object-storage/copy-into/)
- [Unity Catalog com identidade gerenciada](https://learn.microsoft.com/azure/databricks/connect/unity-catalog/cloud-storage/azure-managed-identities)
