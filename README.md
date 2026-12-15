# LV Barbearia — Sistema de Agendamento

Sistema de agendamento online e painel administrativo desenvolvido para a LV Barbearia, com API em **FastAPI**, banco **PostgreSQL** e front-end em **HTML/CSS/JS**.

## O que tem no projeto
- Agendamento de múltiplos serviços com cálculo automático de duração e valor total.
- Prevenção de conflito de horários direto no banco via constraint `EXCLUDE` (`btree_gist`).
- Preservação do preço histórico em cada agendamento.
- Painel administrativo com login para gerenciar serviços, horários da semana, datas especiais, bloqueios, agenda e WhatsApp da loja.
- Link de confirmação automático via WhatsApp (`wa.me`) ao finalizar a reserva.

## Como rodar localmente

```powershell
copy .env.example .env
docker compose up -d --build
```

- **Site:** `http://localhost:8001`
- **Docs da API (Swagger):** `http://localhost:8001/docs`

## Testes

```powershell
py -m pytest tests/test_agenda.py -q
```

Para rodar também os testes de integração com banco, defina `TEST_DATABASE_URL` apontando para um banco de testes e execute `py -m pytest -q`.

## Variáveis de ambiente

Configure no `.env` antes de subir em produção:
- `DATABASE_URL`
- `ADMIN_PASSWORD`
- `SECRET_KEY`
- `CORS_ORIGINS`
- `WHATSAPP_LOJA`