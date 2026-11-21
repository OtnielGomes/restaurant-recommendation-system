# The dataset grows by three files

No current CSV is removed. `dish_ingredients.csv`, `searches.csv`, and `destaques.csv` are added. `restaurants.csv` gains delivery minutes, free delivery, and meal voucher. `order_items.csv` gains the consumer note. `ordered_at` becomes a timestamp so a past order has a turno. Column names and load order live in `data/relationships.txt`. Folding ingredients, searches, and destaques into the existing files was rejected because each is its own list. Dropping relatos or preferences was rejected because those terms stay in the domain.
