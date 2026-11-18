# Restaurant recommendation

Language for who orders food, which restaurants can be suggested, and where that suggestion applies. This context exists so a future recommender can be discussed without mixing the platform operator, the person who orders, and the restaurant.

## Language

**Operador**:
The company that owns the delivery platform and commissions the recommender.
_Avoid_: Cliente, plataforma

**Consumidor**:
The person who places orders and receives restaurant recommendations.
_Avoid_: Cliente, usuário, conta

**Restaurante**:
A food establishment that can be recommended. Markets, pharmacies, and pet shops are out of this context.
_Avoid_: Estabelecimento, loja

**Pedido concluído**:
An order that was paid and delivered. It is the only order state that counts as consumption.
_Avoid_: Compra, transação, carrinho, cancelamento

**Item consumido**:
A food item that belonged to a completed order. It points at a dish that restaurant offers.
_Avoid_: Produto, cardápio

**Prato oferecido**:
A dish a restaurant serves. It exists even when a given consumer has never ordered it.
_Avoid_: Cardápio, item do menu, SKU

**Faixa de preço**:
A restaurant's price level: baixa, media, or alta. The amount paid for a consumed item is a separate figure.
_Avoid_: Barato, médio, caro, ticket

**Preferência declarada**:
A taste the consumer stated. It is separate from any taste inferred from completed orders.
_Avoid_: Gosto, perfil, preferência inferida

**Endereço habitual**:
The consumer's usual address.
_Avoid_: Casa, endereço principal, localização

**Local da sessão**:
The place where the consumer is when a recommendation is requested.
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
A shared food-type label used by restaurants, declared preferences, and consumed items.
_Avoid_: Culinária, categoria, tipo de comida

**Nota média**:
A restaurant's average rating as a single number, with no reviewer identity.
_Avoid_: Avaliação, review, estrelas

**Relato**:
A short anonymous opinion about a restaurant. It is not a rating and it has no author.
_Avoid_: Avaliação, review, comentário, depoimento

**Recomendação**:
At most three restaurants offered to a consumer for one session location. Each restaurant delivers to that district.
_Avoid_: Sugestão, ranking, resultado

**Conjunto de ouro**:
The fixed list of recommendation cases used to decide whether a release may go out.
_Avoid_: Benchmark, suite de teste, dataset de avaliação

**Barreira**:
A pass/fail check on one recommendation, decided by code. One failure blocks a release.
_Avoid_: Métrica, score, KPI

**Fundamentação**:
The property that every claim in the wording is supported by the restaurants and relatos returned for that recommendation.
_Avoid_: Groundedness, alucinação, relevância
