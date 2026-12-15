"""Testes unitários de agenda e autenticação."""
import time

from app import seguranca
from app.agenda import gerar_horarios, hhmm, inicio_valido, minutos, sobrepoe
from app.limites import excedeu

ABRE, FECHA = 9 * 60, 20 * 60 + 30  # 9h às 20h30


def test_conversao_de_horas():
    assert minutos("09:30") == 570 and hhmm(1230) == "20:30"


def test_sobreposicao_termina_exatamente_quando_o_proximo_comeca():
    assert not sobrepoe(540, 570, 570, 600)  # 9:00-9:30 e 9:30-10:00 não colidem
    assert sobrepoe(540, 600, 570, 630)


def test_ultimo_horario_respeita_o_fechamento():
    assert inicio_valido(ABRE, FECHA, minutos("20:00"), 30)
    assert not inicio_valido(ABRE, FECHA, minutos("20:00"), 60)  # terminaria às 21h
    assert not inicio_valido(ABRE, FECHA, minutos("09:15"), 30)   # fora da grade de 30 min
    assert not inicio_valido(ABRE, FECHA, minutos("08:30"), 30)   # antes de abrir


def test_servico_longo_bloqueia_blocos_seguidos():
    ocupados = [(minutos("10:30"), minutos("11:00"))]
    h = {x["inicio"]: x["livre"] for x in gerar_horarios(ABRE, FECHA, 90, ocupados)}  
    assert h["09:00"] and not h["09:30"] and not h["10:00"] and not h["10:30"] and h["11:00"]
    assert "20:00" not in h 
    assert "19:00" in h


def test_horarios_que_ja_passaram_ficam_indisponiveis():
    h = {x["inicio"]: x["livre"] for x in gerar_horarios(ABRE, FECHA, 30, [], agora_min=minutos("10:10"))}
    assert not h["10:00"] and h["10:30"]


def test_token_do_admin():
    t = seguranca.criar_token()
    assert seguranca.token_valido(t)
    corpo, assinatura = t.split(".")
    assert not seguranca.token_valido(corpo + "." + assinatura[:-2] + "xx")  # assinatura adulterada
    assert not seguranca.token_valido("lixo") and not seguranca.token_valido("")


def test_token_expirado(monkeypatch=None):
    t = seguranca.criar_token()
    real = time.time
    time.time = lambda: real() + seguranca.VALIDADE_S + 5
    try:
        assert not seguranca.token_valido(t)
    finally:
        time.time = real


def test_limite_de_tentativas():
    chave = "teste:" + str(time.time())
    assert [excedeu(chave, 3, 60) for _ in range(4)] == [False, False, False, True]
