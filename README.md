# LV Barbearia — Sistema de Agendamento

Sistema de agendamento online e painel administrativo desenvolvido para a **LV Barbearia**, com API em **FastAPI**, banco **PostgreSQL**, containers **Docker** e hospedado na **Oracle Cloud**.

- **Sistema no ar:** <https://lvbarbearia.duckdns.org>
- **Documentação da API (Swagger):** <https://lvbarbearia.duckdns.org/docs>

---

## Telas do sistema

### Catálogo de serviços e agendamento online
Seleção de múltiplos serviços com cálculo automático de duração e valor total.
<img width="905" height="840" alt="image" src="https://github.com/user-attachments/assets/d2deee18-f222-42c6-b7a7-7abf3196e338" />


### Seleção de data e horários disponíveis
Exibição dinâmica apenas dos horários realmente livres conforme o expediente configurado e as reservas já existentes.
<img width="849" height="766" alt="image" src="https://github.com/user-attachments/assets/f67bc45a-25cc-4293-a701-ac63a2a588d0" />


### Confirmação da reserva com envio para WhatsApp
Resumo do agendamento gravado no banco de dados com geração automática de link para envio do comprovante via WhatsApp.
<img width="836" height="669" alt="image" src="https://github.com/user-attachments/assets/c06796fc-d75c-43c9-9fd2-f4c2a58e824e" />
<img width="848" height="643" alt="image" src="https://github.com/user-attachments/assets/c01b2bab-cad3-4072-b8d2-ad912a9517ae" />



### Painel administrativo do barbeiro
Área restrita por senha onde o barbeiro controla toda a operação da loja:
- **Gestão de serviços:** cadastro, edição de nome, valor e duração (de 30 min a 4h), exclusão e opção de ocultar serviços temporariamente (`Visível no site`) sem perder o histórico.
- **Grade semanal flexível:** ativação individual de segunda a domingo com horários de abertura e fechamento personalizados para cada dia.
- **Datas especiais:** bloqueio de folgas/feriados (`Fechar este dia`) ou abertura em dias extras (`Abrir neste dia`) sem cancelar automaticamente os horários já agendados.
- **Controle da agenda:** visualização cronológica das reservas por data com dados do cliente, serviço, valor total e cancelamento individual.

<img width="868" height="888" alt="image" src="https://github.com/user-attachments/assets/5b04fb30-3b13-4910-826b-8db7fb8d5579" />

<img width="852" height="890" alt="image" src="https://github.com/user-attachments/assets/960af5f4-82e6-4267-9478-296ff45daab0" />

<img width="845" height="889" alt="image" src="https://github.com/user-attachments/assets/c5017d63-378b-44b4-8691-51d78c462d53" />



---

## O que tem no projeto

- Agendamento de múltiplos serviços com cálculo automático de duração e valor total.
- Prevenção de conflito de horários direto no banco via constraint `EXCLUDE` (`btree_gist`).
- Preservação do preço histórico em cada agendamento.
- Painel administrativo com login para gerenciar serviços, horários da semana, datas especiais, bloqueios, agenda e WhatsApp da loja.
- Link de confirmação automático via WhatsApp (`wa.me`) ao finalizar a reserva.
- Hospedagem em VPS Linux (Ubuntu) na Oracle Cloud com Docker Compose, reinício automático dos containers e HTTPS.

---

## Como rodar localmente

```bash
cp .env.example .env
docker compose up -d --build
```

- **Site:** `http://localhost:8001`
- **Docs da API (Swagger):** `http://localhost:8001/docs`

---

## Testes

```bash
pytest tests/test_agenda.py -q
```

Para rodar também os testes de integração com banco, defina `TEST_DATABASE_URL` apontando para um banco de testes e execute:

```bash
pytest -q
```

---

## Variáveis de ambiente

Configure no `.env` antes de subir o sistema:

- `DATABASE_URL`
- `ADMIN_PASSWORD`
- `SECRET_KEY`
- `CORS_ORIGINS`
- `WHATSAPP_LOJA`

- ---

## O que eu aprendi
- **Persistência e parametrização no banco:** substituição de dados antes fixos no front-end (`hardcode` em JavaScript) por registros no PostgreSQL, mantendo o histórico de contato dos clientes na agenda e permitindo atualizar configurações da loja sem alterar o código.
- **Controle de concorrência no banco:** como impedir dois agendamentos no mesmo horário direto no PostgreSQL usando constraint `EXCLUDE` (`btree_gist`), sem depender apenas de validação no código.
- **Preservação de histórico financeiro:** por que gravar o valor cobrado no momento da reserva em vez de puxar sempre do catálogo atual, evitando que reajustes de preço alterem agendamentos antigos.
- **Testes automatizados:** escrita de testes com `pytest` e banco isolado (`TEST_DATABASE_URL`) para validar regras de horários livres, duração acumulada e bloqueios.
- **Deploy em servidor real:** empacotamento da API e do banco com Docker Compose e publicação em VPS Linux na nuvem com HTTPS e reinício automático.


---

<div align="center">
  <sub>Arquitetado e desenvolvido por</sub>
  <h3>Wesley Santana</h3>
  <p>Python | FastAPI | JavaScript | PostgreSQL | Docker</p>

  <p>
    <img src="https://img.shields.io/badge/Project-LV%20Barbearia-dc2626" alt="Project LV Barbearia" />
    <img src="https://img.shields.io/badge/Backend-FastAPI-009688" alt="Backend FastAPI" />
    <img src="https://img.shields.io/badge/Frontend-JavaScript-d97706" alt="Frontend JavaScript" />
    <img src="https://img.shields.io/badge/Database-PostgreSQL-336791" alt="Database PostgreSQL" />
    <img src="https://img.shields.io/badge/Containers-Docker-2496ED" alt="Containers Docker" />
    <img src="https://img.shields.io/badge/Deploy-Oracle%20Cloud-c74634" alt="Deploy Oracle Cloud" />
  </p>
</div>


