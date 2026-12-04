"""Verificação de integração contra a API em execução."""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

BASE = os.getenv("EDUCONNECT_BASE_URL", "http://127.0.0.1:8000").rstrip("/")


def chamar(metodo, rota, corpo=None):
    dados = None if corpo is None else json.dumps(corpo).encode()
    requisicao = Request(BASE + rota, data=dados, method=metodo,
                        headers={"Content-Type": "application/json"})
    try:
        with urlopen(requisicao, timeout=15) as resposta:
            conteudo = resposta.read()
            return resposta.status, json.loads(conteudo) if conteudo else None
    except HTTPError as erro:
        with erro:
            return erro.code, json.loads(erro.read())


def esperar(status, metodo, rota, corpo=None):
    recebido, resposta = chamar(metodo, rota, corpo)
    assert recebido == status, (metodo, rota, recebido, resposta)
    return resposta


def verificar():
    sufixo = uuid4().hex
    email = f"teste-{sufixo}-1@example.com"
    participantes = [
        esperar(201, "POST", "/participantes", {
            "nome": f"Pessoa {numero}", "email": f"teste-{sufixo}-{numero}@example.com",
        })["id"]
        for numero in (1, 2)
    ]
    esperar(409, "POST", "/participantes", {"nome": "Outro nome", "email": email.upper()})
    dados_evento = {
        "titulo": f"Última vaga {sufixo}", "inicio": "2027-02-05T19:00:00-03:00",
        "fim": "2027-02-05T20:30:00-03:00", "capacidade": 1,
    }
    esperar(422, "POST", "/eventos", {**dados_evento, "capacidade": 0})
    esperar(422, "POST", "/eventos", {**dados_evento, "fim": "9999-12-31T22:00:00-03:00"})
    evento = esperar(201, "POST", "/eventos", dados_evento)["id"]
    outro_evento = esperar(201, "POST", "/eventos", {**dados_evento, "titulo": "Segundo evento"})["id"]
    rotas = [f"/eventos/{evento}/inscricoes/{p}" for p in participantes]
    sem_inscricoes = esperar(200, "GET", "/relatorios/eventos-sem-inscricoes")
    assert {evento, outro_evento} <= {linha["id"] for linha in sem_inscricoes}
    esperar(404, "PUT", f"/eventos/{evento}/inscricoes/4294967295")
    esperar(409, "PUT", rotas[0])
    esperar(204, "PUT", f"/eventos/{evento}/abertura")
    esperar(204, "PUT", f"/eventos/{evento}/abertura")

    def disputar(rotas_concorrentes):
        barreira = Barrier(2)

        def confirmar(rota):
            barreira.wait(timeout=10)
            return chamar("PUT", rota)[0]

        with ThreadPoolExecutor(max_workers=2) as executor:
            return list(executor.map(confirmar, rotas_concorrentes))

    estados = disputar(rotas)
    assert sorted(estados) == [200, 409], estados

    vencedor = estados.index(200)
    perdedor = 1 - vencedor
    assert disputar([rotas[vencedor]] * 2) == [200, 200]
    esperar(204, "DELETE", rotas[vencedor])
    esperar(204, "DELETE", rotas[vencedor])
    sem_inscricoes = esperar(200, "GET", "/relatorios/eventos-sem-inscricoes")
    assert evento not in {linha["id"] for linha in sem_inscricoes}
    disponiveis = esperar(200, "GET", "/eventos/disponiveis")
    assert any(linha["id"] == evento and linha["vagas_restantes"] == 1 for linha in disponiveis)
    esperar(200, "PUT", rotas[perdedor])
    esperar(409, "PUT", rotas[vencedor])

    lista = esperar(200, "GET", f"/eventos/{evento}/participantes")
    assert [p["id"] for p in lista] == [participantes[perdedor]]
    historico = esperar(200, "GET", f"/participantes/{participantes[vencedor]}/inscricoes")
    assert historico[0]["situacao"] == "CANCELADA"
    lotados = esperar(200, "GET", "/relatorios/eventos-lotados")
    assert any(linha["id"] == evento and linha["confirmados"] == 1 for linha in lotados)
    esperar(204, "PUT", f"/eventos/{outro_evento}/abertura")
    rota_outro = f"/eventos/{outro_evento}/inscricoes/{participantes[perdedor]}"
    assert disputar([rota_outro] * 2) == [200, 200]
    ocupacao = esperar(200, "GET", "/relatorios/ocupacao")
    assert any(linha["id"] == outro_evento and linha["confirmados"] == 1
               and linha["vagas_restantes"] == 0 for linha in ocupacao)
    varios = esperar(200, "GET", "/relatorios/participantes-em-varios-eventos")
    assert any(linha["id"] == participantes[perdedor] and linha["eventos_confirmados"] == 2
               for linha in varios)
    esperar(204, "DELETE", rotas[perdedor])
    esperar(200, "PUT", rotas[vencedor])
    reativadas = esperar(200, "GET", f"/participantes/{participantes[vencedor]}/inscricoes")
    assert [(i["evento_id"], i["situacao"]) for i in reativadas] == [(evento, "CONFIRMADA")]
    # CRUD de cadastros sem vínculos e preservação do histórico.
    novo = esperar(201, "POST", "/participantes", {"nome": "CRUD", "email": f"crud-{sufixo}@example.com"})["id"]
    esperar(200, "GET", f"/participantes/{novo}")
    esperar(200, "PUT", f"/participantes/{novo}", {"nome": "Alterado", "email": f"crud-{sufixo}@example.com"})
    esperar(204, "DELETE", f"/participantes/{novo}")
    esperar(404, "GET", f"/participantes/{novo}")
    esperar(200, "GET", "/eventos")
    esperar(200, "GET", f"/eventos/{evento}")
    esperar(200, "PUT", f"/eventos/{evento}", {**dados_evento, "capacidade": 2})
    esperar(200, "PUT", rotas[perdedor])
    esperar(409, "PUT", f"/eventos/{evento}", dados_evento)
    esperar(409, "DELETE", f"/eventos/{evento}")
    esperar(409, "DELETE", f"/participantes/{participantes[vencedor]}")
    vazio = esperar(201, "POST", "/eventos", dados_evento)["id"]
    esperar(204, "DELETE", f"/eventos/{vazio}")
    esperar(404, "GET", f"/eventos/{vazio}")
    print("OK: CRUD, capacidade, histórico, última vaga, repetições concorrentes, cancelamento, reativação, validação e relatórios.")


if __name__ == "__main__":
    verificar()

