# Interface — Chave premium

## Validar chave

`POST /api/public/draw/premium/validate`

```json
{
  "key": "chave-informada-pelo-usuario"
}
```

Resposta de sucesso:

```json
{
  "valid": true,
  "premium": true,
  "status": "active"
}
```

A chave não expira, permanece vinculada ao pagamento e pode ter `status=revoked`. Resposta inválida não deve refletir a chave completa.

## Recuperar chave

`POST /api/public/draw/premium/recover`

```json
{
  "email": "usuario@example.com"
}
```

Enviar a chave ao mesmo e-mail associado ao pagamento. A resposta HTTP não deve retornar a chave em texto para evitar exposição acidental.
