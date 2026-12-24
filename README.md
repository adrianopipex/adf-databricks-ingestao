# Ingestão de CSV com Azure Data Factory e Databricks

Um pipeline parametrizado do Azure Data Factory (ADF) copia um CSV de um endereço HTTP para o Data Lake e aciona um job no Databricks. O job grava as camadas Bronze, Prata e Ouro em tabelas Delta. Para ingerir outro CSV, você muda os parâmetros e mantém o pipeline.

Os dados de exemplo são fictícios e vêm com erros propositais, para mostrar a quarentena funcionando.

## Índice

- [Arquitetura](#arquitetura)
- [Pré-requisitos](#pré-requisitos)
- [O que há no repositório](#o-que-há-no-repositório)
- [Passo a passo](#passo-a-passo)
- [Testar sem Azure](#testar-sem-azure)
- [Usar com outras origens](#usar-com-outras-origens)
- [Validação e solução de problemas](#validação-e-solução-de-problemas)
- [Referências](#referências)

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

## Pré-requisitos

Antes de começar, confirme que você possui:

- Uma assinatura do Azure com permissão para criar recursos e atribuir papéis.
- Um Azure Data Factory (V2), uma Storage Account com HNS (*hierarchical namespace*) habilitado e um workspace Azure Databricks.
- Unity Catalog habilitado no workspace e permissão para criar credenciais, external locations e schemas.
- Databricks CLI instalada e autenticada no workspace:

  ```bash
  databricks --version
  databricks auth login --host https://SEU_WORKSPACE.azuredatabricks.net
  ```

- Permissão para atribuir papéis na Storage Account e no resource group/workspace usados no laboratório.
- Uma conta Git do Azure Repos ou GitHub para a integração Git do Data Factory, quando essa integração for usada.

Os recursos podem gerar custo, inclusive Data Factory, armazenamento, execução no Databricks e transferência de dados. Confira cotas, região disponível e políticas da organização antes da implantação. Consulte os papéis mínimos necessários no seu ambiente; as atribuições deste laboratório são ampliadas para facilitar a demonstração.

## Passo a passo

### 1. Criar os recursos no Azure

No mesmo resource group e na mesma região criar:

1. Uma **Storage Account** com *hierarchical namespace* habilitado e um container chamado `landing`.
2. Um **Data Factory**.
3. Um **Access Connector for Azure Databricks**. Anote o *Resource ID* dele.

### 2. Dar as permissoes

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

Os arquivos de exemplo usam marcadores e não devem ser publicados com IDs reais, URLs internas ou credenciais. Quando preencher recursos com identificadores do ambiente, prefira o repositório privado da organização ou um mecanismo adequado de gerenciamento de configuração; nunca coloque tokens ou segredos nos arquivos JSON.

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

Os nomes de `entidade`, `catalogo` e `schema` são interpolados em identificadores SQL e devem ser simples e seguros. O código valida os três nomes contra um padrão de caracteres; evite espaços, acentos e caracteres especiais. A pasta de destino no landing é derivada de `entidade`.

Parâmetros efetivos do job:

| Parâmetro | Origem | Uso |
|---|---|---|
| `catalogo` | Padrão do job (`main`) | Catálogo das tabelas |
| `schema` | Padrão do job (`ingestao_adf`) | Schema das tabelas |
| `entidade` | Parâmetro `entidade` do pipeline | Nome da entidade/pasta/tabelas |
| `arquivo` | Caminho `abfss://` construído pelo pipeline | Arquivo específico copiado para o landing |

Se alterar `catalogo` ou `schema`, mantenha-os alinhados em `databricks.yml`, no script `00_preparar.sql` e no recurso criado no Databricks.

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

## Validação e solução de problemas

Antes de publicar no Data Factory, valide os artefatos separadamente:

```bash
# Na pasta databricks/
databricks bundle validate

# Na raiz do projeto
python data/conferir.py
```

Confira também:

- **ADF não encontra o arquivo:** valide `url_base + caminho`, o acesso à origem HTTP e o nome da Storage Account.
- **ADF não consegue escrever no landing:** confirme o papel `Storage Blob Data Contributor` da identidade gerenciada do Data Factory, o container `landing` e o endpoint DFS.
- **ADF não inicia o job:** confirme o recurso Databricks no linked service, a identidade gerenciada, o workspace Resource ID e o `jobId`; revise permissões no workspace e no job.
- **Databricks não lê o landing:** confirme a credencial `cred_adls`, o Resource ID do Access Connector, a external location `landing_adf`, o storage credential e o papel da identidade no Storage Account.
- **Tabela não existe ou está no catálogo/schema errado:** confira `catalogo` e `schema` no job e execute `00_preparar.sql` no mesmo ambiente.
- **Totais diferentes do esperado:** confirme que o arquivo de entrada é o CSV deste repositório, a primeira execução ainda não foi executada anteriormente e o COPY INTO não recebeu arquivos duplicados no mesmo landing.

Os logs da execução do Data Factory e a saída de cada tarefa no Databricks são os pontos de partida para correlacionar falhas de cópia, ativação e transformação.

## Referências

- [Atividade Databricks Job no ADF](https://learn.microsoft.com/azure/data-factory/transform-data-databricks-job)
- [Conector ADLS Gen2](https://learn.microsoft.com/azure/data-factory/connector-azure-data-lake-storage)
- [COPY INTO](https://learn.microsoft.com/azure/databricks/ingestion/cloud-object-storage/copy-into/)
- [Unity Catalog com identidade gerenciada](https://learn.microsoft.com/azure/databricks/connect/unity-catalog/cloud-storage/azure-managed-identities)
