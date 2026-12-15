"""Cálculo e validação de horários em minutos desde 00:00"""

PASSO = 30  


def hhmm(minutos_: int) -> str:
    return f"{minutos_ // 60:02d}:{minutos_ % 60:02d}"


def minutos(texto: str) -> int:
    h, m = texto.split(":")
    return int(h) * 60 + int(m)


def sobrepoe(a_ini: int, a_fim: int, b_ini: int, b_fim: int) -> bool:
    return a_ini < b_fim and b_ini < a_fim


def inicio_valido(abre: int, fecha: int, inicio: int, duracao: int) -> bool:
    """O serviço começa em um horário da grade e termina até a hora de fechar?"""
    return abre <= inicio and inicio + duracao <= fecha and (inicio - abre) % PASSO == 0


def gerar_horarios(abre, fecha, duracao, ocupados, agora_min=None):
    
    horarios = []
    for ini in range(abre, fecha - duracao + 1, PASSO):
        livre = not any(sobrepoe(ini, ini + duracao, a, b) for a, b in ocupados)
        if agora_min is not None and ini <= agora_min:
            livre = False
        horarios.append({"inicio": hhmm(ini), "livre": livre})
    return horarios
