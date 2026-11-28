# The blocking barriers do not call a model

The four barriers that release a commit run on the accepted filter and on the vectors shipped in the seed. They do not call the chat model or the embedding model. A change of model cannot fail the release. LangSmith still records a live parse or a live query embedding when an API key is present, and that trace does not decide the deploy. The VPS waits on the barrier run only.
