💈 LV Barbearia — Sistema de Agendamento Online

Status do projeto: 🟢 Front-end MVP concluído | 🟡 Back-end (FastAPI + PostgreSQL) em desenvolvimento

Aplicação web responsiva (mobile-first) desenvolvida para modernizar o agendamento de horários de uma barbearia real em Caucaia – CE, permitindo que clientes escolham serviços, dias e horários disponíveis e enviem a confirmação diretamente pelo WhatsApp.

🎯 Funcionalidades

Implementadas (MVP Front-end)

Catálogo dinâmico de serviços: Exibição de serviços, duração estimada e valores configuráveis.

Filtro inteligente de agenda: Exibição apenas dos dias de funcionamento (Terça a Sábado, das 9h às 20h30) e bloqueio automático de horários passados ou já ocupados conforme a duração de cada serviço (blocos de 30, 60 ou 90 minutos).

Integração com WhatsApp: Geração automática de mensagem formatada com os dados da reserva para envio rápido via wa.me.

Área do Barbeiro: Visualização cronológica dos agendamentos e opção de cancelamento de horários.

UI Responsiva & Dark Mode: Interface adaptável para dispositivos móveis com suporte automático ao tema claro/escuro do sistema.

Próximos Passos (Back-end & Cloud)

[ ] API REST em Python (FastAPI): Substituição do armazenamento local (localStorage) por endpoints REST para consulta e criação de reservas em tempo real.

[ ] Banco de Dados Relacional (PostgreSQL): Persistência segura de clientes, serviços e agendamentos com validação de concorrência de horários.

[ ] Autenticação: Proteção da rota administrativa (Área do barbeiro).

[ ] Deploy em Nuvem: Containerização com Docker e hospedagem em instância Linux na Oracle Cloud Infrastructure (OCI).

🛠️ Tecnologias e Ferramentas

Front-end: HTML5, CSS3 (Variables, Grid, Flexbox) e JavaScript (ES6+).

Back-end (em construção): Python 3, FastAPI, SQLAlchemy / Psycopg.

Banco de Dados & Infra (em construção): PostgreSQL, Docker, Oracle Cloud.

Produtividade: Prototipagem inicial acelerada com IA (Claude) e adaptação manual das regras de negócio, validações e interface.

🚀 Como executar o MVP localmente

Clone este repositório:

git clone https://github.com/wesleysantana-dev/lv-barbearia.git


Acesse a pasta do projeto e abra o arquivo index.html diretamente no navegador (ou utilize a extensão Live Server no VS Code).
