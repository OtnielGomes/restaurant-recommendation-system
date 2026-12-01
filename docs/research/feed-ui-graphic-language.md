# Graphic language for the session feed

Research note for a later visual pass on the demonstração. It maps this API's feed onto layout and motion patterns that first-party iFood and 99Food pages actually document. It does not authorize copying their brands.

Technical body in English. Accessed web pages on 2026-11-27.

Issue #55 is the spec for the demonstração. This note is the research that preceded it. Two display choices in that spec are newer than the gaps below:

- Para você, Seus pratos, Mais pedidos, and Cozinhas each title is a filled field in molho `#9f1d1d` with paper text `#fff7f4`. The field hugs the words. It is the same kind of marked field as Entrega grátis, and it is not that leaf green or the voucher bronze.
- The destaque, when present, is one filled band of `#cc3333` with paper text `#fff7f4`, lighter than the molho used on the section titles and still a red. The name stays in Literata and larger than the stamp. The stamp stays "{n}% de desconto", tabular figures, and a transparent fill. Its border and text are paper, so they stay visible on the band. The band still has no image.

No new ADR. The destaque fill is a lighter red beside the existing molho, and either can be reversed without changing the feed.

---

## 1. Resumo executivo

A página pode ficar mais gráfica sem virar um app de entrega. O contrato já é um feed curto: no máximo um destaque e quatro seções de até cinco itens, recalculadas pelos filtros que a API aceita. O que falta na interface atual é peso visual em cima desses campos — cozinhas do restaurante, nota, minutos, faixa de preço, entrega grátis, vale-refeição e “já pedido” — e uma faixa de filtros sempre visível, no lugar de um painel fechado.

Inspiração útil, já vista em fonte primária: trilho horizontal de categorias (99Food e os guias do iFood), cartão com nome + cozinha (home do iFood e listagem da 99Food), linha de filtros que se arrasta para o lado (guias do iFood) e um único banner de oferta acima da lista. Animação compatível com cinco cartões: entrada curta do feed e deslize do trilho, desligados quando o sistema pede menos movimento.

Não entram sacola, checkout, cardápio, taxa em dinheiro, ETA ao vivo, quilômetro, loja aberta/fechada, selo Super, Turbo, Hits ou cupom que a linha de destaque não guarde. Não copiar o vermelho, o amarelo, as fontes nem os logos dessas marcas.

---

## 2. What this API actually gives the UI

A session is one consumer in one district at one moment. The turno comes from the São Paulo clock. The session returns one feed: an ordered sequence of sections. Search, a cuisine choice, a frase, and filters recalculate that same feed. Code ranks every section. The model does not choose or order what appears, and the demonstração does not render a generated paragraph ([`docs/adr/0003-session-delivers-a-feed.md`](../adr/0003-session-delivers-a-feed.md), [`docs/adr/0023-demonstracao-has-no-generated-paragraph.md`](../adr/0023-demonstracao-has-no-generated-paragraph.md), [GLOSSARY.md](../../GLOSSARY.md)).

`POST /feed` accepts `consumer_id`, `session_district_id`, optional `keyword`, `cuisine`, `minimum_rating`, `price_band` (`baixa` | `media` | `alta`), `already_ordered`, `free_delivery`, `maximum_delivery_minutes`, `meal_voucher`, `sort` (`rating` | `delivery_time`), and `frase` ([`api/main.py`](../../api/main.py) `SessionFeedRequest`). A sensitive frase returns HTTP 400 with the detail `Pedido recusado.` An unknown consumer or district returns HTTP 404 ([`api/main.py`](../../api/main.py) `create_session_feed`).

The response is `destaque`, `sections`, and `absence_sentence` ([`api/main.py`](../../api/main.py) `SessionFeedOut`).

| Piece | Fields the UI may draw | Rule |
| --- | --- | --- |
| Destaque | `restaurant_name`, `discount_percent` (integer) | At most one stored row, above Para você. A turno-specific row beats an all-day row. A filter that the restaurant fails hides it, and no other row replaces it. If nothing matches, the field is null ([`docs/adr/0010-destaque-is-a-stored-row.md`](../adr/0010-destaque-is-a-stored-row.md), [`api/recommendation/feed.py`](../../api/recommendation/feed.py) `_select_destaque` path in `session_feed`). |
| Para você | Restaurant items | Restaurants that deliver to the session district. At most five ([`docs/adr/0006-feed-has-four-sections.md`](../adr/0006-feed-has-four-sections.md), [`docs/adr/0011-each-section-shows-at-most-five.md`](../adr/0011-each-section-shows-at-most-five.md)). |
| Seus pratos | Dish items | Offered dishes tied to what that consumer has consumed, unless a search widens the pool. At most five. |
| Mais pedidos | Restaurant items | Popularity in the session district, then proximity, then restaurant id. At most five ([`docs/adr/0016-default-section-order.md`](../adr/0016-default-section-order.md)). |
| Cozinhas | Cuisine name only | At most five. Its own order; sort does not reorder it ([`docs/adr/0015-filters-restrict-and-sort-reorders.md`](../adr/0015-filters-restrict-and-sort-reorders.md)). |

Section order is Para você, Seus pratos, Mais pedidos, Cozinhas. A section with nothing to show is omitted; the rest keep that order ([`docs/adr/0006-feed-has-four-sections.md`](../adr/0006-feed-has-four-sections.md), [`api/recommendation/feed.py`](../../api/recommendation/feed.py) `sections=tuple(... if items)`). `SECTION_LIMIT` is 5 ([`api/recommendation/feed.py`](../../api/recommendation/feed.py)).

A restaurant item carries `restaurant_id`, `name`, `price_band`, `rating`, `delivery_minutes`, `cuisines`, `free_delivery`, `meal_voucher`, `already_ordered` ([`api/main.py`](../../api/main.py) `RestaurantItemOut`). A dish item carries `dish_id`, `name`, `restaurant_name`, `cuisine`. A cuisine item carries `name` only. Delivery minutes, free delivery, and meal voucher are one stored value for the whole service area, not a live estimate per district ([`docs/adr/0007-operational-facts-are-columns.md`](../adr/0007-operational-facts-are-columns.md)). Proximity is “same district or not”; the dataset has no coordinates ([`docs/adr/0004-proximity-is-the-district.md`](../adr/0004-proximity-is-the-district.md)).

Filters remove restaurants that fail them. A dish or a cuisine stays only when one of its restaurants stays. Sort by average rating or delivery time reorders restaurant sections; dish sections follow their restaurant ([`docs/adr/0015-filters-restrict-and-sort-reorders.md`](../adr/0015-filters-restrict-and-sort-reorders.md)). `absence_sentence` is the fixed string `Essa cozinha não está nos dados.` when a named cuisine is outside the closed list ([`api/recommendation/feed.py`](../../api/recommendation/feed.py) `ABSENCE_SENTENCE`).

Catalog endpoints the page already uses: `GET /consumers` (`consumer_id`, `fictional_name`, `session_district_id`), `GET /districts`, `GET /cuisines` ([`api/main.py`](../../api/main.py)).

### Absent from the feed contract

Do not design these. They are not on `SessionFeedOut` or `RestaurantItemOut`:

- Cart, bag, checkout, payment, menu prices, or a dish price.
- A delivery fee amount. Free delivery is a boolean.
- A live ETA, courier, map, or open/closed flag. `delivery_minutes` is a stored column ([`docs/adr/0007-operational-facts-are-columns.md`](../adr/0007-operational-facts-are-columns.md)).
- Kilometers, GPS, or street ([`docs/adr/0004-proximity-is-the-district.md`](../adr/0004-proximity-is-the-district.md)).
- Restaurant or dish photography. No image field exists on the feed models ([`api/main.py`](../../api/main.py)).
- A numeric popularity, a consumer note, or a ranking explanation. Those keys order the list in code and are not returned ([`docs/adr/0016-default-section-order.md`](../adr/0016-default-section-order.md), [`api/recommendation/feed.py`](../../api/recommendation/feed.py)).
- Turno. The clock affects ranking and which destaque wins, and the response does not include the turno name.
- Relatos and generated wording. They belong to `POST /recommendations`, which ADR 0023 leaves outside this page ([`docs/adr/0023-demonstracao-has-no-generated-paragraph.md`](../adr/0023-demonstracao-has-no-generated-paragraph.md), [`api/main.py`](../../api/main.py) `RecommendationOut`).

```mermaid
flowchart TB
  url["URL session: consumer, district, filters"]
  banner["Destaque: one name and a percent, or nothing"]
  chips["Active filters and sort"]
  py["Para você: up to 5 restaurants"]
  dishes["Seus pratos: up to 5 dishes"]
  pop["Mais pedidos: up to 5 restaurants"]
  kitchens["Cozinhas: up to 5 cuisine names"]
  url --> chips
  chips --> banner
  banner --> py --> dishes --> pop --> kitchens
```

Empty sections are dropped. The arrows are the default order, not a claim that every session shows all four ([`docs/adr/0006-feed-has-four-sections.md`](../adr/0006-feed-has-four-sections.md)).

---

## 3. Current web UI vs that contract

The page is a Server Component. The browser talks only to the web server; the server calls the API with `API_URL` ([`docs/adr/0019-only-the-web-server-calls-the-api.md`](../adr/0019-only-the-web-server-calls-the-api.md), [`web/app/page.tsx`](../../web/app/page.tsx) `loadFeed`). Session and filters live in the URL under the API's field names. The canonical URL has no parameters ([`web/app/layout.tsx`](../../web/app/layout.tsx)).

What the page already expresses:

- Session as “whose feed” plus district, with the line `Entrega em {district}` ([`web/app/page.tsx`](../../web/app/page.tsx), [`web/app/feed-form.tsx`](../../web/app/feed-form.tsx)).
- Frase as the primary sentence, keyword search inside Filtros, and the filter set from ADR 0015, including sort ([`web/app/feed-form.tsx`](../../web/app/feed-form.tsx)).
- Removable chips for filters that are already on ([`web/app/page.tsx`](../../web/app/page.tsx) `chipsFor`).
- Destaque as a name plus `{percent}% de desconto` ([`web/app/page.tsx`](../../web/app/page.tsx)).
- The four section titles, in API order, each as a horizontal rail. On a wide screen, restaurant rails stack and Cozinhas becomes a five-column grid ([`web/app/globals.css`](../../web/app/globals.css) `.rail`).
- Restaurant cards show rating, minutes, price band, free delivery, meal voucher, and `Você já pediu aqui` ([`web/app/page.tsx`](../../web/app/page.tsx) `FeedCard`).
- Cuisine tiles use a local photo for eight names and a plain circle otherwise; choosing one toggles the `cuisine` query ([`web/app/page.tsx`](../../web/app/page.tsx) `CUISINE_ART`).
- Empty feed copy plus `Limpar os filtros`. The absence sentence and `Pedido recusado.` are rendered as text.
- One 400ms opacity fade on `#feed`, removed under `prefers-reduced-motion: reduce` ([`web/app/globals.css`](../../web/app/globals.css)).

Gaps, limited to data the feed already returns:

- `cuisines` is on every restaurant item and is not in the page's `RestaurantItem` type, so the card never shows the food type ([`api/main.py`](../../api/main.py) `RestaurantItemOut`, [`web/app/page.tsx`](../../web/app/page.tsx)).
- A dish's `cuisine` is only a 40px photo for those eight names. The label text is not drawn, even though `cuisineLabel` exists ([`web/app/cuisine-labels.ts`](../../web/app/cuisine-labels.ts)).
- Filters sit inside a closed `<details>` until a chip exists. The seven restrictions and the sort are not a visible row of choices ([`web/app/feed-form.tsx`](../../web/app/feed-form.tsx)).
- The session bar is not sticky ([`web/app/globals.css`](../../web/app/globals.css) `.session-bar`).
- Restaurant cards are type-only blocks. The API has no photo to put there; the graphic gap is the missing cuisine line and the flat treatment of rating, minutes, and flags, not a missing image URL.
- Motion is a single fade of the whole feed. Rails scroll, and they do not animate.

The page correctly does not invent a bag, a fee, or a paragraph.

---

## 4. iFood public graphic language

Two surfaces were read. They describe different things and should stay separate.

### 4.1 Consumer website text

[https://www.ifood.com.br/?from=site-home](https://www.ifood.com.br/?from=site-home) (WebFetch, 2026-11-27) exposes:

- A top headline and two category labels, Bebidas and Farmácia.
- A section titled “Os melhores restaurantes”.
- Cards whose text is a restaurant name, a cuisine label (examples visible in that extraction: Lanches, Frutos Do Mar, Chinesa), and one short service-quality sentence.

A browser load of the same URL returned HTTP 403 (`Um momento…`). Photo, star rating, minutes, and a delivery fee were not in the extracted text and were not confirmed in the DOM. Treat those as unverified for the website.

### 4.2 What the company writes about the app

These are first-party institutional guides, not a screenshot of the app and not a CSS spec.

Home and list structure ([Restaurantes perto de mim](https://institucional.ifood.com.br/restaurantes/restaurantes-proximos-a-mim/), dated 03/11/2026 on the page):

- The delivery address decides which restaurants appear. The guide says to check the address before ordering.
- After Restaurantes, the first row is filters. The reader drags that row sideways to reach “Super Restaurantes”.
- The restaurant category shows promotions and a way to choose the type of food.
- A list of stores follows. A red circle with a white star marks Super restaurants, beside the name.
- Choosing the star rating opens a review window: average, count, opinions, and the store's replies.
- Filters named on that page: entrega grátis, vale-refeição, “Mais perto”, Super, and avaliações.
- The app shows whether a store is open or closed, and an estimated delivery time that the guide says is not the same thing as being nearby.
- If the list is empty, the guide tells the reader to check the address and the time of day.

Search and category rail ([sushi perto de mim](https://institucional.ifood.com.br/clientes/sushi-perto-de-mim/), dated 19/10/2026 on the page):

- Busca sits at the bottom of the app. A typed word returns restaurants.
- On the restaurant screen, food-type icons sit at the top (the guide's example is Japonesa) and the reader slides that row sideways.
- A top filter row includes Ordenar. Sort options named there: preço, avaliação, tempo de entrega, taxa de entrega, and distância.
- Other filter labels named there: Super Restaurantes, Vale-refeição, Abertos agora, Entrega grátis, Turbo, Promoção, Preço.
- The guide says a Clube discount can appear in purple under the restaurant name. That is a membership product, not a stored percent on our destaque.

A Gourmet guide ([iFood Gourmet](https://institucional.ifood.com.br/clientes/ifood-gourmet/), dated 27/01/2026 on the page) repeats the same skeleton: an icon on the home screen, a section you scroll to, a horizontal row of people you drag sideways, a section titled “Os melhores restaurantes”, and filters Ordenar, Turbo, Entrega Grátis, and Super Restaurantes. It also names a 20-minute Turbo promise and a price sort. Those are iFood products. This API has neither.

### 4.3 Color, type, photography, motion

The engineering post on the iFood Design System says visual values live in design tokens (`--ifdl-color-brand-primary-default`, spacing, type, shadow) and shows `#ea1d2c` only inside an example of what not to hardcode, with the comment that it is “iFood's red today, maybe not tomorrow” ([IFDS](https://tech.ifood.com.br/front-end/ifds-por-dentro-dos-padroes-de-engenharia-e-arquitetura-de-componentes-do-ifood-design-system/), 2026-11-27). It names a body font token and does not publish the font family. It does not describe the home feed.

The photography article says category images should look alike (light, scale, angle), that a photo may carry a small brand mark, and that the same dish was shot at 0°, 45°, and 90° so the picture stays recognizable. A red accent inside the photo was dropped when it hurt recognition ([direção de arte fotográfica](https://institucional.ifood.com.br/inovacao/direcao-de-arte-fotografica/), dated 29/04/2024 on the page). That is an argument for consistent food stills, not a license to reuse their pictures.

Motion that is actually described is horizontal dragging of the filter row and of category or curator rails. No keyframe, duration, or easing was published on the pages above.

---

## 5. 99Food / 99 public graphic language

Official consumer directory used here: [https://99app.com/99food/](https://99app.com/99food/) and city/category URLs under it. The press page lists 99Food as “Delivery de comida com a qualidade 99” ([99 Imprensa](https://99app.com/imprensa/), 2026-11-27). [https://www.didi-food.com/pt-BR/food/](https://www.didi-food.com/pt-BR/food/) is a download pitch (variety, a simple order flow, fast delivery). It does not show a feed. [https://food.99app.com/pt-BR/store/about-us](https://food.99app.com/pt-BR/store/about-us) is a short “open the app” paragraph plus an address. [https://99food.com/pt-BR/](https://99food.com/pt-BR/) is a merchant signup, not the consumer home.

### 5.1 City and category pages

Browser snapshot of [Lanches em São Paulo](https://99app.com/99food/sao-paulo/categoria/lanches/) on 2026-11-27:

- A header with a control whose accessible name is “Lupa busca na 99”, a link back to `/99food/`, and a menu. Breadcrumbs: Home, 99Food, city, Categoría, Lanches.
- A hero with a food image, an `h1` of the category and city, and a “Peça já” link out to `didi-food.com`.
- A heading for restaurant categories and a line that the list covers delivery or pickup.
- A horizontal category rail. Each item is a link whose accessible name repeats the cuisine (Açaí, Árabe, Bebidas, Brasileira, and further labels on that page). Side controls sit on the rail. Computed style: the link row is a flex child translated on the X axis, inside a parent with `overflow-x: hidden`. No CSS `animation-name` was set on the page. Scroll-snap was `none`.
- A heading for the category, then restaurant links. Each accessible name is the cuisine label plus the restaurant name, twice (image alt and text). The first page showed 20 links and a pagination list (`01`…`04`, “Próxima página”).
- Rating, minutes, and a fee were not in that accessible text. If they exist, they are inside the bitmap only. That was not verified.

[Rio de Janeiro](https://99app.com/99food/rio-de-janeiro/) (WebFetch, 2026-11-27) has the same outline: a category heading, then “Os melhores restaurantes”, with cuisine labels and, where the extraction kept them, restaurant names such as under Lanches.

A store URL on the same host (snapshot 2026-11-27, [Dogão Do Renzo - Guarulhos](https://99app.com/99food/sao-paulo/dogao-do-renzo-guarulhos/5764608346716639001/)) is a different page: hero image, name, “Peça já”, a descriptive paragraph, and a Menu of item groups with photos. That page is a catalog. This API does not return one.

### 5.2 Color and type

[99 Imprensa](https://99app.com/imprensa/) publishes hex values under the 99Pay identity guide, not as a 99Food product UI: Amarelo 99 `#FFDD00`, Magenta `#DF4F91`, Preto `#121212`, Offwhite `#F8F5EC`, and white. It says the 99 app icon brings in yellow as the main color, and that 99Pay body type is DiDi Sans, with Arial as a fallback. The same page tells partners how to place the logo. Those assets stay on that page.

No 99Food motion spec was found beyond the transformed category rail above. The store page also had no CSS animation names; color transitions were present.

---

## 6. Mapping

Patterns below are structural. Names in quotes are labels on the cited page, not copy to reuse.

| API concept | Pattern inspired by a cited page | Motion that fits at most five cards | Do not add |
| --- | --- | --- | --- |
| Session: consumer + district ([ADR 0003](../adr/0003-session-delivers-a-feed.md)) | Address pinned to the top of the iFood home guide. Keep the existing two selects and the `Entrega em` line. A sticky bar is layout only. | None, or a 150–200ms background fade when the district changes. Honor `prefers-reduced-motion`. | GPS, a map, “perto de mim”, street, or a second address. Proximity is the district ([ADR 0004](../adr/0004-proximity-is-the-district.md)). |
| Frase and keyword ([ADR 0003](../adr/0003-session-delivers-a-feed.md), [ADR 0009](../adr/0009-search-is-a-weak-local-signal.md)) | iFood's Busca and 99's header search icon. Keep one sentence field and one keyword field. | Focus ring only. | A bottom tab bar, search history UI, or suggestions the API does not return. |
| The seven filters and two sorts ([ADR 0015](../adr/0015-filters-restrict-and-sort-reorders.md)) | iFood's sideways filter row: entrega grátis, vale-refeição, avaliação, tempo de entrega. Draw the choices as a wrapping or scrolling chip row, using this product's words (`Entrega grátis`, `vale-refeição`, `nota média`, `tempo de entrega`, faixa, histórico, cozinha). Active chips stay links that drop one query param. | Chip row may scroll. Do not auto-advance it. | Super, Turbo, Hits, Clube, “Abertos agora”, promoção, distância, taxa de entrega, price sort. Sort may only be `rating` or `delivery_time`. |
| Destaque ([ADR 0010](../adr/0010-destaque-is-a-stored-row.md)) | A single offer band above the first restaurant section, analogous to iFood's discount line under a name, but only the stored percent. | A short stamp scale-in (under 200ms) or none. | Coupon codes, countdown, “Peça já”, a second destaque, or a percent the row does not contain. |
| Para você and Mais pedidos | iFood home cards (name + cuisine) and the 99 listing (cuisine label + name). Draw name, `cuisines` via `cuisineLabel`, rating, `delivery_minutes` as minutes, price band in words, free-delivery and voucher lines, and the already-ordered line. Up to five. | Staggered fade/translate of the five cards, 40–60ms apart, disabled under reduced motion. The rail already scroll-snaps ([`globals.css`](../../web/app/globals.css)). | Restaurant photos, fees, star widgets fed by review counts, open/closed, Super badges, or a “quality champion” sentence. |
| Seus pratos | Same card anatomy, dish-first: dish name, restaurant name, cuisine label. The eight local stills may sit beside the label; they are cuisine art, not a photo of that dish. | Same stagger, capped at five. | Menu groups, item prices, or the paragraph a 99 store page shows. |
| Cozinhas | 99's category rail and iFood's top food-type icons: round image, label underneath, selected state. The page already links a cuisine into the session. Show the label for every name, including those without a still. | Native horizontal scroll. A transform carousel is unnecessary at five items. 99's rail is a translated flex row; copying that mechanism adds JS for a list this short. | Categories outside `GET /cuisines`. Do not add Bebidas, Farmácia, or Mercado. The glossary keeps markets and pharmacies out of this context ([GLOSSARY.md](../../GLOSSARY.md) Restaurante). |
| Empty feed and absence sentence | iFood's guide says an empty list should send the reader back to address and time. Here the coded actions are `Limpar os filtros` and the fixed absence sentence. | No illustration loop. | “Área não atendida”, a prompt to change city, or a generated explanation. |
| Section order | Four titled bands, never one mixed carousel ([ADR 0006](../adr/0006-feed-has-four-sections.md)). 99 paginates a long list; this feed must not. | The existing `.feed-in` opacity is enough for the whole stack. | Infinite scroll, page numbers, or a sixth card. The API and the page both stop at five ([`feed.py`](../../api/recommendation/feed.py), [`page.tsx`](../../web/app/page.tsx) `SECTION_LIMIT`). |

Cuisine stills already in `/public` via `CUISINE_ART` are project assets. Do not replace them with iFood or 99 photography.

---

## 7. Implementation constraints for a later pass

- The web server remains the only API client. New controls must submit or link to `/` with the API's query names so the server can `POST /feed`. Do not call the API from the browser ([ADR 0019](../adr/0019-only-the-web-server-calls-the-api.md)).
- Ranking, filter membership, the five-item cap, and which destaque wins stay in the API. The page may slice to five as it does now; it must not reorder cards to imitate a marketplace.
- Every visible number or flag must be a field on that response, or the fixed absence sentence. ADR 0023 forbids a generated paragraph on this page.
- `prefers-reduced-motion: reduce` already turns off `.feed-in`. Any new animation uses the same query and stays under a short ease-out. No autoplay, no parallax, no looping stamp.
- Do not reproduce iFood or 99 logos, the smile mark, app icons, DiDi Sans, the token names `--ifdl-*`, the hex values those pages publish, or program names (Super, Turbo, Hits, Clube, “Peça já”). The IFDS post itself treats the brand red as a token that can change, and as a value engineers should not hardcode ([IFDS](https://tech.ifood.com.br/front-end/ifds-por-dentro-dos-padroes-de-engenharia-e-arquitetura-de-componentes-do-ifood-design-system/)).
- Keep the current type stack (Literata and Source Sans 3) and the page's own colors in [`web/app/globals.css`](../../web/app/globals.css) unless a later design task defines new project tokens. Stronger graphics means contrast, stamps, and rails built from those tokens, not a second brand.
- Business rules described to the visitante use the glossary: distrito, nota média, faixa de preço, entrega grátis, vale-refeição, restaurante já pedido. Avoid ETA, frete, GPS, and carrinho ([GLOSSARY.md](../../GLOSSARY.md)).

---

## Sources not verified

- iFood consumer DOM beyond the WebFetch text. Playwright received HTTP 403, so card photography, numeric rating, minutes, and fees on `www.ifood.com.br` are unverified.
- The iFood app itself. Layout notes in section 4.2 are the institutional articles' descriptions.
- Whether 99 listing images paint a rating or a time inside the picture. The accessible name was cuisine plus restaurant name only.
- A 99Food in-app home. The public web directory and the DiDi Food download page were what loaded. No first-party 99Food design-system page with feed motion or app color tokens was found. The hex values on the press page are in the 99Pay guide.
- Community posts and partner-blog criteria for the Super program were not used. The institutional restaurant guide cites a partner blog for Super thresholds; those numbers are not repeated here.
