"""Testes de integração da API."""
import os
from datetime import date, timedelta

import pytest

URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not URL, reason="defina TEST_DATABASE_URL (banco de TESTE)")


def proximo_dia_aberto() -> str:
    d = date.today() + timedelta(days=1)
    while d.weekday() not in (1, 2, 3, 4, 5):  # terça a sábado (dados iniciais)
        d += timedelta(days=1)
    return d.isoformat()


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", URL)
    monkeypatch.setenv("ADMIN_PASSWORD", "senha-de-teste")
    monkeypatch.setenv("SECRET_KEY", "chave-de-teste")
    from fastapi.testclient import TestClient

    from app import db, limites
    from app.main import app

    db.reset_db()
    limites._registros.clear()
    with TestClient(app) as c:
        yield c


def ids(client) -> dict:
    return {s["nome"]: s["id"] for s in client.get("/api/servicos").json()["servicos"]}


def agendar(client, servicos, inicio, nome="Cliente", dia=None):
    return client.post("/api/agendamentos", json={
        "servicos": servicos, "dia": dia or proximo_dia_aberto(), "inicio": inicio,
        "nome": nome, "telefone": "85 99999-9999"})


def token(client) -> dict:
    t = client.post("/api/admin/login", json={"senha": "senha-de-teste"}).json()["token"]
    return {"Authorization": f"Bearer {t}"}


def test_agendar_e_impedir_horario_duplicado(client):
    s = ids(client)
    assert agendar(client, [s["Corte social"]], "10:00").status_code == 201
    assert agendar(client, [s["Degradê"]], "10:00", "Outro").status_code == 409
    dia = proximo_dia_aberto()
    h = client.get(f"/api/disponibilidade?dia={dia}&servicos={s['Corte social']}").json()["horarios"]
    assert {x["inicio"]: x["livre"] for x in h}["10:00"] is False


def test_servico_longo_nao_invade_horario_ocupado(client):
    s = ids(client)
    assert agendar(client, [s["Luzes"]], "10:00").status_code == 201      
    assert agendar(client, [s["Corte social"]], "11:00").status_code == 409
    assert agendar(client, [s["Corte social"]], "11:30").status_code == 201


def test_varios_servicos_somam_duracao_e_preco(client):
    s = ids(client)
    r = agendar(client, [s["Degradê"], s["Freestyle / risco"]], "09:00").json()
    assert r["duracao_min"] == 90 and r["total"] == 75 and r["fim"] == "10:30"


def test_fora_do_expediente_e_dia_fechado(client):
    s = ids(client)
    assert agendar(client, [s["Luzes"]], "20:00").status_code == 400
    domingo = date.today() + timedelta(days=(6 - date.today().weekday()) % 7 or 7)
    assert agendar(client, [s["Corte social"]], "10:00", dia=domingo.isoformat()).status_code == 400


def test_area_do_barbeiro_exige_login(client):
    assert client.get("/api/admin/agendamentos").status_code == 401
    assert client.post("/api/admin/login", json={"senha": "errada"}).status_code == 401
    assert client.get("/api/admin/agendamentos", headers=token(client)).status_code == 200


def test_preco_congelado_e_cancelamento_libera_horario(client):
    s = ids(client)
    h = token(client)
    ag = agendar(client, [s["Corte social"]], "14:00").json()
    client.put(f"/api/admin/servicos/{s['Corte social']}", json={"preco": 40}, headers=h)
    lista = client.get("/api/admin/agendamentos", headers=h).json()["agendamentos"]
    assert lista[0]["total"] == 20  
    assert client.post(f"/api/admin/agendamentos/{ag['id']}/cancelar", headers=h).status_code == 200
    assert agendar(client, [s["Corte social"]], "14:00", "Novo").status_code == 201


def test_bloqueio_tira_horarios_da_agenda(client):
    s = ids(client)
    h = token(client)
    dia = proximo_dia_aberto()
    r = client.post("/api/admin/bloqueios", json={"dia": dia, "inicio": "12:00", "fim": "13:00", "motivo": "Almoço"}, headers=h)
    assert r.status_code == 201
    assert agendar(client, [s["Corte social"]], "12:30").status_code == 409


def proximo_domingo() -> str:
    d = date.today() + timedelta(days=1)
    while d.weekday() != 6:
        d += timedelta(days=1)
    return d.isoformat()


def test_dono_abre_o_domingo_no_horario_da_semana(client):
    s, h, domingo = ids(client), token(client), proximo_domingo()
    assert agendar(client, [s["Corte social"]], "10:00", dia=domingo).status_code == 400
    r = client.put("/api/admin/horarios/6", json={"aberto": True, "abre": "10:00", "fecha": "14:00"}, headers=h)
    assert r.status_code == 200
    assert domingo in client.get("/api/dias?n=14").json()["dias"]
    assert agendar(client, [s["Corte social"]], "10:00", dia=domingo).status_code == 201
    assert agendar(client, [s["Corte social"]], "14:00", dia=domingo).status_code == 400  


def test_data_especial_abre_so_aquele_domingo(client):
    s, h, domingo = ids(client), token(client), proximo_domingo()
    r = client.put(f"/api/admin/excecoes/{domingo}", json={"aberto": True, "abre": "09:00", "fecha": "12:00"}, headers=h)
    assert r.status_code == 200
    assert domingo in client.get("/api/dias?n=14").json()["dias"]
    assert agendar(client, [s["Corte social"]], "09:00", dia=domingo).status_code == 201
    outro = (date.fromisoformat(domingo) + timedelta(days=7)).isoformat()
    assert agendar(client, [s["Corte social"]], "09:00", dia=outro).status_code == 400 


def test_data_especial_fecha_um_dia_normal(client):
    s, h, dia = ids(client), token(client), proximo_dia_aberto()
    assert client.put(f"/api/admin/excecoes/{dia}", json={"aberto": False, "motivo": "Feriado"}, headers=h).status_code == 200
    assert dia not in client.get("/api/dias?n=14").json()["dias"]
    assert agendar(client, [s["Corte social"]], "10:00", dia=dia).status_code == 400
    assert client.get(f"/api/disponibilidade?dia={dia}&servicos={s['Corte social']}").json()["aberto"] is False


def test_nao_fecha_dia_com_cliente_marcado(client):
    s, h, dia = ids(client), token(client), proximo_dia_aberto()
    ag = agendar(client, [s["Corte social"]], "10:00").json()
    assert client.put(f"/api/admin/excecoes/{dia}", json={"aberto": False}, headers=h).status_code == 409
    client.post(f"/api/admin/agendamentos/{ag['id']}/cancelar", headers=h)
    assert client.put(f"/api/admin/excecoes/{dia}", json={"aberto": False}, headers=h).status_code == 200


def test_remover_data_especial_volta_ao_normal(client):
    s, h, dia = ids(client), token(client), proximo_dia_aberto()
    client.put(f"/api/admin/excecoes/{dia}", json={"aberto": False}, headers=h)
    assert client.delete(f"/api/admin/excecoes/{dia}", headers=h).status_code == 200
    assert agendar(client, [s["Corte social"]], "10:00", dia=dia).status_code == 201
    assert client.delete(f"/api/admin/excecoes/{dia}", headers=h).status_code == 404


def test_datas_especiais_exigem_login(client):
    assert client.get("/api/admin/excecoes").status_code == 401
    assert client.put(f"/api/admin/excecoes/{proximo_domingo()}", json={"aberto": False}).status_code == 401


def _dia_e_semana():
    dia = proximo_dia_aberto()
    return dia, date.fromisoformat(dia).weekday()


def test_intervalo_de_almoco_tira_horarios_todo_dia(client):
    s, h = ids(client), token(client)
    dia, wd = _dia_e_semana()
    r = client.put(f"/api/admin/horarios/{wd}", headers=h, json={
        "aberto": True, "abre": "09:00", "fecha": "20:30", "pausa_ini": "12:00", "pausa_fim": "13:00"})
    assert r.status_code == 200
    livres = {x["inicio"]: x["livre"] for x in client.get(
        f"/api/disponibilidade?dia={dia}&servicos={s['Corte social']}").json()["horarios"]}
    assert livres["11:30"] and not livres["12:00"] and not livres["12:30"] and livres["13:00"]
    assert agendar(client, [s["Corte social"]], "12:00").status_code == 409
    assert agendar(client, [s["Luzes"]], "11:00").status_code == 409   # 11:00 às 12:30 invade o almoço
    assert agendar(client, [s["Luzes"]], "13:00").status_code == 201
    publico = {x["dia_semana"]: x for x in client.get("/api/horarios").json()["horarios"]}
    assert publico[wd]["pausa_ini"] == "12:00" and publico[wd]["pausa_fim"] == "13:00"


def test_intervalo_precisa_estar_dentro_do_expediente(client):
    h = token(client)
    _, wd = _dia_e_semana()
    base = {"aberto": True, "abre": "09:00", "fecha": "20:30"}
    assert client.put(f"/api/admin/horarios/{wd}", headers=h, json={**base, "pausa_ini": "20:00", "pausa_fim": "21:00"}).status_code == 400
    assert client.put(f"/api/admin/horarios/{wd}", headers=h, json={**base, "pausa_ini": "12:00"}).status_code == 400
    assert client.put(f"/api/admin/horarios/{wd}", headers=h, json={**base, "pausa_ini": "13:00", "pausa_fim": "12:00"}).status_code == 400


def test_mudar_horario_da_semana_nao_atropela_cliente_marcado(client):
    s, h = ids(client), token(client)
    _, wd = _dia_e_semana()
    assert agendar(client, [s["Corte social"]], "12:30").status_code == 201
    assert client.put(f"/api/admin/horarios/{wd}", headers=h, json={"aberto": False}).status_code == 409
    cobre = {"aberto": True, "abre": "09:00", "fecha": "20:30", "pausa_ini": "12:00", "pausa_fim": "13:00"}
    assert client.put(f"/api/admin/horarios/{wd}", headers=h, json=cobre).status_code == 409
    livre = {**cobre, "pausa_ini": "15:00", "pausa_fim": "16:00"}
    assert client.put(f"/api/admin/horarios/{wd}", headers=h, json=livre).status_code == 200
