"""Conexão, schema e dados iniciais do PostgreSQL."""
import os
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row


def database_url() -> str:
    return os.getenv("DATABASE_URL", "postgresql://barbearia:barbearia123@localhost:5433/barbearia")


SCHEMA = [
    # Necessário para constraint EXCLUDE de sobreposição
    "CREATE EXTENSION IF NOT EXISTS btree_gist",
    """CREATE TABLE IF NOT EXISTS configuracoes (
        chave TEXT PRIMARY KEY,
        valor TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS servicos (
        id SERIAL PRIMARY KEY,
        nome TEXT NOT NULL UNIQUE,
        duracao_min INTEGER NOT NULL CHECK (duracao_min > 0 AND duracao_min % 30 = 0),
        preco NUMERIC(8,2) NOT NULL CHECK (preco >= 0),
        ativo BOOLEAN NOT NULL DEFAULT TRUE,
        ordem INTEGER NOT NULL DEFAULT 0
    )""",
    
    """CREATE TABLE IF NOT EXISTS horarios (
        dia_semana INTEGER PRIMARY KEY CHECK (dia_semana BETWEEN 0 AND 6),
        aberto BOOLEAN NOT NULL,
        abre_min INTEGER,
        fecha_min INTEGER,
        CHECK (NOT aberto OR (abre_min IS NOT NULL AND fecha_min > abre_min))
    )""",
    # Intervalo diário (ex.: almoço) de cada dia da semana
    "ALTER TABLE horarios ADD COLUMN IF NOT EXISTS pausa_ini_min INTEGER",
    "ALTER TABLE horarios ADD COLUMN IF NOT EXISTS pausa_fim_min INTEGER",
    # Datas especiais: folga, feriado ou dia extra. Valem só para a data e vencem o horário da semana
    """CREATE TABLE IF NOT EXISTS excecoes (
        dia DATE PRIMARY KEY,
        aberto BOOLEAN NOT NULL,
        abre_min INTEGER,
        fecha_min INTEGER,
        motivo TEXT NOT NULL DEFAULT '',
        CHECK (NOT aberto OR (abre_min IS NOT NULL AND fecha_min > abre_min))
    )""",
    """CREATE TABLE IF NOT EXISTS bloqueios (
        id SERIAL PRIMARY KEY,
        dia DATE NOT NULL,
        inicio_min INTEGER NOT NULL,
        fim_min INTEGER NOT NULL CHECK (fim_min > inicio_min),
        motivo TEXT NOT NULL DEFAULT ''
    )""",
    """CREATE TABLE IF NOT EXISTS agendamentos (
        id SERIAL PRIMARY KEY,
        dia DATE NOT NULL,
        inicio_min INTEGER NOT NULL,
        fim_min INTEGER NOT NULL CHECK (fim_min > inicio_min),
        cliente_nome TEXT NOT NULL,
        cliente_telefone TEXT NOT NULL,
        total_preco NUMERIC(8,2) NOT NULL,
        status TEXT NOT NULL DEFAULT 'confirmado' CHECK (status IN ('confirmado', 'cancelado')),
        criado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
        EXCLUDE USING gist (dia WITH =, int4range(inicio_min, fim_min) WITH &&)
            WHERE (status = 'confirmado')
    )""",
    # Guarda nome, duração e preço no momento da marcação: mudar o preço depois não altera nd referente ao historico
    """CREATE TABLE IF NOT EXISTS agendamento_servicos (
        agendamento_id INTEGER NOT NULL REFERENCES agendamentos(id) ON DELETE CASCADE,
        servico_id INTEGER REFERENCES servicos(id) ON DELETE SET NULL,
        nome TEXT NOT NULL,
        duracao_min INTEGER NOT NULL,
        preco NUMERIC(8,2) NOT NULL
    )""",
]

TABELAS = ["agendamento_servicos", "agendamentos", "bloqueios", "excecoes", "horarios", "servicos"]


@contextmanager
def get_conn():
    """Abre uma conexão; faz commit se der certo e rollback se der erro."""
    conn = psycopg.connect(database_url(), row_factory=dict_row)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(seed: bool = True) -> None:
    with get_conn() as conn:
        for comando in SCHEMA:
            conn.execute(comando)
        if seed:
            _seed(conn)


def reset_db() -> None:
    
    with get_conn() as conn:
        for tabela in TABELAS:
            conn.execute(f"DROP TABLE IF EXISTS {tabela} CASCADE")
    init_db(seed=True)


def _seed(conn) -> None:
    """Popula serviços e horários padrão na primeira inicialização."""
    if conn.execute("SELECT COUNT(*) AS n FROM servicos").fetchone()["n"] == 0:
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO servicos (nome, duracao_min, preco, ordem) VALUES (%s,%s,%s,%s)",
                [
                    ("Corte social", 30, 20, 1),
                    ("Degradê", 30, 30, 2),
                    ("Corte + barba", 60, 55, 3),
                    ("Freestyle / risco", 60, 45, 4),
                    ("Pigmentação", 60, 50, 5),
                    ("Luzes", 90, 90, 6),
                ],
            )
    if conn.execute("SELECT COUNT(*) AS n FROM horarios").fetchone()["n"] == 0:
        with conn.cursor() as cur:
            
            cur.executemany(
                "INSERT INTO horarios (dia_semana, aberto, abre_min, fecha_min) VALUES (%s,%s,%s,%s)",
                [(d, d in (1, 2, 3, 4, 5), 540 if d in (1, 2, 3, 4, 5) else None,
                  1230 if d in (1, 2, 3, 4, 5) else None) for d in range(7)],
            )
