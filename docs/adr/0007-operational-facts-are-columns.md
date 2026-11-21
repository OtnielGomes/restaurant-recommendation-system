# Operational facts are columns

A restaurant has one delivery time in minutes for its whole service area, one free-delivery flag for that area, and one meal-voucher flag. Filters and wording may cite those stored values. ADR 0002 still scores 0 when a claim invents a delivery time that is not the stored number. Per-district times and per-district free delivery were rejected because the dataset would become a matrix the demo cannot support, and a single flag is enough for the filter.
