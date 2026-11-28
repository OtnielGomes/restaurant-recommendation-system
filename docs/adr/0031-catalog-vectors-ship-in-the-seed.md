# Catalog vectors ship in the seed

The embedding model runs when the seed is generated. The vectors of restaurant names, dish names, cuisines, and ingredients ship in a file beside the CSVs. The loader copies that file into pgvector and does not call the embedding model. A request embeds only the query, and only when an API key is present. Without a key, search stays the coded keyword match. Embedding the catalog on startup or on every load was rejected because a ready seed must load without a key.
