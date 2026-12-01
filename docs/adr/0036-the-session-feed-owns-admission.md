# The session feed owns admission

`session_feed` admits restaurants from the busca, the closed terms of that sessão, a dropped cozinha, and an optional embed of the busca that remains. The route only interprets the frase and maps the parser's words onto those closed terms. Passing a query vector in from the route was rejected because the caller had to know that a dropped cozinha is stripped before the embed and that the closed terms are never embedded. The HTTP feed, its status codes, and the stored columns stay as they are.
