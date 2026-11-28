# Restaurant recommendation

Language for who orders food, what a session shows, and where that showing applies. This context exists so a future recommender can be discussed without mixing the platform operator, the person who orders, and the restaurant.

## Language

**Operador**:
The company that owns the delivery platform and commissions the recommender.
_Avoid_: Cliente, plataforma

**Consumidor**:
The person who places orders and for whom a session is opened.
_Avoid_: Cliente, usuário, conta

**Visitante**:
The person using the demo page, who picks which consumidor's feed to see. A visitante is not a consumidor and has no orders.
_Avoid_: Cliente, usuário

**Demonstração**:
The public page a visitante uses to open one session for a chosen consumidor and district and see that feed. It has no live orders.
_Avoid_: Produção, marketplace, app

**Restaurante**:
A food establishment that can be recommended. Markets, pharmacies, and pet shops are out of this context.
_Avoid_: Estabelecimento, loja

**Pedido concluído**:
An order that was paid and delivered. It is the only order state that counts as consumption.
_Avoid_: Compra, transação, carrinho, cancelamento

**Item consumido**:
A food item that belonged to a completed order. It points at a dish that restaurant offers.
_Avoid_: Produto, cardápio

**Fato de consumo**:
The record of one item consumido. Popularidade and restaurante já pedido are counts of these records. A restaurant or an offered dish with no item consumido has no fato de consumo and still belongs in the catalog.
_Avoid_: Tabela única, snapshot, cubo

**Prato oferecido**:
A dish a restaurant serves. It exists even when a given consumer has never ordered it.
_Avoid_: Cardápio, item do menu, SKU

**Faixa de preço**:
A restaurant's price level: baixa, média, or alta. The amount paid for a consumed item is a separate figure.
_Avoid_: Barato, médio, caro, ticket

**Preferência declarada**:
A taste the consumer stated. It is separate from any taste inferred from completed orders.
_Avoid_: Gosto, perfil, preferência inferida

**Endereço habitual**:
The consumer's usual address.
_Avoid_: Casa, endereço principal, localização

**Local da sessão**:
The district of a session. It may differ from the consumer's habitual address.
_Avoid_: Região, localização atual, GPS

**Restaurante novo para o consumidor**:
A restaurant with no completed order from that consumer.
_Avoid_: Restaurante novo, restaurante recente

**Restaurante já pedido**:
A restaurant with at least one completed order from that consumer.
_Avoid_: Restaurante antigo, restaurante conhecido

**Distrito**:
An official district of the city of São Paulo, from the 96 defined by Municipal Law 11.220/1992. It is the place unit for addresses, sessions, deliveries, and service areas.
_Avoid_: Bairro, região, zona

**Distrito de entrega**:
The district where a completed order was delivered.
_Avoid_: Bairro de entrega, região do pedido, destino

**Área de atendimento**:
The contiguous set of districts a restaurant delivers to.
_Avoid_: Raio, perímetro, área de entrega, bairro

**Cozinha**:
A shared food-type label used by restaurants, declared preferences, and consumed items. The closed set is the labels the catalog stores.
_Avoid_: Culinária, categoria, tipo de comida

**Nota média**:
A restaurant's average rating as a single number, with no reviewer identity.
_Avoid_: Avaliação, review, estrelas

**Nota do consumidor**:
The score a consumer gave to one consumed item, an integer from 1 to 5. It is not the restaurant's average rating.
_Avoid_: Avaliação, review, nota média

**Relato**:
A short anonymous opinion about one restaurant, with no author and no rating. The same words about another restaurant are another relato.
_Avoid_: Avaliação, review, comentário, depoimento

**Feed**:
The sequence of sections a session shows, in this order: Para você, Seus pratos, Mais pedidos, Cozinhas. An empty section is left out. A matching destaque is shown above Para você.
_Avoid_: Lista, home, timeline

**Para você**:
The feed section of at most five restaurants for one session. Each restaurant delivers to the session district, and the section has fundamentação. A destaque sits above this section.
_Avoid_: Recomendação, sugestão, ranking, resultado, destaque

**Seus pratos**:
The section of offered dishes tied to items that consumer has consumed.
_Avoid_: Cardápio, favoritos

**Mais pedidos**:
The section of restaurants ordered by popularity in the session district.
_Avoid_: Em alta, trending

**Cozinhas**:
The section of cuisines for that consumer.
_Avoid_: Categorias, ícones

**Seção**:
A named part of a feed. Its items are all restaurants, all offered dishes, or all cuisines. It shows at most five of them.
_Avoid_: Carrossel, bloco, widget

**Sessão**:
One moment when a consumer looks for food in one district. It has a turno, and a search, a frase, a cuisine choice, and filters apply inside it.
_Avoid_: Visita, request

**Turno**:
The part of the day of a session, taken from the clock in São Paulo. Manhã is 05:00–10:59, almoço is 11:00–14:59, tarde is 15:00–17:59, and jantar is 18:00–04:59.
_Avoid_: Horário, período

**Busca**:
The keyword a consumer types in a session.
_Avoid_: Pesquisa, query

**Frase**:
The Portuguese text of a session that becomes a filter once sensitive text has been refused. It belongs to the session, not to the visitante.
_Avoid_: Visitor sentence, query, prompt

**Proximidade**:
The closeness of a restaurant to a session. A restaurant in the session district is closer than one in another district, and both must deliver there.
_Avoid_: Raio, quilômetro, GPS

**Popularidade**:
How much a restaurant or a dish is ordered in a district, across every turno. For a restaurant, the count of completed orders delivered there. For a dish, the count of consumed items of that dish in those orders.
_Avoid_: Tendência, hype

**Busca registrada**:
A keyword a consumer typed in one district, stored with the turno of that session. The latest twenty in that district are kept.
_Avoid_: Log, histórico de pesquisa

**Ingrediente**:
A component listed on an offered dish. A search matches it only when the dish lists it.
_Avoid_: Componente, tag

**Tempo de entrega**:
The delivery duration of a restaurant, in minutes, the same for every district in its service area.
_Avoid_: ETA, prazo

**Entrega grátis**:
Whether a restaurant delivers at no charge in every district of its service area.
_Avoid_: Frete

**Vale-refeição**:
Whether a restaurant accepts a meal voucher.
_Avoid_: VR, ticket

**Destaque**:
One offer shown above Para você when a stored row matches the session. The row names a restaurant, the districts where it applies, a discount from 1 to 100 percent, and an optional turno. A row for the session turno beats a row that applies all day.
_Avoid_: Banner, cupom

**Filtro**:
An optional restriction that recalculates the same feed: cuisine, minimum rating, price band, already ordered or new only, free delivery, a maximum delivery time, or meal voucher. It also hides a destaque whose restaurant fails it.
_Avoid_: Faceta

**Ordenação**:
A request to reorder restaurant sections by average rating or by delivery time. Dish sections follow their restaurant. Without one, each section keeps its own order and proximity breaks ties.
_Avoid_: Sort, ranking

**Semente**:
The catalog, its consumption, and the vectors of its names, dishes, cuisines, and ingredients, committed together. A load installs one seed by replacing what the demonstração serves, and the demonstração keeps the previous seed until that load finishes.
_Avoid_: Dump, backup, snapshot

**Conjunto de ouro**:
The fixed list of recommendation cases used to decide whether a release may go out.
_Avoid_: Benchmark, suite de teste, dataset de avaliação

**Barreira**:
A pass/fail check on one recommendation, decided by code. One failure blocks a release.
_Avoid_: Métrica, score, KPI

**Fundamentação**:
The property that every value the demonstração shows is a stored column for that session, or the fixed sentence that a named cuisine is outside the closed list.
_Avoid_: Groundedness, alucinação, relevância
