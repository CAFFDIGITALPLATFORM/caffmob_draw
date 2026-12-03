# Interface — Relato de bug

## Criar relato

`POST /api/draw/bug-reports`

```json
{
  "title": "Texto obrigatório",
  "description": "Texto obrigatório",
  "reproduction_steps": "Texto obrigatório",
  "addon_version": "1.0.0",
  "operating_system": "Windows 11",
  "contact_email": "opcional"
}
```

Não exige autenticação no envio inicial. O backend deve validar tamanho e formato, limitar abuso e devolver:

```json
{
  "protocol": "BUG-2026-ABCD",
  "status": "received"
}
```

Erros devem indicar campos inválidos ou indisponibilidade temporária sem vazar stack trace ou dados internos.
