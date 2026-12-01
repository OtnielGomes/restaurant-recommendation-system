[English](README.md) · **Português**

# Recomendação de restaurantes

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.139-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic](https://img.shields.io/badge/Pydantic-2-E92063?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![pgvector](https://img.shields.io/badge/pgvector-0.8-6B4FBB)](https://github.com/pgvector/pgvector)
[![Next.js](https://img.shields.io/badge/Next.js-16-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19-149ECA?logo=react&logoColor=white)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.9-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind-4-06B6D4?logo=tailwindcss&logoColor=white)](https://tailwindcss.com/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![OpenAI](https://img.shields.io/badge/OpenAI-API-412991?logo=openai&logoColor=white)](https://platform.openai.com/)

Uma empresa de entrega de comida precisa mostrar, para cada pessoa e no horário em que ela abre o aplicativo, restaurantes que entregam onde ela está e pratos que ela pediria. A recomendação tem de ficar dentro da área de atendimento e não pode enviar dados pessoais a um modelo. Esse limite é a LGPD e a GDPR: coletar menos, manter identificadores fora de prompts e de traces, e deixar o código determinístico decidir o que aparece.

A demo no ar é [recomenda.otnielgomes.tech](https://recomenda.otnielgomes.tech/).

![Formulário da sessão, oferta do turno e o começo do feed](docs/demo/feed-top.png)

![As quatro seções do feed: Para você, Seus pratos, Mais pedidos e Cozinhas](docs/demo/feed-sections.png)

## Solução

Uma sessão é um consumidor, um distrito de São Paulo e um turno tirado do relógio de São Paulo: manhã (05:00–10:59), almoço (11:00–14:59), tarde (15:00–17:59) ou jantar (18:00–04:59). O código monta o feed a partir de colunas armazenadas. O modelo não escolhe restaurante, prato nem ordem.

| Seção | O que mostra |
| --- | --- |
| Destaque | Um desconto armazenado para aquele distrito. A linha do turno atual vence a linha que vale o dia inteiro. |
| Para você | No máximo cinco restaurantes que entregam no distrito da sessão. |
| Seus pratos | Pratos oferecidos ligados a itens que esse consumidor já consumiu. |
| Mais pedidos | Restaurantes pela frequência de pedidos naquele distrito, em qualquer turno. |
| Cozinhas | Cozinhas desse mesmo recorte do catálogo. |

Uma seção vazia fica de fora. As outras mantêm a ordem.

**Para você** ordena pela nota que a pessoa deu a um item consumido, depois pelo quanto ela pede nesse turno, depois por um gosto que ela declarou, depois pela busca e depois pela popularidade do distrito. Um restaurante no distrito da sessão fica à frente de um que só entrega lá. A nota pessoal permanece nessa ordenação. Ela não entra em prompt nem em trace.

Uma frase em português pode estreitar o mesmo feed. O código recusa a frase antes de qualquer chamada ao modelo quando ela contém nome, CPF, e-mail, telefone ou logradouro. Uma frase limpa pode virar um filtro fechado: cozinha, nota mínima, faixa de preço e restaurante já pedido ou novo. O código aceita esse filtro, descarta uma cozinha que não está no catálogo e ordena de novo. A busca é um casamento de palavras, mais uma recuperação vetorial limitada sobre nomes, pratos, cozinhas e ingredientes que já entregam no distrito. Os vetores viajam com a semente. O carregamento não gera de novo os embeddings do catálogo.

> [!NOTE]
> A página pública é uma demonstração. Ela não tem pedidos ao vivo. As pessoas da lista são fictícias. O primeiro HTML já contém o feed, e o navegador fala só com o servidor web. A API não tem endereço público.

## Arquitetura

```mermaid
flowchart LR
  visitante[Visitante] --> web[Next.js]
  web --> api[FastAPI]
  api --> ranking["Ranking em código"]
  ranking --> db[("Postgres e pgvector")]
  api --> recusa["Recusa de texto sensível"]
  recusa --> filtro["Filtro fechado"]
  filtro --> ranking
```

O aplicativo web é um servidor Next.js. Ele é o único chamador da API. A API é FastAPI. Os modelos de pedido e de resposta proíbem campos desconhecidos e omitem nome, CPF, e-mail, telefone e logradouro. O Postgres guarda o catálogo e os fatos de consumo. Os CSVs commitados em [`data/`](data/) — consumidores, restaurantes, pratos, pedidos, preferências e o restante da semente — são carregados nesse banco. O desenvolvimento e a demo leem o Postgres. Eles não relêem os CSVs a cada pedido. O pgvector recupera vizinhos dentro da área de atendimento a partir dos vetores que já vêm na semente. O ranking, a área de atendimento, o tamanho da seção e a recusa de texto sensível são código comum.

As decisões estão em [`docs/adr/`](docs/adr/). Uma publicação só é permitida quando quatro checagens em código passam em todos os casos: área de atendimento, filtro aplicado, entre zero e cinco itens em cada seção, e a frase fixa quando uma cozinha nomeada está fora do catálogo. Essas checagens não chamam um modelo. O registro é [`docs/release-experiments.md`](docs/release-experiments.md).

## Executar

Copie `.env.example` para `.env`. O Compose lê esse arquivo.

```bash
docker compose up --build
```

A API escuta na porta 8000. O aplicativo web escuta na porta 3000. Abrir o aplicativo web basta para ver um feed. Os testes, os geradores da semente e as checagens de publicação não chamam a OpenAI. Uma frase na página é o caminho que pode chamar o modelo de chat, e só depois que a checagem de texto sensível passa.
