# Optional local language model

Coadesk works fully without a language model. Structured tags and PostgreSQL full-text search do the matching.
A local model can add a second opinion: it reads the owner's description and a shortlist of up to 15 guideline
sections, then names the ones it thinks apply, with a one-line reason.

- Suggestions add weight to a section and a visible reason ("Suggested by the local model: …"); staff see and
  can remove every citation.
- The model only runs when an application is submitted and when staff click **Re-match**, never while an owner
  is typing.
- Nothing leaves your server. Any server with the OpenAI-compatible `/v1/chat/completions` API works.
- If the model is slow or down, Coadesk logs a warning and carries on without it.

## With Docker Compose and Ollama

```bash
docker compose --profile llm up -d
```

```bash
docker compose exec ollama ollama pull llama3.1:8b
```

Then set these in `.env` and restart the web container:

```
COADESK_LLM_URL=http://ollama:11434/v1
COADESK_LLM_MODEL=llama3.1:8b
```

A small model (7–8B parameters) runs on a modest CPU because each prompt is short; a GPU makes it faster.

## Other servers

| Server | `COADESK_LLM_URL` |
|---|---|
| Ollama | `http://localhost:11434/v1` |
| llama.cpp server | `http://localhost:8080/v1` |
| LM Studio | `http://localhost:1234/v1` |
| vLLM | `http://localhost:8000/v1` |

Responses are cached for an hour per description and shortlist.
