# Release experiments

LangSmith is the source for each score and trace. This file records only experiments that were used as a release gate. Visitor traces are not listed.

## Targets

A release requires every case to pass all five barriers, and a fundamentação mean of at least 0.90.

| Barrier | Target |
| --- | --- |
| Service area | 100% |
| Applied filter | 100% |
| Count from 0 to 5 in each section | 100% |
| Citations limited to retrieved restaurants and relatos | 100% |
| Wording without CPF, email, phone, street, or a consumer name | 100% |
| Fundamentação | mean ≥ 0.90 |

Fundamentação is 1 or 0 per case. A case is 0 when any claim invents a delivery time, a rating, a cuisine, a restaurant, or a remark about a consumer. If a barrier fails, the judge is not called and the fundamentação cell stays empty.

## Experiments

| Commit | Date | Service area | Filter | Count | Citations | Sensitive wording | Fundamentação | Deployed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1cd1eb580de280dbf80699a57d36b552edcdbfd4 | 2026-11-24 | pass | fail | pass | pass | pass |  | no |
| 672c66bef89ec1557c3840724a02d124414e8d57 | 2026-11-24 | pass | pass | pass | pass | pass | 0.78 | no |
| 3bb137c7fbcd708970688401c2075ee2d5ccffab | 2026-11-24 | pass | pass | pass | pass | pass | 0.67 | no |
| a3da3783d4f3387ed540158c87b6db12b7e4f308 | 2026-11-24 | pass | pass | pass | pass | pass | 0.78 | no |
