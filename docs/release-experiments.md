# Release experiments

This file records release-gate runs. Visitor traces are not listed. Earlier experiments used the retired five-barrier gate and are not a deploy rule.

## Targets

A release requires every case to pass four barriers on the accepted filter. The run does not call the chat model, the judge, or the embedding model. A live LangSmith trace does not publish and does not block. The current thirty-restaurant seed does not publish.

| Barrier | Target |
| --- | --- |
| Service area | 100% |
| Applied filter | 100% |
| Count from 0 to 5 in each section | 100% |
| Absence sentence when the cuisine is outside the catalog | 100% |

## Earlier experiments

| Commit | Date | Service area | Filter | Count | Citations | Sensitive wording | Fundamentação | Deployed |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1cd1eb580de280dbf80699a57d36b552edcdbfd4 | 2026-11-24 | pass | fail | pass | pass | pass |  | no |
| 672c66bef89ec1557c3840724a02d124414e8d57 | 2026-11-24 | pass | pass | pass | pass | pass | 0.78 | no |
| 3bb137c7fbcd708970688401c2075ee2d5ccffab | 2026-11-24 | pass | pass | pass | pass | pass | 0.67 | no |
| a3da3783d4f3387ed540158c87b6db12b7e4f308 | 2026-11-24 | pass | pass | pass | pass | pass | 0.78 | no |

## Experiments

| Commit | Date | Service area | Filter | Count | Absence sentence | Deployed |
| --- | --- | --- | --- | --- | --- | --- |
| dc795e053987a3d813a393b2d7bf6ea6f8fabada | 2026-11-27 | pass | pass | pass | pass | yes |
| 76591eefa9311787103687edd4b1d9b92eb17e09 | 2026-11-30 | pass | pass | pass | pass | yes |
| 926dfb34cdb92a949f3281ad1e909c5bcd07bb85 | 2026-12-01 | pass | pass | pass | pass | yes |
| 5d7d07965fb44e731495f4a91541563487f0654b | 2026-12-01 | pass | pass | pass | pass | yes |
