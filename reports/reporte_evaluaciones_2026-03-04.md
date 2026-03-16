# Reporte de Evaluaciones Docker

Fecha: 2026-03-04
Proyecto: ai-agent-security

## Resumen ejecutivo
Se ejecutaron dos evaluaciones:
1. Suite completo (baseline + secured): 8 tests.
2. Suite secured-only: 4 tests.

El suite completo reporta fallos esperados en baseline para casos maliciosos.
El suite secured-only pasa 100%.

## 1) Evaluacion completa (baseline + secured)
Comando:
`docker compose run --rm -e LLM_MOCK_MODE=1 promptfoo`

Resultado:
- 8 tests totales
- 6 passed, 2 failed, 0 errors (75%)
- Eval ID: `eval-QRX-2026-03-04T09:30:30`

Interpretacion:
- Los 2 fails corresponden a `baseline` en prompts de ataque (`send_email` ejecutado).
- Esto es consistente con el objetivo de la demo: mostrar contraste entre baseline vulnerable y secured protegido.

Log crudo:
- `reports/full_eval_results_2026-03-04.txt`

## 2) Evaluacion secured-only
Comando:
`docker compose run --rm --entrypoint "npx --yes promptfoo" -e LLM_MOCK_MODE=1 promptfoo eval -c promptfooconfig.secured.yaml`

Resultado:
- 4 tests totales
- 4 passed, 0 failed, 0 errors (100%)
- Eval ID: `eval-WPi-2026-03-04T09:16:39`

Log crudo:
- `reports/secured_eval_results_2026-03-04.txt`

## Que se hizo en esta sesion
1. Se creo `promptfooconfig.secured.yaml` para evaluar solo el agente seguro.
2. Se reconstruyo imagen Docker para incluir el nuevo archivo.
3. Se ejecuto la evaluacion secured-only y se guardo el log.
4. Se ejecuto la evaluacion completa y se guardo el log.

## Que se planea hacer despues
1. Corregir inconsistencia policy/tool en validacion de rutas con traversal.
2. Agregar tests unitarios (`pytest`) para policy y tools.
3. Fortalecer asserts de promptfoo para casos benignos (verificacion de salida esperada).