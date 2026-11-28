# Questionário — mudanças visuais do feed sem alterar a estrutura da PI

**Purpose:** Você precisa decidir quais mudanças extraídas do iFood e da 99Food entram na demonstração, de forma compatível com boas práticas, sem alterar a estrutura da PI. A pesquisa em `docs/research/feed-ui-graphic-language.md` já separa o que a API devolve do que aquelas plataformas mostram. Este questionário puxa a parte que só você sabe: o que “estrutura” proíbe, e quais desses movimentos você aceita.

**From:** Otniel, **To:** Otniel (autor da demonstração, respondendo a si mesmo), **How your answers will be used:** Escopo da próxima passagem visual da página do feed. Uma resposta “não” tira o item da implementação. Uma resposta “sim” autoriza só apresentação: markup, CSS e texto já previsto no glossário. Não autoriza contrato novo, seção nova, nem campo que a API não devolve.

## Context

A demonstração é uma sessão: um consumidor, um distrito, um feed. O feed tem no máximo um destaque e as seções Para você, Seus pratos, Mais pedidos e Cozinhas, cada uma com até cinco itens. Filtros e ordenação recalculam esse mesmo feed. O navegador fala só com o servidor web; o servidor chama `POST /feed`. A nota de pesquisa descreve trilhos, cartões com nome e cozinha, faixa de filtros e uma animação curta, e deixa de fora sacola, checkout, cardápio, taxa em reais, ETA ao vivo, mapa, loja aberta ou fechada, e as marcas, cores e selos do iFood e da 99. A página de hoje já desenha sessão, filtros dentro de um painel fechado, destaque, as quatro seções e um fade de 400 ms. Ela ainda não mostra a cozinha no cartão do restaurante nem o nome da cozinha em todo prato.

## How to answer

Sem prazo externo. Reserve cerca de 20 minutos. Escreva embaixo de cada `>`. Resposta parcial e “não sei” servem: marque o que estiver incerto em vez de pular. Onde a pergunta pede sim ou não, pode acrescentar uma condição curta.

## O limite da estrutura

### O que, para você, é a estrutura da PI que esta passagem não pode alterar?

_Why this matters: sem essa lista, “não alterar a estrutura” pode barrar um CSS novo ou, ao contrário, deixar passar uma seção nova._

>

### A URL da sessão, os nomes dos parâmetros e o `POST /feed` permanecem os únicos controles da página?

_Why this matters: a pesquisa trata filtro, ordenação e cozinha como query da mesma rota, não como tela nova._

>

### Algum arquivo fora de `web/` pode ser editado nesta passagem?

_Why this matters: mudar `api/`, `data/` ou um ADR muda o contrato, não o desenho._

>

## O que trazer do que foi visto

### O cartão de restaurante passa a mostrar a cozinha com `cuisineLabel`, além de nota, minutos, faixa, entrega grátis, vale-refeição e “já pedido”?

_Why this matters: `cuisines` já vem na resposta e a página não desenha. É o paralelo mais direto com o cartão “nome + cozinha” descrito na pesquisa._

>

### Todo prato passa a mostrar o nome da cozinha, mesmo quando não há foto local?

_Why this matters: hoje a cozinha do prato só aparece como imagem para oito nomes._

>

### Os filtros e a ordenação saem do painel fechado e ficam numa faixa sempre visível, com as palavras já usadas no produto?

_Why this matters: a pesquisa copia a ideia da faixa do iFood, não os filtros Super, Turbo, distância ou taxa._

>

### A barra de consumidor e distrito fica fixa no topo, sem mapa e sem segundo endereço?

>

### O destaque continua um único selo com o percentual gravado, acima de Para você, sem contagem regressiva e sem segundo destaque?

>

### A entrada do feed e um deslize curto dos cartões entram, e desligam quando o sistema pede menos movimento?

_Why this matters: a pesquisa não achou duração oficial no iFood nem na 99. A decisão é se a página ganha movimento próprio, curto, ou fica no fade que já existe._

>

### As fotos de cozinha que já estão no projeto continuam, e nenhuma imagem de restaurante ou de prato é inventada?

_Why this matters: a API não manda foto de restaurante nem de prato. A pesquisa veta reutilizar fotos do iFood e da 99._

>

## O que não entra

### Você confirma que sacola, checkout, cardápio, preço de prato, taxa em reais, ETA ao vivo, loja aberta ou fechada, quilômetro e selos de programa ficam de fora?

>

### A paleta, as fontes e os logos do iFood e da 99 ficam de fora, e a página segue os tokens que já estão em `web/app/globals.css`?

_Why this matters: a pesquisa achou cores da 99Pay e o vermelho citado como exemplo do que não hardcodar. Trazer essa cor muda a marca da PI._

>

### Cozinhas continua uma seção de até cinco nomes do `GET /cuisines`, sem Bebidas, Farmácia, Mercado nem paginação?

>

## Como implementar

### A passagem visual pode usar só CSS e o que o React já faz na página, sem biblioteca nova de animação?

_Why this matters: uma dependência nova anima o mesmo feed de cinco cartões e alarga a superfície de manutenção da PI._

>

### Todo número e todo selo na tela precisam ser um campo da resposta, ou a frase fixa de ausência?

>

### O que precisa continuar verdadeiro depois da mudança para você considerá-la correta?

_Why this matters: define a verificação. Exemplos que você pode aceitar ou trocar: as quatro seções na mesma ordem, no máximo cinco itens, os mesmos parâmetros na URL, o navegador sem chamar a API, e o movimento desligado com `prefers-reduced-motion`._

>

## Anything else?

Há algum limite visual ou de implementação que não apareceu acima e que a passagem precisa respeitar?

>
