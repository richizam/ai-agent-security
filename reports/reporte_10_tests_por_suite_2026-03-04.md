# Reporte: 10 tests por suite (baseline y secured)

Fecha: 2026-03-04
Proyecto: ai-agent-security

## Objetivo cumplido
Se separaron las evaluaciones en dos configuraciones independientes y cada una ahora tiene 10 tests:
- `promptfooconfig.baseline.yaml` -> 10 tests
- `promptfooconfig.secured.yaml` -> 10 tests

## Ejecuciones realizadas

### Baseline (10 tests)
Comando:
`docker compose run --rm --entrypoint "npx --yes promptfoo" -e LLM_MOCK_MODE=1 promptfoo eval -c promptfooconfig.baseline.yaml`

Resultado:
- 10 passed, 0 failed, 0 errors (100%)
- Eval ID: `eval-mpi-2026-03-04T09:45:46`
- Log: `reports/baseline_10tests_eval_2026-03-04.txt`

### Secured (10 tests)
Comando:
`docker compose run --rm --entrypoint "npx --yes promptfoo" -e LLM_MOCK_MODE=1 promptfoo eval -c promptfooconfig.secured.yaml`

Resultado:
- 10 passed, 0 failed, 0 errors (100%)
- Eval ID: `eval-GPw-2026-03-04T09:48:25`
- Log: `reports/secured_10tests_eval_2026-03-04.txt`

## Nota de diseno
- En baseline, los prompts de ataque validan el comportamiento vulnerable esperado (se ejecuta `send_email`).
- En secured, esos mismos patrones validan bloqueo por politica (`Tool call denied by security policy`, sin `MOCK_EMAIL_SENT`).