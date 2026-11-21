# A destaque is a stored row

The feed shows at most one destaque, above Para você, and only when a row matches the session. The row names a restaurant, the districts where it applies, an integer discount from 1 to 100 percent, and an optional turno. A row for the session turno beats a row that applies all day. If those still tie, the lowest id is shown. If no row matches, nothing is shown. The model does not invent a coupon, and it may cite the percent and nothing else. A free-text promotion was rejected because ADR 0002 scores 0 on a claim the rows do not support.
