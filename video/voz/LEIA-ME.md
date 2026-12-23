# Como gravar a sua voz

1. Abra o **Gravador de Som** do Windows.
2. Grave uma cena por vez, lendo os textos abaixo. Errou? Regrave só aquela cena.
3. Salve nesta pasta com o número da cena: `00.m4a`, `01.m4a`, até `08.m4a`. Também funciona com `.wav` e `.mp3`.
4. Para conferir a primeira gravação, rode `python video/montar.py --cena 00` e veja `video/cena_00.mp4`.
5. Com todas prontas, na pasta do projeto, rode `python video/montar.py`. O resultado é `video/video_final.mp4`.

O tempo de cada cena se ajusta à sua fala. O programa corta o silêncio do começo e do fim e iguala o volume.

Mudou alguma frase? Altere também em `video/roteiro.json`, de onde saem as legendas.

Para usar uma tela real do ADF ou do Databricks, salve a imagem em `video/capturas` com o número da cena, como `03.png`. Ela substitui o desenho. Antes, confira se não aparecem e-mail, ID de assinatura ou nome de cliente.

Para mudar a imagem do círculo, veja [video/camera/LEIA-ME.md](../camera/LEIA-ME.md).

## Textos

**00. Introdução**

Oi, eu sou Adriano e trabalho com engenharia de dados. Hoje vou mostrar como pegar um CSV da internet e deixar em uma tabela do Databricks, pronta para consulta.

**01. Abertura**

Quando cada CSV vem de um lugar, é fácil acabar com um pipeline para cada arquivo. Dá para usar um só, com Azure Data Factory e Databricks.

**02. Arquitetura**

O Data Factory copia o arquivo da origem para o Data Lake e depois chama um job no Databricks. Lá, o dado passa pela Bronze, pela Prata e pela Ouro.

**03. Parâmetros**

Para trocar de CSV, eu mudo três parâmetros: o endereço base, o caminho do arquivo e o nome da entidade. O pipeline continua o mesmo. Se a origem for um banco de dados, aí eu troco só a atividade de cópia.

**04. Cópia**

A cópia é binária, então o arquivo chega ao lake igual ao da origem. Se der algum problema depois, eu reprocesso sem precisar pedir o arquivo de novo.

**05. Bronze**

Na Bronze, o COPY INTO carrega tudo como texto e anota de qual arquivo veio cada linha. Se eu rodar o job de novo com o mesmo arquivo, ele não duplica a carga.

**06. Prata**

Na Prata, eu confiro se a data é válida, se quantidade e valor são maiores que zero, e tiro as vendas repetidas. O arquivo de exemplo tem 512 linhas. Dessas, 482 passam e 18 vão para a quarentena, com o motivo anotado. As outras 12 eram repetidas.

**07. Ouro**

Na Ouro, eu somo a receita por mês e canal. Dali, ela já pode ir para o Power BI ou ser consultada com SQL.

**08. Fechamento**

O código, a arquitetura e o passo a passo estão no GitHub. Qual origem você ligaria primeiro nesse pipeline? Me conta nos comentários.
