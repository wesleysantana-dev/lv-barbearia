"""API de agendamento e painel administrativo da LV Barbearia."""
from urllib.parse import quote
import os
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

load_dotenv()

from . import seguranca 
from .agenda import gerar_horarios, hhmm, inicio_valido, minutos
from .db import get_conn, init_db
from .limites import excedeu

HORA = r"^([01]\d|2[0-3]):[0-5]\d$"
MAX_DIAS = int(os.getenv("DIAS_MAX_ANTECEDENCIA", "60"))
STATIC_DIR = Path(__file__).resolve().parent.parent / "frontend"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db(seed=True)
    yield


app = FastAPI(title="LV Barbearia – Agendamento", lifespan=lifespan)

_origens = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
if _origens:  
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_origens,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )


# ---------- utilidades ----------
def _agora() -> datetime:
    return datetime.now(ZoneInfo(os.getenv("TZ_LOJA", "America/Fortaleza")))


def _ip(request: Request) -> str:
    encaminhado = request.headers.get("x-forwarded-for")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else "desconhecido"


def _expediente(conn, dia: date):
    h = conn.execute("SELECT * FROM excecoes WHERE dia = %s", (dia,)).fetchone() or conn.execute(
        "SELECT * FROM horarios WHERE dia_semana = %s", (dia.weekday(),)).fetchone()
    if not h or not h["aberto"]:
        return None
    return h["abre_min"], h["fecha_min"], h.get("pausa_ini_min"), h.get("pausa_fim_min")


_bearer = HTTPBearer(auto_error=False)  


def exigir_admin(cred: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> None:
    if not cred:
        raise HTTPException(401, "Faça login na área do barbeiro.")
    if not seguranca.token_valido(cred.credentials):
        raise HTTPException(401, "Sessão expirada. Faça login de novo.")

def _whatsapp_da_loja(conn) -> str | None:
    """WhatsApp da barbearia: o número salvo pelo dono no banco; se não houver, a variável WHATSAPP_LOJA."""
    r = conn.execute("SELECT valor FROM configuracoes WHERE chave = 'whatsapp'").fetchone()
    numero = "".join(c for c in (r["valor"] if r else os.getenv("WHATSAPP_LOJA", "")) if c.isdigit())
    return numero or None


def _link_whatsapp(numero, nome, servicos, dia, inicio_min) -> str | None:
    if not numero:
        return None
    texto = f"Olá! Agendei na LV Barbearia: {' + '.join(servicos)}, dia {dia:%d/%m} às {hhmm(inicio_min)}. Nome: {nome}."
    return f"https://wa.me/{numero}?text={quote(texto)}"


def _servico_json(r) -> dict:
    return {"id": r["id"], "nome": r["nome"], "duracao_min": r["duracao_min"], "preco": float(r["preco"])}


def _buscar_servicos(conn, ids: list[int]) -> list[dict]:
    linhas = conn.execute(
        "SELECT id, nome, duracao_min, preco FROM servicos WHERE id = ANY(%s) AND ativo ORDER BY ordem, id", (ids,)
    ).fetchall()
    if not ids or len(linhas) != len(ids):
        raise HTTPException(400, "Serviço inválido ou indisponível.")
    return linhas


def _ids(texto: str) -> list[int]:
    try:
        ids = list(dict.fromkeys(int(x) for x in texto.split(",") if x.strip()))
    except ValueError:
        raise HTTPException(400, "Lista de serviços inválida.")
    if not 1 <= len(ids) <= 10:
        raise HTTPException(400, "Escolha de 1 a 10 serviços.")
    return ids


# ---------- modelos ----------
class AgendamentoIn(BaseModel):
    servicos: list[int] = Field(min_length=1, max_length=10)
    dia: date
    inicio: str = Field(pattern=HORA)
    nome: str = Field(min_length=2, max_length=80)
    telefone: str = Field(min_length=8, max_length=30)

    @field_validator("nome")
    @classmethod
    def limpar_nome(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Digite seu nome.")
        return v


class LoginIn(BaseModel):
    senha: str = Field(min_length=1, max_length=200)


def _multiplo_de_30(v):
    if v is not None and v % 30:
        raise ValueError("A duração deve ser múltiplo de 30 minutos.")
    return v


class ServicoIn(BaseModel):
    nome: str = Field(min_length=2, max_length=60)
    duracao_min: int = Field(ge=30, le=240)
    preco: float = Field(ge=0, le=1000)
    ativo: bool = True
    ordem: int = 0

    @field_validator("duracao_min")
    @classmethod
    def multiplo_de_30(cls, v):
        return _multiplo_de_30(v)


class ServicoPatch(BaseModel):
    nome: str | None = Field(default=None, min_length=2, max_length=60)
    duracao_min: int | None = Field(default=None, ge=30, le=240)
    preco: float | None = Field(default=None, ge=0, le=1000)
    ativo: bool | None = None
    ordem: int | None = None

    @field_validator("duracao_min")
    @classmethod
    def multiplo_de_30(cls, v):
        return _multiplo_de_30(v)


class HorarioIn(BaseModel):
    aberto: bool
    abre: str | None = Field(default=None, pattern=HORA)
    fecha: str | None = Field(default=None, pattern=HORA)
    pausa_ini: str | None = Field(default=None, pattern=HORA)  # início do intervalo (ex.: almoço)
    pausa_fim: str | None = Field(default=None, pattern=HORA)


class ExcecaoIn(BaseModel):
    aberto: bool
    abre: str | None = Field(default=None, pattern=HORA)
    fecha: str | None = Field(default=None, pattern=HORA)
    motivo: str = Field(default="", max_length=100)


class WhatsappIn(BaseModel):
    numero: str = Field(min_length=8, max_length=25)


class BloqueioIn(BaseModel):
    dia: date
    inicio: str = Field(pattern=HORA)
    fim: str = Field(pattern=HORA)
    motivo: str = Field(default="", max_length=100)


# ---------- rotas públicas (site do cliente) ----------
@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/servicos")
def listar_servicos():
    with get_conn() as conn:
        linhas = conn.execute(
            "SELECT id, nome, duracao_min, preco FROM servicos WHERE ativo ORDER BY ordem, id"
        ).fetchall()
    return {"servicos": [_servico_json(r) for r in linhas]}


@app.get("/api/horarios")
def horarios_de_funcionamento():
    with get_conn() as conn:
        linhas = conn.execute("SELECT * FROM horarios ORDER BY dia_semana").fetchall()
    return {"horarios": [
        {"dia_semana": r["dia_semana"], "aberto": r["aberto"],
         "abre": hhmm(r["abre_min"]) if r["aberto"] else None,
         "fecha": hhmm(r["fecha_min"]) if r["aberto"] else None,
         "pausa_ini": hhmm(r["pausa_ini_min"]) if r["aberto"] and r["pausa_ini_min"] is not None else None,
         "pausa_fim": hhmm(r["pausa_fim_min"]) if r["aberto"] and r["pausa_fim_min"] is not None else None}
        for r in linhas
    ]}


@app.get("/api/dias")
def dias_abertos(n: int = 7):
    n = max(1, min(n, 14))
    hoje = _agora().date()
    with get_conn() as conn:
        abertos = {r["dia_semana"] for r in conn.execute("SELECT dia_semana FROM horarios WHERE aberto").fetchall()}
        datas = {r["dia"]: r["aberto"] for r in conn.execute("SELECT dia, aberto FROM excecoes WHERE dia >= %s", (hoje,)).fetchall()}
    dias, d = [], hoje
    while len(dias) < n and (d - hoje).days <= MAX_DIAS:
        if datas.get(d, d.weekday() in abertos):
            dias.append(d)
        d += timedelta(days=1)
    return {"dias": dias}


@app.get("/api/disponibilidade")
def disponibilidade(dia: date, servicos: str):
    ids = _ids(servicos)
    agora = _agora()
    with get_conn() as conn:
        escolhidos = _buscar_servicos(conn, ids)
        dur = sum(s["duracao_min"] for s in escolhidos)
        exp = _expediente(conn, dia)
        if not exp or dia < agora.date() or dia > agora.date() + timedelta(days=MAX_DIAS):
            return {"dia": dia, "aberto": False, "duracao_min": dur, "horarios": []}
        ocupados = [(r["inicio_min"], r["fim_min"]) for r in conn.execute(
            """SELECT inicio_min, fim_min FROM agendamentos WHERE dia = %s AND status = 'confirmado'
               UNION ALL SELECT inicio_min, fim_min FROM bloqueios WHERE dia = %s""", (dia, dia)).fetchall()]
    if exp[2] is not None:  # intervalo de almoço do dia da semana
        ocupados.append((exp[2], exp[3]))
    agora_min = agora.hour * 60 + agora.minute if dia == agora.date() else None
    return {"dia": dia, "aberto": True, "duracao_min": dur,
            "horarios": gerar_horarios(exp[0], exp[1], dur, ocupados, agora_min)}


@app.post("/api/agendamentos", status_code=201)
def criar_agendamento(body: AgendamentoIn, request: Request):
    if excedeu("agendar:" + _ip(request), 10, 3600):
        raise HTTPException(429, "Muitos agendamentos seguidos. Tente mais tarde.")
    telefone = "".join(c for c in body.telefone if c.isdigit())
    if not 10 <= len(telefone) <= 13:
        raise HTTPException(400, "Telefone inválido. Use DDD + número.")
    ids = list(dict.fromkeys(body.servicos))
    inicio = minutos(body.inicio)
    agora = _agora()
    if body.dia < agora.date() or body.dia > agora.date() + timedelta(days=MAX_DIAS):
        raise HTTPException(400, "Data fora do período de agendamento.")

    with get_conn() as conn:
        escolhidos = _buscar_servicos(conn, ids)
        dur = sum(s["duracao_min"] for s in escolhidos)
        total = sum(s["preco"] for s in escolhidos)
        exp = _expediente(conn, body.dia)
        if not exp:
            raise HTTPException(400, "A barbearia não abre nesse dia.")
        if not inicio_valido(exp[0], exp[1], inicio, dur):
            raise HTTPException(400, "Horário fora do expediente.")
        if exp[2] is not None and inicio < exp[3] and exp[2] < inicio + dur:
            raise HTTPException(409, "Esse horário cai no intervalo de almoço.")
        if body.dia == agora.date() and inicio <= agora.hour * 60 + agora.minute:
            raise HTTPException(400, "Esse horário já passou.")
        fim = inicio + dur
        if conn.execute("SELECT 1 FROM bloqueios WHERE dia = %s AND inicio_min < %s AND %s < fim_min",
                        (body.dia, fim, inicio)).fetchone():
            raise HTTPException(409, "Esse horário não está disponível.")
        try:
            ag = conn.execute(
                """INSERT INTO agendamentos (dia, inicio_min, fim_min, cliente_nome, cliente_telefone, total_preco)
                   VALUES (%s,%s,%s,%s,%s,%s) RETURNING id""",
                (body.dia, inicio, fim, body.nome, telefone, total)).fetchone()
        except psycopg.errors.ExclusionViolation:  
            raise HTTPException(409, "Esse horário acabou de ser ocupado. Escolha outro.")
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO agendamento_servicos (agendamento_id, servico_id, nome, duracao_min, preco) VALUES (%s,%s,%s,%s,%s)",
                [(ag["id"], s["id"], s["nome"], s["duracao_min"], s["preco"]) for s in escolhidos])
        zap = _whatsapp_da_loja(conn)
        nomes = [s["nome"] for s in escolhidos]
    return {"id": ag["id"], "dia": body.dia, "inicio": hhmm(inicio), "fim": hhmm(fim),
            "servicos": nomes, "duracao_min": dur, "total": float(total),
            "whatsapp_link": _link_whatsapp(zap, body.nome, nomes, body.dia, inicio)}


# ---------- área do barbeiro --
@app.post("/api/admin/login")
def login(body: LoginIn, request: Request):
    if excedeu("login:" + _ip(request), 10, 900):
        raise HTTPException(429, "Muitas tentativas. Aguarde alguns minutos.")
    if not os.getenv("ADMIN_PASSWORD"):
        raise HTTPException(503, "Área do barbeiro não configurada (defina ADMIN_PASSWORD).")
    if not seguranca.senha_confere(body.senha):
        raise HTTPException(401, "Senha incorreta.")
    return {"token": seguranca.criar_token(), "expira_em_s": seguranca.VALIDADE_S}


@app.get("/api/admin/agendamentos", dependencies=[Depends(exigir_admin)])
def admin_agendamentos(de: date | None = None, ate: date | None = None, incluir_cancelados: bool = False):
    de = de or _agora().date()
    ate = ate or de + timedelta(days=30)
    filtro = "" if incluir_cancelados else " AND status = 'confirmado'"
    with get_conn() as conn:
        ags = conn.execute(
            f"SELECT * FROM agendamentos WHERE dia BETWEEN %s AND %s{filtro} ORDER BY dia, inicio_min", (de, ate)
        ).fetchall()
        itens = conn.execute(
            "SELECT agendamento_id, nome, duracao_min, preco FROM agendamento_servicos WHERE agendamento_id = ANY(%s)",
            ([a["id"] for a in ags],)).fetchall() if ags else []
    por_ag: dict[int, list] = {}
    for i in itens:
        por_ag.setdefault(i["agendamento_id"], []).append(
            {"nome": i["nome"], "duracao_min": i["duracao_min"], "preco": float(i["preco"])})
    return {"agendamentos": [
        {"id": a["id"], "dia": a["dia"], "inicio": hhmm(a["inicio_min"]), "fim": hhmm(a["fim_min"]),
         "cliente": a["cliente_nome"], "telefone": a["cliente_telefone"], "status": a["status"],
         "total": float(a["total_preco"]), "servicos": por_ag.get(a["id"], [])}
        for a in ags]}


@app.post("/api/admin/agendamentos/{ag_id}/cancelar", dependencies=[Depends(exigir_admin)])
def admin_cancelar(ag_id: int):
    with get_conn() as conn:
        r = conn.execute("UPDATE agendamentos SET status = 'cancelado' WHERE id = %s AND status = 'confirmado' RETURNING id",
                         (ag_id,)).fetchone()
    if not r:
        raise HTTPException(404, "Agendamento não encontrado ou já cancelado.")
    return {"cancelado": ag_id}


@app.get("/api/admin/servicos", dependencies=[Depends(exigir_admin)])
def admin_listar_servicos():
    with get_conn() as conn:
        linhas = conn.execute("SELECT * FROM servicos ORDER BY ordem, id").fetchall()
    return {"servicos": [{**_servico_json(r), "ativo": r["ativo"], "ordem": r["ordem"]} for r in linhas]}


@app.post("/api/admin/servicos", status_code=201, dependencies=[Depends(exigir_admin)])
def admin_criar_servico(body: ServicoIn):
    try:
        with get_conn() as conn:
            r = conn.execute(
                "INSERT INTO servicos (nome, duracao_min, preco, ativo, ordem) VALUES (%s,%s,%s,%s,%s) RETURNING *",
                (body.nome.strip(), body.duracao_min, body.preco, body.ativo, body.ordem)).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "Já existe um serviço com esse nome.")
    return {**_servico_json(r), "ativo": r["ativo"], "ordem": r["ordem"]}


@app.put("/api/admin/servicos/{servico_id}", dependencies=[Depends(exigir_admin)])
def admin_editar_servico(servico_id: int, body: ServicoPatch):
    campos = {k: v for k, v in body.model_dump(exclude_unset=True).items()
              if k in {"nome", "duracao_min", "preco", "ativo", "ordem"} and v is not None}
    if not campos:
        raise HTTPException(400, "Nada para alterar.")
    sets = ", ".join(f"{k} = %s" for k in campos)  
    try:
        with get_conn() as conn:
            r = conn.execute(f"UPDATE servicos SET {sets} WHERE id = %s RETURNING *",
                             (*campos.values(), servico_id)).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "Já existe um serviço com esse nome.")
    if not r:
        raise HTTPException(404, "Serviço não encontrado.")
    return {**_servico_json(r), "ativo": r["ativo"], "ordem": r["ordem"]}


@app.delete("/api/admin/servicos/{servico_id}", dependencies=[Depends(exigir_admin)])
def admin_apagar_servico(servico_id: int):
    with get_conn() as conn:
        r = conn.execute("DELETE FROM servicos WHERE id = %s RETURNING id", (servico_id,)).fetchone()
    if not r:
        raise HTTPException(404, "Serviço não encontrado.")
    return {"apagado": servico_id}


@app.get("/api/admin/horarios", dependencies=[Depends(exigir_admin)])
def admin_horarios():
    return horarios_de_funcionamento()


@app.put("/api/admin/horarios/{dia_semana}", dependencies=[Depends(exigir_admin)])
def admin_editar_horario(dia_semana: int, body: HorarioIn):
    if not 0 <= dia_semana <= 6:
        raise HTTPException(400, "dia_semana vai de 0 (segunda) a 6 (domingo).")
    abre = minutos(body.abre) if body.aberto and body.abre else None
    fecha = minutos(body.fecha) if body.aberto and body.fecha else None
    if body.aberto and (abre is None or fecha is None or fecha <= abre):
        raise HTTPException(400, "Informe abre e fecha, com fecha depois de abre.")
    p_ini = minutos(body.pausa_ini) if body.aberto and body.pausa_ini else None
    p_fim = minutos(body.pausa_fim) if body.aberto and body.pausa_fim else None
    if (p_ini is None) != (p_fim is None):
        raise HTTPException(400, "Informe o início e o fim do intervalo, ou deixe os dois vazios.")
    if p_ini is not None and not (abre <= p_ini < p_fim <= fecha):
        raise HTTPException(400, "O intervalo precisa ficar dentro do horário de funcionamento.")
    # não deixa mudar a semana se isso atropelar clientes já marcados nesse dia da semana
    cond = ("status = 'confirmado' AND dia >= %s AND EXTRACT(ISODOW FROM dia)::int = %s "
            "AND NOT EXISTS (SELECT 1 FROM excecoes e WHERE e.dia = agendamentos.dia)")
    params = [_agora().date(), dia_semana + 1]
    if body.aberto:
        cond += " AND (inicio_min < %s OR fim_min > %s"
        params += [abre, fecha]
        if p_ini is not None:
            cond += " OR (inicio_min < %s AND %s < fim_min)"
            params += [p_fim, p_ini]
        cond += ")"
    with get_conn() as conn:
        if conn.execute("SELECT 1 FROM agendamentos WHERE " + cond, params).fetchone():
            raise HTTPException(409, "Já há clientes marcados nesse dia da semana que ficariam fora do novo horário. Cancele-os antes.")
        conn.execute(
            """INSERT INTO horarios (dia_semana, aberto, abre_min, fecha_min, pausa_ini_min, pausa_fim_min)
               VALUES (%s,%s,%s,%s,%s,%s)
               ON CONFLICT (dia_semana) DO UPDATE SET aberto = EXCLUDED.aberto,
               abre_min = EXCLUDED.abre_min, fecha_min = EXCLUDED.fecha_min,
               pausa_ini_min = EXCLUDED.pausa_ini_min, pausa_fim_min = EXCLUDED.pausa_fim_min""",
            (dia_semana, body.aberto, abre, fecha, p_ini, p_fim))
    return {"dia_semana": dia_semana, "aberto": body.aberto, "abre": body.abre, "fecha": body.fecha,
            "pausa_ini": body.pausa_ini, "pausa_fim": body.pausa_fim}


@app.get("/api/admin/excecoes", dependencies=[Depends(exigir_admin)])
def admin_listar_excecoes():
    with get_conn() as conn:
        linhas = conn.execute("SELECT * FROM excecoes WHERE dia >= %s ORDER BY dia", (_agora().date(),)).fetchall()
    return {"excecoes": [
        {"dia": r["dia"], "aberto": r["aberto"], "motivo": r["motivo"],
         "abre": hhmm(r["abre_min"]) if r["aberto"] else None,
         "fecha": hhmm(r["fecha_min"]) if r["aberto"] else None}
        for r in linhas]}


@app.put("/api/admin/excecoes/{dia}", dependencies=[Depends(exigir_admin)])
def admin_salvar_excecao(dia: date, body: ExcecaoIn):
    
    if dia < _agora().date():
        raise HTTPException(400, "Escolha uma data de hoje em diante.")
    abre = minutos(body.abre) if body.aberto and body.abre else None
    fecha = minutos(body.fecha) if body.aberto and body.fecha else None
    if body.aberto and (abre is None or fecha is None or fecha <= abre):
        raise HTTPException(400, "Informe abre e fecha, com fecha depois de abre.")
    with get_conn() as conn:
        # não deixa fechar (ou encurtar) um dia que já tem cliente marcado
        if body.aberto:
            marcado = conn.execute("SELECT 1 FROM agendamentos WHERE dia = %s AND status = 'confirmado' "
                                   "AND (inicio_min < %s OR fim_min > %s)", (dia, abre, fecha)).fetchone()
        else:
            marcado = conn.execute("SELECT 1 FROM agendamentos WHERE dia = %s AND status = 'confirmado'", (dia,)).fetchone()
        if marcado:
            raise HTTPException(409, "Já existe cliente marcado fora desse expediente. Cancele o agendamento antes.")
        conn.execute(
            """INSERT INTO excecoes (dia, aberto, abre_min, fecha_min, motivo) VALUES (%s,%s,%s,%s,%s)
               ON CONFLICT (dia) DO UPDATE SET aberto = EXCLUDED.aberto, abre_min = EXCLUDED.abre_min,
               fecha_min = EXCLUDED.fecha_min, motivo = EXCLUDED.motivo""",
            (dia, body.aberto, abre, fecha, body.motivo))
    return {"dia": dia, "aberto": body.aberto, "abre": body.abre, "fecha": body.fecha, "motivo": body.motivo}


@app.delete("/api/admin/excecoes/{dia}", dependencies=[Depends(exigir_admin)])
def admin_apagar_excecao(dia: date):
    
    with get_conn() as conn:
        normal = conn.execute("SELECT * FROM horarios WHERE dia_semana = %s", (dia.weekday(),)).fetchone()
        if not (normal and normal["aberto"]) and conn.execute(
                "SELECT 1 FROM agendamentos WHERE dia = %s AND status = 'confirmado'", (dia,)).fetchone():
            raise HTTPException(409, "Esse dia fecha na semana normal e já tem cliente marcado. Cancele o agendamento antes.")
        r = conn.execute("DELETE FROM excecoes WHERE dia = %s RETURNING dia", (dia,)).fetchone()
    if not r:
        raise HTTPException(404, "Data especial não encontrada.")
    return {"apagado": dia}


@app.get("/api/admin/bloqueios", dependencies=[Depends(exigir_admin)])
def admin_listar_bloqueios():
    with get_conn() as conn:
        linhas = conn.execute("SELECT * FROM bloqueios WHERE dia >= %s ORDER BY dia, inicio_min",
                              (_agora().date(),)).fetchall()
    return {"bloqueios": [{"id": r["id"], "dia": r["dia"], "inicio": hhmm(r["inicio_min"]),
                           "fim": hhmm(r["fim_min"]), "motivo": r["motivo"]} for r in linhas]}


@app.post("/api/admin/bloqueios", status_code=201, dependencies=[Depends(exigir_admin)])
def admin_criar_bloqueio(body: BloqueioIn):
    ini, fim = minutos(body.inicio), minutos(body.fim)
    if fim <= ini:
        raise HTTPException(400, "O fim precisa ser depois do início.")
    with get_conn() as conn:
        if conn.execute("SELECT 1 FROM agendamentos WHERE dia = %s AND status = 'confirmado' AND inicio_min < %s AND %s < fim_min",
                        (body.dia, fim, ini)).fetchone():
            raise HTTPException(409, "Já existe agendamento nesse período. Cancele-o antes de bloquear.")
        r = conn.execute("INSERT INTO bloqueios (dia, inicio_min, fim_min, motivo) VALUES (%s,%s,%s,%s) RETURNING id",
                         (body.dia, ini, fim, body.motivo)).fetchone()
    return {"id": r["id"]}


@app.delete("/api/admin/bloqueios/{bloqueio_id}", dependencies=[Depends(exigir_admin)])
def admin_apagar_bloqueio(bloqueio_id: int):
    with get_conn() as conn:
        r = conn.execute("DELETE FROM bloqueios WHERE id = %s RETURNING id", (bloqueio_id,)).fetchone()
    if not r:
        raise HTTPException(404, "Bloqueio não encontrado.")
    return {"apagado": bloqueio_id}


# whatsapp e arquivos estáticos 
@app.get("/api/admin/whatsapp", dependencies=[Depends(exigir_admin)])
def admin_ver_whatsapp():
    with get_conn() as conn:
        return {"numero": _whatsapp_da_loja(conn)}


@app.put("/api/admin/whatsapp", dependencies=[Depends(exigir_admin)])
def admin_salvar_whatsapp(body: WhatsappIn):
    numero = "".join(c for c in body.numero if c.isdigit())
    if len(numero) in (10, 11):  # veio sem o código do país
        numero = "55" + numero
    if not (12 <= len(numero) <= 13 and numero.startswith("55")):
        raise HTTPException(400, "Informe o WhatsApp com DDD, por exemplo 85 99999-9999.")
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO configuracoes (chave, valor) VALUES ('whatsapp', %s)
               ON CONFLICT (chave) DO UPDATE SET valor = EXCLUDED.valor""", (numero,))
    return {"numero": numero}


if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="site")
else:
    @app.get("/", include_in_schema=False)
    def raiz():
        return {"servico": "LV Barbearia – API de agendamento", "documentacao": "/docs"}