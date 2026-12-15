"""Rate limiting em memória por chave."""
import threading
import time
from collections import defaultdict, deque

_trava = threading.Lock()
_registros: dict[str, deque] = defaultdict(deque)


def excedeu(chave: str, maximo: int, janela_s: int) -> bool:
  
    agora = time.time()
    with _trava:
        fila = _registros[chave]
        while fila and agora - fila[0] > janela_s:
            fila.popleft()
        if len(fila) >= maximo:
            return True
        fila.append(agora)
        if len(_registros) > 5000:
            for k in [k for k, v in _registros.items() if not v]:
                del _registros[k]
    return False
